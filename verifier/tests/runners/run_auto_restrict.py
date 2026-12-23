#!/usr/bin/env python3
"""V32: auto_restrict.py on every fixture. For each one it marks, the marked copy must give
the same result as the file as written: every CERTIFIED fixture still certifies with its
buffer and pool parameters marked `__restrict`, and no refused fixture is certified by it."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]
import argparse, json, re, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from auto_restrict import rewrite
from certify import certify
from clangutil import system_includes

HERE = Path(__file__).resolve().parents[2]


def check_case(case, *, d, include, goose, sysinc):
    key, want = case
    name, *flags = key.split()
    if "FAKE" in flags:
        return None
    src = (d / name).resolve()
    user = [f for f in flags if f.startswith(("-D", "-U", "-I", "-std="))]
    args = ["-std=c++20", *user, "-I" + str(include), *sysinc]
    text, marked = rewrite(src, args)
    split, _ = rewrite(src, args, loops=True)      # V69: with byte loops as functions of their own
    if split is not None:
        text, marked = split, marked or 1
    if text is None:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp).resolve() / name
        copy.write_text(text)
        r = certify(copy, include, goose, "g++", [*flags, "-iquote" + str(d)])
    ok = r["result"] == want["result"]
    label = f"{'ok  ' if ok else 'FAIL'} {key:55} {marked} marked  {r['result']:14} (expected {want['result']})"
    if not ok:
        label += f" {r['problems'][:2]} {[x.get('detail') for x in r['roots'] if x['status'] != 'CERTIFIED'][:2]}"
    return {"case": key, "marked": marked, "result": r["result"], "ok": ok}, label


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--include", type=Path, required=True)
    p.add_argument("--goose", default="goose")
    p.add_argument("--jobs", type=int, default=1)
    a = p.parse_args()
    d = HERE / "tests" / "certified"
    expected = json.loads((d / "expected.json").read_text())
    run = partial(check_case, d=d, include=a.include.resolve(), goose=a.goose, sysinc=system_includes("g++"))
    rows, bad = [], 0
    with ProcessPoolExecutor(a.jobs) as pool:
        for got in pool.map(run, expected.items()):
            if got is None:
                continue
            row, label = got
            rows.append(row); bad += not row["ok"]
            print(label, flush=True)
    certified = sum(r["result"] == "CERTIFIED" for r in rows)
    print(f"{len(rows) - bad}/{len(rows)} marked fixtures as expected "
          f"({certified} certified with {sum(r['marked'] for r in rows if r['result'] == 'CERTIFIED')} parameters marked)")
    return 1 if bad or not certified else 0

if __name__ == "__main__":
    sys.exit(main())

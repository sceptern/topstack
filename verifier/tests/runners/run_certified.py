#!/usr/bin/env python3
"""Runs tests/certified/*.cpp through certify.py and compares with expected.json.

A key is "<file> [compile flags...]"; "detail" and "line", when given, are checked against
the explanation of a rejection; FAKE is replaced by a copy of the TopStack headers
with one byte changed, to check that -I cannot swap in different headers."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]  # V22: run from tests/runners
import argparse, json, shutil, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from certify import certify

HERE = Path(__file__).resolve().parents[2]

def check_case(case, *, d, include, goose, fake):
    key, want = case
    name, *flags = key.split()
    flags = [str(fake) if f == "FAKE" else f for f in flags]
    r = certify((d / name).resolve(), include, goose, "g++", flags)
    roots = [x["status"] for x in r["roots"] if x["status"] != "CERTIFIED"]
    ok = r["result"] == want["result"]
    if "root" in want: ok &= want["root"] in roots
    # the explanation of a rejection (advisory): its text and the line it points at
    if "detail" in want:
        ok &= any(want["detail"] in x.get("detail", "") and x.get("line") == want.get("line", x.get("line"))
                  for x in r["roots"] if x["status"] != "CERTIFIED")
    if "problem" in want: ok &= any(want["problem"] in x for x in r["problems"])
    row = {"case": key, "result": r["result"], "root_statuses": roots, "ok": ok}
    label = f"{'ok  ' if ok else 'FAIL'} {key:55} {r['result']:14} {' '.join(roots)}"
    if not ok:
        label += f" {r['problems']}"
    return row, label


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--include", type=Path, required=True)
    p.add_argument("--goose", default="goose")
    p.add_argument("--json", type=Path)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--part", default="1/1", help="K/N: only every N-th case, starting at the K-th")
    p.add_argument("--match", default="", help="only the files with one of these words in their name (comma-separated)")
    a = p.parse_args()
    d = HERE / "tests" / "certified"
    expected = json.loads((d / "expected.json").read_text())
    k, n = map(int, a.part.split("/"))
    if not 1 <= k <= n: p.error("--part K/N needs 1 <= K <= N")
    expected = dict(list(expected.items())[k - 1::n])
    expected = {k: v for k, v in expected.items() if any(w in k.split()[0] for w in a.match.split(","))}
    fake = Path(tempfile.mkdtemp())
    shutil.copytree(a.include / "topstack", fake / "topstack")
    (fake / "topstack" / "grow_buf.hpp").write_text((fake / "topstack" / "grow_buf.hpp").read_text() + "\n")
    rows, bad = [], 0
    run = partial(check_case, d=d, include=a.include.resolve(), goose=a.goose, fake=fake)
    with ProcessPoolExecutor(a.jobs) as pool:
        for row, label in pool.map(run, expected.items()):
            rows.append(row)
            bad += not row["ok"]
            print(label, flush=True)
    shutil.rmtree(fake)
    print(f"{len(rows) - bad}/{len(rows)} certified-pipeline cases as expected")
    if a.json: a.json.write_text(json.dumps(rows, indent=1) + "\n")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())

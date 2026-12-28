#!/usr/bin/env python3
"""V96: by_function.py on tests/functions: exactly the functions named after `// proved:` are proved, those after
`// open:` are not, and the file's own verdict stays NOT_CERTIFIED. V98, suggest.py: exactly the tests after `// enough:` (line:test) are suggested."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]
import argparse, os, re
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import certify

HERE = Path(__file__).resolve().parents[1] / "functions"
FLAGS = ["-std=c++20", "-fwrapv", "-fstack-clash-protection", "-ffp-contract=off", "-frounding-math"]


def one(job):
    f, include, goose, cxx = job
    os.environ["TOPSTACK_DEBUG"] = "1"
    text = f.read_text()
    want = {k: set(re.search(rf"^// {k}: ?(.*)$", text, re.M)[1].split()) for k in ("proved", "open")}
    flags = FLAGS + [f"-I{include}"]
    r = certify.certify(f, include, goose, cxx, flags)
    fr = certify.function_report(f, include, goose, cxx, flags, r)
    got = {"proved": {x["function"] for x in fr["proved"]}, "open": {x["function"] for x in fr["open"]}}
    why = {x["function"]: x["why"][:110] for x in fr["open"]}
    if (m := re.search(r"^// enough: (.*)$", text, re.M)):
        want["enough"] = set(m[1].split())
        got["enough"] = {f"{t['line']}:{t['test'].replace(' ', '')}" for t in certify.enough_tests(f, include, goose, cxx, flags, r) or ()}
    return f.name, r["result"] == "NOT_CERTIFIED" and got == want, {k: sorted(got[k] ^ want[k]) for k in got if got[k] != want[k]}, why


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--include", type=Path, required=True); p.add_argument("--goose", default="goose"); p.add_argument("--cxx", default="g++")
    p.add_argument("--jobs", type=int, default=2); p.add_argument("--only", default="")
    a = p.parse_args()
    jobs = [(f, a.include.resolve(), a.goose, a.cxx) for f in sorted(HERE.glob("*.cpp")) if a.only in f.name]
    bad = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for name, ok, diff, why in ex.map(one, jobs):
            bad += not ok
            print(("ok   " if ok else "FAIL ") + name + ("" if ok else f" {diff} {why}"), flush=True)
    print(f"{len(jobs) - bad}/{len(jobs)} files reported function by function as expected")
    return bad > 0


if __name__ == "__main__":
    _sys.exit(main())

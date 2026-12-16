#!/usr/bin/env python3
"""The verifier must see the build's own flags. Each case: (file, flags, path, expected)."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]  # V22: run from tests/runners
import argparse, sys
from pathlib import Path
from certify import certify

HERE = Path(__file__).resolve().parents[2]
F = HERE / "tests" / "flags"
CASES = [
    ("f01_forced_include.cpp", ["-std=c++20", "-fwrapv"], "certified", "CERTIFIED"),
    ("f01_forced_include.cpp", ["-std=c++20", "-fwrapv", "-DNDEBUG", "-O2"], "certified", "CERTIFIED"),
    # A forced include changes the program (no pushes, and a write of b[1]): the verifier
    # must see it, as the compiler does.
    ("f01_forced_include.cpp", ["-std=c++20", "-fwrapv", "-include", str(F / "forced_macro.h")], "certified", "NOT_CERTIFIED"),
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--include", type=Path, required=True)
    p.add_argument("--goose", default="goose")
    a = p.parse_args(); bad = 0
    for name, flags, path, want in CASES:
        src = (F / name).resolve()
        got = certify(src, a.include.resolve(), a.goose, "g++", flags)["result"]
        ok = got == want; bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {path:9} {name} {' '.join(Path(f).name if '/' in f else f for f in flags):30} {got}")
    print(f"{len(CASES) - bad}/{len(CASES)} flag cases as expected")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())

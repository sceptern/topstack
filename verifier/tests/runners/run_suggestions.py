#!/usr/bin/env python3
"""V105: suggest.py. Each file of tests/suggestions is refused as written; with the tests that the verifier names it certifies, no edited function falls out of
the proof, and the copy with the tests prints what the file prints."""
import argparse, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
ONE = r'''
import sys, json, re; from pathlib import Path
sys.path.insert(0, sys.argv[1]); import certify, suggest
src, inc, goose, cxx, out = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5], Path(sys.argv[6]); last = []
class Kept(suggest.Trial):
    def __init__(self, *a): super().__init__(*a); last.append(self)
suggest.Trial = Kept; fl = ["-std=c++20", "-fwrapv", "-fstack-clash-protection", "-ffp-contract=off", "-frounding-math", f"-I{inc}"]
r = certify.certify(src, inc, goose, cxx, fl); t = certify.enough_tests(src, inc, goose, cxx, fl, r) if r["result"] == "NOT_CERTIFIED" else None
if t: out.write_text(re.sub(r"/\*<?\d+>?\*/", "", last[-1].text))
print(json.dumps([r["result"], t]))
'''


def main():
    p = argparse.ArgumentParser(); p.add_argument("--include", required=True); p.add_argument("--goose", required=True); p.add_argument("--cxx", default="g++"); p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args(); bad = 0; files = sorted((HERE / "tests" / "suggestions").glob("*.cpp"))
    with tempfile.TemporaryDirectory() as d:
        def one(f):
            out = Path(d) / f.name; q = subprocess.run([sys.executable, "-c", ONE, str(HERE), str(f), a.include, a.goose, a.cxx, str(out)], capture_output=True, text=True,
                                                       env=dict(os.environ, TOPSTACK_SUGGEST_SECONDS="1200", TOPSTACK_DEBUG="1"))
            try:
                import json; result, tests = json.loads(q.stdout.strip().split("\n")[-1])
            except ValueError: return f"FAIL {f.name}: {q.stderr[-400:]}"
            if result != "NOT_CERTIFIED": return f"FAIL {f.name}: {result} as written"
            if not tests: return f"FAIL {f.name}: no tests that are enough"
            said = []
            for src in (f, out):
                exe = Path(d) / (f.stem + ("_t" if src == out else ""))
                if (c := subprocess.run([a.cxx, "-std=c++20", "-w", f"-I{a.include}", str(src), "-o", str(exe)], capture_output=True, text=True)).returncode: return f"FAIL {f.name}: {c.stderr[:300]}"
                x = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60); said.append((x.returncode, x.stdout))
            return f"ok   {f.name}: {len(tests)} tests" if said[0] == said[1] and said[0][0] == 0 else f"FAIL {f.name}: prints {said}"
        with ThreadPoolExecutor(a.jobs) as ex:
            for line in ex.map(one, files): bad += line.startswith("FAIL"); print(line, flush=True)
    print(f"{len(files) - bad}/{len(files)} files certify with the suggested tests"); return bool(bad)


if __name__ == "__main__": sys.exit(main())

#!/usr/bin/env python3
"""Runs the verifier's quick checks (the ones CI runs) and prints one line per check.

    python verifier/run_tests.py                       # everything below
    python verifier/run_tests.py --only fixtures,flags
    python verifier/run_tests.py --only fixtures --match virtual,heap   # while working on something: a few minutes
    python verifier/run_tests.py --goose /path/to/goose --jobs 4

Checks:
    build         builds the extracted checker (certified/ocaml/tscert)
    fixtures      tests/certified: every file gives its expected result (expected.json)
    flags         compile flags that would change what the checked code means
    launcher      the compiler launcher (strict and audit policies, response files)
    auto-restrict every fixture with buffer or pool parameters, marked __restrict by
                  auto_restrict.py, gives the same result as written (V32)
    model-runs    certified fixtures run in the extracted model give what the compiled
                  C++ gives (V58)
    certificates  translation certificates: emit, replay, and tampered ones rejected
    islands       ordinary statements inside certified functions stay confined
    functions     --functions: which functions of a refused file are reported as proved (V96)
    suggestions   the tests it names for a refused file are enough, and the program still prints the same (V105)
    cmake         a CMake project built through the launcher, run under ASan and UBSan

The TopStack headers are this checkout's include/ (certified/topstack_pins.json pins
them). The long tests (differential tests, comparator fuzz, mutants, the Coq proofs)
live outside the repository, in topstack_proofs. The exit status is 0 only if every
check passed; each check's log is in results/logs/.
"""
import argparse, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "tests" / "runners"
PY = sys.executable


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--include", type=Path, default=HERE.parent / "include", help="TopStack's include directory")
    p.add_argument("--goose", default=os.environ.get("GOOSE", "goose"), help="the Goose compiler")
    p.add_argument("--cxx", default=os.environ.get("CXX", "g++"))
    p.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    p.add_argument("--only", default="", help="comma-separated check names")
    p.add_argument("--skip", default="", help="comma-separated check names to leave out")
    p.add_argument("--part", default="1/1", help="K/N: only this share of the fixtures")
    p.add_argument("--match", default="", help="fixtures: only the files with one of these words in their name, comma-separated")
    a = p.parse_args()
    inc, goose, j = str(a.include.resolve()), a.goose, str(a.jobs)
    logs = HERE / "results" / "logs"; logs.mkdir(parents=True, exist_ok=True)
    results = []

    def run(name, cmd, cwd=HERE):
        if a.only and name not in a.only.split(","):
            return
        if name in a.skip.split(","):
            return
        t = time.time()
        log = logs / f"{name}.log"
        with open(log, "w") as fh:
            rc = subprocess.run(cmd, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT).returncode
        text = log.read_text(errors="replace").strip().splitlines()
        line = text[-1] if text else ""
        results.append((name, rc == 0))
        print(f"{'PASS' if rc == 0 else 'FAIL'}  {name:13s} {time.time() - t:6.0f}s  {line[:150]}", flush=True)
        if rc != 0:
            print("\n".join("    " + x for x in text[-40:]), flush=True)

    run("build", ["sh", str(HERE / "certified" / "ocaml" / "build.sh")])
    run("fixtures", [PY, str(RUN / "run_certified.py"), "--include", inc, "--goose", goose, "--jobs", j, "--part", a.part, "--match", a.match])
    run("flags", [PY, str(RUN / "run_flags.py"), "--include", inc, "--goose", goose])
    run("model-runs", [PY, str(RUN / "run_model_runs.py"), "--include", inc, "--goose", goose])
    run("launcher", [PY, str(RUN / "run_launcher.py"), "--include", inc, "--goose", goose, "--cxx", a.cxx])
    run("auto-restrict", [PY, str(RUN / "run_auto_restrict.py"), "--include", inc, "--goose", goose, "--jobs", j])
    run("certificates", [PY, str(RUN / "run_certificates.py"), "--include", inc, "--goose", goose, "--cxx", a.cxx])
    run("functions", [PY, str(RUN / "run_functions.py"), "--include", inc, "--goose", goose, "--cxx", a.cxx, "--jobs", j])
    run("suggestions", [PY, str(RUN / "run_suggestions.py"), "--include", inc, "--goose", goose, "--cxx", a.cxx, "--jobs", j])
    run("islands", [PY, str(RUN / "run_islands.py"), "--include", inc, "--goose", goose, "--cxx", a.cxx])
    run("crossfile", [PY, str(RUN / "run_crossfile.py"), "--include", inc, "--goose", goose, "--cxx", a.cxx])
    run("cmake", ["sh", "-c", f'''set -e
b=$(mktemp -d); trap 'rm -rf "$b"' EXIT
TOPSTACK_INCLUDE={inc} GOOSE={goose} cmake -S cmake-certified -B "$b" \\
  -DTOPSTACK_INCLUDE={inc} -DCMAKE_CXX_COMPILER={a.cxx} -DCMAKE_CXX_COMPILER_LAUNCHER={HERE}/topstack_launcher.py \\
  -DCMAKE_CXX_FLAGS="-fsanitize=address,undefined" >/dev/null
TOPSTACK_INCLUDE={inc} GOOSE={goose} cmake --build "$b"
"$b"/app </dev/null'''])
    bad = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(bad)}/{len(results)} checks passed" + (f"; failed: {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

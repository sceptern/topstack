#!/usr/bin/env python3
"""V46: certified calls across files, the summaries they rest on, the verdict cache, and the
launcher's link check (tests/crossfile)."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parents[2]
FILES = HERE / "tests" / "crossfile"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--include", type=Path, required=True)
    p.add_argument("--goose", required=True)
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    include = a.include.resolve()
    passed = 0

    with TemporaryDirectory() as tmp:
        work = Path(tmp) / "src"
        shutil.copytree(FILES, work)
        sums, cache = Path(tmp) / "sums", Path(tmp) / "cache"

        def certify(name, *extra):
            r = subprocess.run([sys.executable, str(HERE / "certify.py"), str(work / name), "--include", str(include),
                                "--goose", a.goose, "--cxx", a.cxx, "--json", *extra, "--", "-fwrapv"],
                               capture_output=True, text=True, timeout=300)
            return json.loads(r.stdout)

        def expect(label, ok, rep):
            nonlocal passed
            if not ok:
                raise AssertionError(f"{label}:\n{json.dumps(rep, indent=1)[:3000]}")
            passed += 1
            print(f"ok  {label}")

        # 1. the defining file: certified, and its summary exports reset()
        r = certify("h.cpp", "--summary-out", str(sums / "h.summary.json"))
        summ = json.loads((sums / "h.summary.json").read_text())
        expect("h.cpp certified, exports reset()", r["result"] == "CERTIFIED"
               and [e["name"] for e in summ["exports"]] == ["reset"] and "(@ 0 " in json.dumps(summ["program"]), r)
        r = certify("a.cpp", "--summary-out", str(sums / "a.summary.json"))
        expect("a.cpp certified, exports grow() and pick()", r["result"] == "CERTIFIED"
               and sorted(e["name"] for e in r["exports"]) == ["grow", "pick"], r)

        # 2. callers
        r = certify("use_ok.cpp", "--summaries", str(sums))
        expect("use_ok.cpp certified with reset() imported", r["result"] == "CERTIFIED"
               and [i["name"] for i in r["imports"]] == ["reset"], r)
        r = certify("use_bad.cpp", "--summaries", str(sums))
        expect("use_bad.cpp refused: the read after reset() in the other file", r["result"] == "NOT_CERTIFIED"
               and any(x["status"] in ("GOOSE_REJECT", "NOT_PROVED") and x["line"] == 8 for x in r["roots"]), r)
        r = certify("uses_two.cpp", "--summaries", str(sums))
        expect("uses_two.cpp certified, two imports", r["result"] == "CERTIFIED"
               and sorted(i["name"] for i in r["imports"]) == ["grow", "pick"], r)
        r = certify("clash.cpp", "--summaries", str(sums))
        expect("clash.cpp refused: its one() differs from a.cpp's", r["result"] == "NOT_CERTIFIED"
               and sum("function one that differs" in x for x in r["problems"]) == 1, r)
        r = certify("use_ok.cpp")
        expect("use_ok.cpp without summaries: says to certify h.cpp first", r["result"] == "NOT_CERTIFIED"
               and any("reset() is declared in h.hpp but not certified here" in x for x in r["problems"]), r)
        r = certify("defaults.cpp")
        expect("a header declaration with a default argument is still TopStack outside certified code",
               r["result"] == "NOT_CERTIFIED" and any("defaults.hpp:3: TopStack use in a project header is not certified" in x
                                                      for x in r["problems"]), r)

        # 3. the cache
        r1 = certify("use_ok.cpp", "--summaries", str(sums), "--cache", str(cache))
        r2 = certify("use_ok.cpp", "--summaries", str(sums), "--cache", str(cache))
        expect("cache: the second run reuses the verdict", r1["result"] == r2["result"] == "CERTIFIED"
               and not r1.get("cached") and r2.get("cached"), r2)
        (work / "h.cpp").write_text((work / "h.cpp").read_text().replace("b.clear();", "b.truncate(1);"))
        certify("h.cpp", "--summary-out", str(sums / "h.summary.json"))
        r3 = certify("use_ok.cpp", "--summaries", str(sums), "--cache", str(cache))
        expect("cache: a changed callee rechecks the caller", r3["result"] == "CERTIFIED" and not r3.get("cached"), r3)
        empty = Path(tmp) / "nosums"; empty.mkdir()
        r4 = certify("use_ok.cpp", "--summaries", str(empty), "--cache", str(cache))
        shutil.copy(sums / "h.summary.json", empty / "h.summary.json")
        r5 = certify("use_ok.cpp", "--summaries", str(empty), "--cache", str(cache))
        expect("cache: a summary that appears later is seen", r4["result"] == "NOT_CERTIFIED"
               and r5["result"] == "CERTIFIED" and not r5.get("cached"), r5)
        bad = json.loads((empty / "h.summary.json").read_text())
        bad["program"][0][2] = bad["program"][0][2] + " "
        (empty / "h.summary.json").write_text(json.dumps(bad))
        r6 = certify("use_ok.cpp", "--summaries", str(empty))
        expect("a summary whose digest does not match is not used", r6["result"] == "NOT_CERTIFIED", r6)

        # 4. the launcher: summaries, sidecars, depfiles and the link check
        lsum = Path(tmp) / "lsums"
        env = dict(os.environ, TOPSTACK_INCLUDE=str(include), GOOSE=a.goose, TOPSTACK_SUMMARY_DIR=str(lsum))
        launcher = [sys.executable, str(HERE / "topstack_launcher.py"), a.cxx]

        def run(label, args, wanted=None, ok=True):
            nonlocal passed
            r = subprocess.run(launcher + args, cwd=work, env=env, capture_output=True, text=True, timeout=300)
            log = r.stdout + r.stderr
            if (r.returncode == 0) != ok or (wanted and wanted not in log):
                raise AssertionError(f"{label}: exit {r.returncode}\n{log}")
            passed += 1
            print(f"ok  {label}")

        c = ["-std=c++20", "-fwrapv", "-c"]
        (work / "h.cpp").write_text((work / "h.cpp").read_text().replace("b.truncate(1);", "b.clear();"))
        run("launcher: h.cpp", c + ["h.cpp", "-o", "h.o"], "h.cpp: CERTIFIED")
        run("launcher: use_ok.cpp, with a depfile", c + ["-MD", "-MF", "use_ok.d", "use_ok.cpp", "-o", "use_ok.o"],
            "use_ok.cpp: CERTIFIED")
        expect("the depfile names the summary", str(lsum) in (work / "use_ok.d").read_text(), {})
        expect("sidecars list the export and the import",
               json.loads((work / "h.o.topstack.json").read_text())["exports"][0]["name"] == "reset"
               and json.loads((work / "use_ok.o.topstack.json").read_text())["imports"][0]["name"] == "reset", {})
        run("launcher: main.cpp", c + ["main.cpp", "-o", "main.o"], "main.cpp: ORDINARY")
        run("launcher: evil.cpp compiles (ordinary)", c + ["evil.cpp", "-o", "evil.o"], "evil.cpp: ORDINARY")
        run("link: certified caller and callee", ["main.o", "use_ok.o", "h.o", "-o", "app"])
        run("link: ordinary code naming reset() by its symbol is blocked",
            ["evil.o", "use_ok.o", "h.o", "-o", "evil"], "evil.o refers to reset()", ok=False)
        run("link: the caller without the callee's object is blocked",
            ["main.o", "use_ok.o", "-o", "app2"], "whose certified object is not in this link", ok=False)
        (work / "h.cpp").write_text((work / "h.cpp").read_text().replace("b.clear();", "b.truncate(1);"))
        run("launcher: h.cpp changed", c + ["h.cpp", "-o", "h.o"], "h.cpp: CERTIFIED")
        run("link: a caller checked against the old h.cpp is blocked",
            ["main.o", "use_ok.o", "h.o", "-o", "app3"], "certified against another version of reset()", ok=False)
        run("launcher: use_ok.cpp rebuilt", c + ["use_ok.cpp", "-o", "use_ok.o"], "use_ok.cpp: CERTIFIED")
        run("link: after the rebuild", ["main.o", "use_ok.o", "h.o", "-o", "app4"])
    print(f"crossfile: {passed} checks passed")


if __name__ == "__main__":
    main()

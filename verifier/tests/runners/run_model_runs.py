"""V58: runs certified fixtures in the extracted model (tscert run) and compares the
root's final locals with what the same C++ prints when compiled (the expected values in
tests/certified/model_runs.json come from the compiled C++). Each of the three models
(TopStack, Goose strict, Goose lifetime) must end normally with those values."""
import argparse, json, resource, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
FLAGS = ["-fwrapv", "-fstack-clash-protection", "-ffp-contract=off", "-frounding-math"]


def limit():
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--include", required=True)
    p.add_argument("--goose", default="goose")
    a = p.parse_args()
    cases = json.loads((HERE / "tests" / "certified" / "model_runs.json").read_text())
    tscert = HERE / "certified" / "ocaml" / "tscert"
    bad = 0
    kept = {}
    with tempfile.TemporaryDirectory() as tmp:
        for c in cases:
            f = c["file"]
            if f not in kept:
                k = Path(tmp) / f.replace(".cpp", "")
                r = subprocess.run([sys.executable, str(HERE / "certify.py"), str(HERE / "tests" / "certified" / f),
                                    "--include", a.include, "--goose", a.goose, "--keep", str(k), "--"] + FLAGS,
                                   capture_output=True, text=True)
                if ": CERTIFIED" not in r.stdout.splitlines()[0] if r.stdout else True:
                    print(f"FAIL {f}: not certified"); bad += 1; kept[f] = None; continue
                kept[f] = k
            if kept[f] is None:
                continue
            r = subprocess.run([str(tscert), "run", str(kept[f] / "file.sexp"), c["root"], str(c["fuel"])]
                               + [str(x) for x in c["args"]], capture_output=True, text=True, timeout=600,
                               preexec_fn=limit)
            lines = [l for l in r.stdout.splitlines() if l.split(" ")[0] in ("topstack", "goose_strict", "goose_lifetime")]
            ok = len(lines) == 3 and all(l.split(" ")[1] == "normal" and set(c["expect"].split()) <= set(l.split()) for l in lines)
            label = f"{f} {c['root']}{tuple(c['args'])}"
            if ok:
                print(f"ok   {label}: {c['expect']}")
            else:
                bad += 1
                print(f"FAIL {label}: expected {c['expect']}")
                print("\n".join("     " + l for l in (lines or r.stdout.splitlines() + r.stderr.splitlines())))
    print(f"model runs: {len(cases) - bad}/{len(cases)} match the compiled C++")
    sys.exit(1 if bad else 0)


main()

#!/usr/bin/env python3
"""Exercise V18 replay, witness mutation, and linked scalar agreement."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]  # V22: run from tests/runners

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import certify
import translation_evidence as evidence

HERE = Path(__file__).resolve().parents[2]
FIXTURES = HERE / "tests" / "certificates"


def check(condition, label, detail=None):
    if not condition:
        raise AssertionError(f"{label}: {detail}")
    print(f"ok {label}", flush=True)


def replay_tests(work, include, goose, cxx):
    header = work / "ordinary.hpp"
    header.write_text("#pragma once\n")
    fixture = HERE / "tests" / "certified" / "c01_loop_guard.cpp"
    source = work / "kernel.cpp"
    original = '#include "ordinary.hpp"\n' + fixture.read_text()
    source.write_text(original)
    saved = work / "translation.json"
    generated = work / "generated"
    flags = ["-std=c++20", "-fwrapv"]

    def certify_once(**opts):
        call_flags = opts.pop("flags", flags)
        return certify.certify(source, include, goose, cxx, call_flags, native=True, **opts)

    result = certify_once(keep=generated, emit_certificate=saved)
    check(result["result"] == "CERTIFIED" and saved.is_file(), "emit native translation certificate", result)
    claim = evidence.read_certificate(saved)

    def replay(expected, label, message=None, *, override=None, **opts):
        with patch("certify.fn_sexp", side_effect=AssertionError("replay invoked the C++ lowerer")), \
             patch("certify.struct_sexp", side_effect=AssertionError("replay invoked the struct lowerer")):
            result = certify_once(replay=claim if override is None else override, **opts)
        check(result["result"] == expected and
              (message is None or any(message in detail for detail in result["problems"])) and
              (expected != "CERTIFIED" or result.get("translation_replayed")),
              label, result.get("problems"))

    replay("CERTIFIED", "replay from model using independent source discovery")
    replay("NOT_CERTIFIED", "reject changed compile flags", "compile flags",
           flags=flags + ["-O2"])
    header.write_text("#pragma once\n// edited dependency\n")
    replay("NOT_CERTIFIED", "reject changed project dependency", "header digest changed")
    header.write_text("#pragma once\n")
    source.write_text(original + "\n")
    replay("NOT_CERTIFIED", "reject changed source bytes", "source, compile flags")
    source.write_text(original)
    replay("NOT_CERTIFIED", "reject changed Goose digest", "regenerated translation digest",
           override=claim | {"goose": "a" * 64})
    model = claim["program"]
    missing = claim | {"program": model.replace("(fn process root", "(fn other root", 1)}
    replay("NOT_CERTIFIED", "reject a witness for the wrong function", "different function set", override=missing)

    # An attacker who edits an arithmetic literal and regenerates both
    # checksums still has to match the AST of the provided C++ source.
    edited = work / "edited"
    edited.mkdir()
    edited_model = model.replace("(num 7)", "(num 8)", 1)
    model_path = edited / "mutated.sexp"
    model_path.write_text(edited_model)
    proc = subprocess.run([str(certify.TSCERT), "emit", str(model_path), str(edited)],
                          capture_output=True, text=True, check=True)
    check("CHECK_OK" in proc.stdout, "changed model alone remains Coq-checkable", proc.stdout)
    canonical = (generated / "canonical.cpp").read_bytes()
    canonical = canonical.replace(b"b[i] = 7;", b"b[i] = 8;", 1)
    check(b"b[i] = 8;" in canonical, "regenerate mutated canonical source digest")
    replay("NOT_CERTIFIED", "reject edited model even with both digests refreshed", "MISMATCH",
           override=claim | {"program": edited_model, "canonical": evidence.digest(canonical),
                             "goose": evidence.digest((edited / "mirror.goose").read_bytes())})

    for label, invalid in (
        ("unsafe output name", model.replace("(fn process root", "(fn ../../bad root")),
        ("raw float atom", model.replace("(num 7)", "(num 1.2)")),
        ("invalid float width", model.replace("(num 7)", "(flt 16 1.2)")),
        ("unsafe quoted byte", model.replace("(store p (num 4))", "(lit q 34)")),
        ("ordinary C++ island", model.replace("(store p (num 4))", "(island 1 (decls) (outs))")),
    ):
        try:
            evidence.model_functions(invalid)
        except evidence.EvidenceError:
            check(True, "reject " + label)
        else:
            check(False, "reject " + label)

    run_command = subprocess.run

    def failed_with_misleading_token(command, *args, **kwargs):
        if command[0] == str(certify.TSCERT):
            return subprocess.CompletedProcess(
                command, 0, "CHECK_FAIL\nDIAG\tCHECK_OK\t5\tintentional model failure\n", "")
        return run_command(command, *args, **kwargs)

    with patch("certify.subprocess.run", side_effect=failed_with_misleading_token):
        result = certify_once(replay=claim)
    check(result["result"] == "NOT_CERTIFIED" and
          any(root["status"] == "CHECK_FAIL" for root in result["roots"]),
          "a diagnostic token cannot override a failed Coq check", result.get("problems"))

    helpers = work / "helper.cpp"
    helpers.write_text("""#include <topstack/grow_buf.hpp>
static int twice(int x) { return x + x; }
void kernel(int n) {
    topstack::GrowBuf<int> b;
    int i = twice(n);
    if (!b.push(i)) return;
}
""")
    hidden = work / "helper.json"
    result = certify.certify(helpers, include, goose, cxx, flags, native=True, emit_certificate=hidden)
    check(result["result"] == "CERTIFIED", "emit certificate for internal helper", result.get("problems"))
    with patch("certify.fn_sexp", side_effect=AssertionError("replay invoked lowering")):
        result = certify.certify(helpers, include, goose, cxx, flags, native=True,
                                 replay=evidence.read_certificate(hidden))
    check(result.get("translation_replayed"), "replay caller with internal helper", result.get("problems"))


def runtime_scalar(work, goose, cxx):
    # The expression strings in these source files are checked by Coq's
    # provider_cpp/caller_cpp/provider_goose/caller_goose examples.
    points = [-2147483648, -2147483647, -1073741824, -3, -1, 0, 1, 9,
              1073741823, 2147483646, 2147483647]
    cpp_driver = work / "driver.cpp"
    cpp_driver.write_text("#include <cstdio>\nint caller(int);\nint main() {\n" +
                          "".join(f'  std::printf("%d\\n", caller({n}));\n' for n in points) + "}\n")
    exe = work / "scalar-cpp"
    flags = ["-std=c++20", "-O2", "-fwrapv"]
    objects = []
    for file in (FIXTURES / "provider.cpp", FIXTURES / "caller.cpp", cpp_driver):
        obj = work / (file.stem + ".o")
        subprocess.run([cxx, *flags, "-c", str(file), "-o", str(obj)], check=True)
        objects.append(str(obj))
    subprocess.run([cxx, *objects, "-o", str(exe)], check=True)
    cpp = subprocess.check_output([str(exe)], text=True, timeout=30).splitlines()
    goose_program = work / "scalar.goose"
    goose_program.write_text((FIXTURES / "linked.goose").read_text() + "\nfn main() {\n" +
                             "".join(f"    print(h_caller({n}));\n" for n in points) + "}\n")
    subprocess.run([goose, "check", str(goose_program), "--color", "never"], check=True, timeout=30)
    mirrored = subprocess.check_output([goose, "run", str(goose_program), "--color", "never"],
                                       text=True, timeout=60).splitlines()
    model = [str((3 * n + 7 + 2**31) % 2**32 - 2**31) for n in points]
    check(cpp == mirrored == model, "linked C++ and Goose agree on 11 signed boundary cases",
          {"cpp": cpp, "goose": mirrored, "expected": model})


def replay_structs(work, include, goose, cxx):
    flags = ["-std=c++20", "-fwrapv", "-ffp-contract=off", "-frounding-math"]
    fixtures = HERE / "tests" / "certified"
    floats = work / "floating_literals.cpp"
    floats.write_text("""#include <topstack/grow_buf.hpp>
void kernel() {
    topstack::GrowBuf<float> b;
    float x = -1.25f;
    if (!b.push(x)) return;
}
""")
    for source, names in (
        (fixtures / "c09_object_methods.cpp", {"Tally"}),
        (fixtures / "c11_nested_fields.cpp", {"Point", "Segment"}),
        (fixtures / "c13_string_literal.cpp", set()),
        (floats, set()),
    ):
        fixture = source.name
        saved = work / f"{source.stem}.json"
        result = certify.certify(source, include, goose, cxx, flags, native=True, emit_certificate=saved)
        check(result["result"] == "CERTIFIED", f"emit structure evidence for {fixture}", result.get("problems"))
        claim = evidence.read_certificate(saved)
        records, _ = evidence.witness_symbols(claim["program"])
        check(records == names, f"cover all required records for {fixture}", records)
        with patch("certify.fn_sexp", side_effect=AssertionError("replay invoked the C++ lowerer")), \
             patch("certify.struct_sexp", side_effect=AssertionError("replay invoked the struct lowerer")):
            result = certify.certify(source, include, goose, cxx, flags, native=True, replay=claim)
            check(result.get("translation_replayed"), f"replay {fixture} independently", result.get("problems"))
            if names:
                name = sorted(names)[0]
                wrong = claim | {"program": claim["program"].replace(f"(struct {name} (fields", "(struct Other (fields", 1)}
                result = certify.certify(source, include, goose, cxx, flags, native=True, replay=wrong)
                check(any("different structure set" in problem for problem in result["problems"]),
                      f"reject substituted structure in {fixture}", result)

    try:
        evidence.witness_symbols(
            "(file (structs (struct S (fields) (fields))) (fns (fn f root (params) ())))"
        )
    except evidence.EvidenceError:
        check(True, "reject duplicate structure sections")
    else:
        check(False, "reject duplicate structure sections")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--include", type=Path, required=True)
    parser.add_argument("--goose", required=True)
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        work = Path(scratch)
        replay_tests(work, args.include.resolve(), args.goose, args.cxx)
        replay_structs(work, args.include.resolve(), args.goose, args.cxx)
        runtime_scalar(work, args.goose, args.cxx)


if __name__ == "__main__":
    main()

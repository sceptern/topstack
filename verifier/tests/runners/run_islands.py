#!/usr/bin/env python3
"""Replay mixed C++ certificates and reject forged ranges and effects."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]  # V22: run from tests/runners

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import certify
from run_certificates import check
import translation_evidence as evidence

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "certified"


def run(work, include, goose, cxx):
    flags = ["-fwrapv"]

    def certify_once(source, **kwargs):
        return certify.certify(source, include, goose, cxx, flags, native=True, **kwargs)

    def replay(source, claim, label, error=None):
        with patch("certify.fn_sexp", side_effect=AssertionError("replay lowered a function")), \
             patch("certify.struct_sexp", side_effect=AssertionError("replay lowered a record")):
            try:
                result = certify_once(source, replay=claim)
            except evidence.EvidenceError as exc:
                result = {"result": "NOT_CERTIFIED", "problems": [str(exc)]}
        if error is None:
            check(result.get("translation_replayed"), label, result.get("problems"))
        else:
            check(result["result"] == "NOT_CERTIFIED" and any(error in p for p in result["problems"]),
                  label, result.get("problems"))

    # V89: ordinary statements are not proved, and the report must say which, unless they only read or print plain values
    head = "#include <cstdio>\n#include <cstdlib>\n#include <cmath>\n#include <vector>\n#include <topstack/stack.hpp>\n#include <topstack/grow_buf.hpp>\n"
    for name, before, body, want in (
            ("virtual_call", "struct C { virtual int area(int k) { return 10 / k; } };", "C c;\nint a = c.area(0); std::printf(\"%d\\n\", a);", [9, 10]),
            ("vector_index", "", "std::vector<int> v;\nint a = v[500000]; std::printf(\"%d\\n\", a);", [9, 10]),
            ("index_in_print", "", "std::vector<int> v;\nstd::printf(\"%d\\n\", v[500000]);", [9, 10]),
            ("call_in_print", "struct C { virtual int area(int k) { return 10 / k; } };", "C c;\nstd::printf(\"%d\\n\", c.area(0));", [9, 10]),
            ("deref_in_print", "", "std::vector<int> v;\nstd::printf(\"%d\\n\", *v.begin());", [9, 10]),
            ("only_io", "", "int n = 0;\n{ int n_ = n; if (std::scanf(\"%d\", &n_) != 1) std::abort(); n = n_; } std::printf(\"%d / 2\\n\", n);", [])):
        f = work / f"ordinary_{name}.cpp"
        f.write_text(head + before + "\nvoid topstack_main() { topstack::GrowBuf<int> b; if (!b.push(1)) { return; }\n" + body + " }\nint main() { topstack_main(); return 0; }\n")
        r = certify.certify(f, include, goose, cxx, flags)
        check(r["result"] == "CERTIFIED" and r["ordinary"]["lines"] == want, f"report the unproved statements: {name}", (r["problems"], r.get("ordinary")))

    mixed = FIXTURES / "c16_mixed_ordinary.cpp"
    helper = FIXTURES / "c19_island_ref_param.cpp"
    claims = []
    for source in (mixed, helper):
        saved = work / (source.stem + ".json")
        generated = work / source.stem
        result = certify_once(source, keep=generated, emit_certificate=saved)
        check(result["result"] == "CERTIFIED", "emit " + source.name, result["problems"])
        claim = evidence.read_certificate(saved)
        replay(source, claim, "independently replay " + source.name)
        claims.append((claim, generated))

    claim, _ = claims[0]
    first, *others = claim["islands"]
    replay(mixed, claim | {"islands": [first, *others, first]}, "reject duplicate spans", "duplicate")
    replay(mixed, claim | {"islands": [first, *others[1:]]}, "reject an island with no span", "different islands")
    key, start, end = first
    replay(mixed, claim | {"islands": [[key, start + 1, end], *others]},
           "reject an island starting inside an expression", "outside a certified statement block")
    # Extend the statement group to include the following TopStack object.
    text = mixed.read_bytes()
    grow = text.index(b"topstack::GrowBuf<int> bins;") + len(b"topstack::GrowBuf<int> bins;")
    enlarged = [[key, start, grow if key == 2 else end] for key, start, end in claim["islands"]]
    replay(mixed, claim | {"islands": enlarged}, "reject an island that swallows TopStack storage",
           "touches certified code or storage")

    claim, generated = claims[1]
    changed = claim["program"].replace("(outs out)", "(outs )", 1)
    model = work / "changed.sexp"
    model.write_text(changed)
    edits = work / "changed"
    edits.mkdir()
    result = subprocess.run([str(certify.TSCERT), "emit", str(model), str(edits)],
                            capture_output=True, text=True, check=True)
    check(result.stdout.splitlines()[0] == "CHECK_OK", "edited island model alone passes Coq", result.stdout)
    old = (generated / "canonical.cpp").read_bytes()
    original_function = (generated / "fn_parse_count.cpp").read_bytes()
    changed_cpp = old.replace(original_function, (edits / "fn_parse_count.cpp").read_bytes())
    check(changed_cpp != old, "regenerate both digests for the false effect summary")
    replay(helper, claim | {"program": changed, "canonical": evidence.digest(changed_cpp),
                            "goose": evidence.digest((edits / "mirror.goose").read_bytes())},
           "reject an omitted by-reference write despite refreshed digests", "writes out")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include", type=Path, required=True)
    parser.add_argument("--goose", required=True)
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        run(Path(temp), args.include.resolve(), args.goose, args.cxx)

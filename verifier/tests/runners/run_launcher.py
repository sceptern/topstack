#!/usr/bin/env python3
"""Regression tests for the V15 launcher and GrowBuf resource failures."""
import sys as _sys, pathlib as _pl; _sys.path[:0] = [str(_pl.Path(__file__).resolve().parents[2]), str(_pl.Path(__file__).resolve().parent)]  # V22: run from tests/runners
import argparse
import os
import shlex
import signal
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--include", type=Path, required=True)
    parser.add_argument("--goose", required=True)
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    include = args.include.resolve()
    env = dict(os.environ, TOPSTACK_INCLUDE=str(include),
               GOOSE=args.goose, ASAN_OPTIONS="detect_leaks=0", UBSAN_OPTIONS="halt_on_error=1")
    launcher = [sys.executable, str(HERE / "topstack_launcher.py"), args.cxx]
    flags = ["-std=c++20", "-I", str(include)]

    with TemporaryDirectory() as tmp:
        work = Path(tmp)

        def write(name, data):
            (work / name).write_text(data)

        def check(label, command, wanted=None, output=None, *, status=None, extra_env=None):
            result = subprocess.run(command, cwd=work, env=env | (extra_env or {}), text=True,
                                    capture_output=True, timeout=120)
            log = result.stdout + result.stderr
            if (wanted is None) != (result.returncode == 0) or (wanted and wanted not in log) \
                    or (status is not None and result.returncode != status):
                raise AssertionError(f"{label}: exit {result.returncode}\n{log}")
            if output and (work / output).exists() != (wanted is None):
                raise AssertionError(f"{label}: unexpected object-file state")
            print(f"ok {label}", flush=True)

        header = "#pragma once\n#include <topstack/grow_buf.hpp>\n"
        write("buffer.hpp", header + "inline void h() { topstack::GrowBuf<int> b; }\n")
        write("nested.hpp", '#pragma once\n#include "buffer.hpp"\n')
        write("header_client.cpp", '#include "nested.hpp"\nvoid f() { h(); }\n')
        check("transitive project header", launcher + flags + ["-c", "header_client.cpp", "-o", "header.o"],
              "TopStack use in a project header", "header.o")

        write("plain header.hpp", "#pragma once\ninline int one() { return 1; }\n")
        write("plain source.cpp", '#include "plain header.hpp"\nint main() { return one() - 1; }\n')
        write("inner.rsp", shlex.join(flags + ["-c", "plain source.cpp", "-o", "plain output.o"]))
        write("outer.rsp", "@inner.rsp")
        check("nested response file with spaces", launcher + ["@outer.rsp"], output="plain output.o")
        write("bad.rsp", shlex.join(flags + ["-c", "header_client.cpp", "-o", "rsp.o"]))
        check("response file goes through verifier", launcher + ["@bad.rsp"],
              "TopStack use in a project header", "rsp.o")
        write("quoted.rsp", r'-std=c++20 -c "plain\ source.cpp" -o plain\ escaped.o')
        check("GNU backslash inside quoted response argument", launcher + ["@quoted.rsp"],
              output="plain escaped.o")
        write("unterminated.rsp", '"plain source.cpp')
        check("unterminated response-file quote", launcher + ["@unterminated.rsp"], "unterminated quote")
        write("forced.rsp", '-c "plain source.cpp" -include buffer.hpp -o forced.o')
        check("blocked compiler flag inside response file", launcher + ["@forced.rsp"],
              "compile flag '-includebuffer.hpp' is not allowed", "forced.o")
        write("cycle.rsp", "@cycle.rsp")
        check("cyclic response file", launcher + ["@cycle.rsp"], "recursive response file")
        check("missing response file", launcher + ["@absent.rsp"], "build blocked")
        check("combined compile and link", launcher + flags + ["plain source.cpp", "-o", "combined"],
              "expected a single C++ compile", "combined")
        check("multiple source inputs", launcher + flags + ["-c", "plain source.cpp", "header_client.cpp"],
              "expected exactly one C++ source")
        check("ordinary object link", launcher + ["plain output.o", "-o", "app"], output="app")
        check("ordinary executable", [str(work / "app")])
        # V23: one mode. The old tier modes are refused with an explanation; the audit
        # policy only warns about a file that does not certify, and compiles it.
        check("removed tier mode", launcher + flags + ["-c", "plain source.cpp", "-o", "mixed.o"],
              "no longer supported", "mixed.o", extra_env={"TOPSTACK_REQUIRE": "mixed"})
        write("unguarded.cpp", "#include <topstack/grow_buf.hpp>\nvoid f(int i) {\n"
              "    topstack::GrowBuf<int> b;\n    if (!b.push(1)) return;\n    b[i] = 2;\n}\n")
        check("not certified: blocked", launcher + flags + ["-fwrapv", "-c", "unguarded.cpp", "-o", "ung.o"],
              "build blocked", "ung.o")
        check("not certified: audit policy warns and compiles",
              launcher + flags + ["-fwrapv", "-c", "unguarded.cpp", "-o", "ung.o"], output="ung.o",
              extra_env={"TOPSTACK_POLICY": "audit"})

        write("unsafe.hpp", "#ifndef PROJECT_GUARD\n#define PROJECT_GUARD\n"
              "#if 0\n#endif\n#endif\n")
        write("deep.hpp", '#include "unsafe.hpp"\n')
        write("directives.cpp", '#include "deep.hpp"\nvoid f() {}\n')
        # V106: conditional code is fine in a header where both compilers see the same
        check("conditional in a transitive header that reads the same", launcher + flags + ["-c", "directives.cpp", "-o", "directives.o"],
              output="directives.o")
        write("unsafe.hpp", "#ifndef PROJECT_GUARD\n#define PROJECT_GUARD\n"
              "#ifdef __clang__\ninline int which() { return 1; }\n#else\ninline int which() { return 2; }\n#endif\n#endif\n")
        write("differs.cpp", '#include "deep.hpp"\nvoid f() {}\n')
        check("reject a transitive header that differs between compilers even when the source is ordinary",
              launcher + flags + ["-c", "differs.cpp", "-o", "differs.o"],
              "unsafe.hpp: g++ and clang++ see different code", "differs.o")
        write("guarded.hpp", "#ifndef WORK_PROJECT_GUARDED_HPP\n#define WORK_PROJECT_GUARDED_HPP\n"
              "inline int ordinary() { return 2; }\n#endif // WORK_PROJECT_GUARDED_HPP\n")
        write("guarded.cpp", '#include "guarded.hpp"\nint f() { return ordinary(); }\n')
        check("ordinary transitive include guards", launcher + ["-c", "guarded.cpp", "-o", "guarded.o"],
              output="guarded.o")
        check("reject unsafe environment include search",
              launcher + ["-c", "guarded.cpp", "-o", "env.o"], "compiler environment overrides",
              "env.o", extra_env={"CPATH": str(work)})
        write("toppath.cpp", "#include <topstack/grow_buf.hpp>\nvoid p() {}\n")
        (work / "topstack").mkdir()
        write("topstack/grow_buf.hpp", "namespace topstack {}\n")
        check("check pinned headers before classifying ordinary code",
              launcher + ["-I.", *flags, "-c", "toppath.cpp", "-o", "pin.o"],
              "is not the pinned TopStack header", "pin.o")
        write("project-failure.hpp", '#include "ghost.hpp"\n')
        write("deps.cpp", '#include <project-failure.hpp>\nint f() { return 2; }\n')
        # Native lookup of a quoted transitive include must work, even on an ORDINARY source.
        check("missing transitive include fails closed",
              launcher + ["-I.", "-c", "deps.cpp", "-o", "deps.o"], "parse failure", "deps.o")

        bodies = """
HELPER int twice(int n) { return n + n; }
void kernel(int n) {
    topstack::GrowBuf<int> b;
    int x = twice(n);
    if (!b.push(x)) return;
}
"""
        write("public.cpp", header.replace("#pragma once\n", "") + bodies.replace("HELPER ", ""))
        write("private.cpp", header.replace("#pragma once\n", "") + bodies.replace("HELPER", "static"))
        check("public certified helper rejected",
              launcher + flags + ["-fwrapv", "-c", "public.cpp", "-o", "public.o"],
              "certified helper twice must have internal linkage", "public.o")
        check("static certified helper accepted",
              launcher + flags + ["-fwrapv", "-c", "private.cpp", "-o", "private.o"], output="private.o")
        write("external.cpp", "int twice(int);\nint main() { return twice(1); }\n")
        check("external declaration compiles", launcher + flags + ["-c", "external.cpp", "-o", "external.o"])
        check("other translation unit cannot link to static helper",
              launcher + ["private.o", "external.o", "-o", "external"], "undefined reference", "external")

        write("method.cpp", '#include <topstack/grow_buf.hpp>\n'
              'struct Record { topstack::GrowBuf<int> b; bool fill() { '
              'if (!b.push(1)) return false; return true; } };\n'
              'void run() { Record r; if (!r.fill()) return; }\n')
        check("public certified object methods rejected",
              launcher + flags + ["-c", "method.cpp", "-o", "method.o"],
              "certified object Record must be in an unnamed namespace", "method.o")
        write("method-local.cpp", (work / "method.cpp").read_text()
              .replace("struct Record", "namespace { struct Record").replace("};\n", "}; }\n"))
        check("unnamed-namespace certified object accepted",
              launcher + flags + ["-c", "method-local.cpp", "-o", "method-local.o"],
              output="method-local.o")
        # V32: the launcher marks buffer and pool reference parameters `__restrict` by itself,
        # certifies that copy and compiles it; quoted includes and the dependency file still
        # name the original.
        c71 = (HERE / "tests/certified/c71_restrict_buffers.cpp").read_text().replace(" __restrict", "")
        write("local.hpp", "#pragma once\ninline int local_value() { return 3; }\n")
        write("marked.cpp", c71.replace("#include <cstdint>", '#include <cstdint>\n#include "local.hpp"', 1))
        check("auto __restrict on buffer parameters",
              launcher + flags + ["-fwrapv", "-MD", "-MF", "marked.d", "-c", "marked.cpp", "-o", "marked.o"],
              output="marked.o")
        copy = (work / "marked.o.restrict" / "marked.cpp").read_text()
        dep = (work / "marked.d").read_text()
        if copy.count("& __restrict") != 3 or copy.replace(" __restrict", "") != (work / "marked.cpp").read_text():
            raise AssertionError("auto __restrict: the copy is not the source with three parameters marked")
        if "marked.o.restrict" in dep or str(work / "marked.cpp") not in dep or "local.hpp" not in dep:
            raise AssertionError(f"auto __restrict: dependency file does not name the original\n{dep}")
        print("ok auto __restrict copy and dependency file", flush=True)
        result = subprocess.run(launcher + flags + ["-fwrapv", "-c", "marked.cpp", "-o", "marked2.o"],
                                cwd=work, env=env, text=True, capture_output=True, timeout=120)
        if "3 parameter(s) marked __restrict" not in result.stderr:
            raise AssertionError(f"auto __restrict: no note in the build output\n{result.stderr}")
        print("ok auto __restrict note", flush=True)
        check("auto __restrict off", launcher + flags + ["-fwrapv", "-c", "marked.cpp", "-o", "off.o"],
              output="off.o", extra_env={"TOPSTACK_AUTO_RESTRICT": "0"})
        if (work / "off.o.restrict").exists():
            raise AssertionError("auto __restrict off: a copy was written")
        # V69: a loop over a function's own byte buffers is compiled as a function of its own.
        write("bytes.cpp", """#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void blend(int n, int rounds) {
    if (n < 1 || n > 1000000) return;
    topstack::GrowBuf<unsigned char> a;
    topstack::GrowBuf<unsigned char> b;
    topstack::GrowBuf<unsigned char> c;
    for (int i = 0; i < n; i++) {
        if (!a.push(static_cast<unsigned char>(i * 7))) return;
        if (!b.push(static_cast<unsigned char>(i * 3))) return;
        if (!c.push(static_cast<unsigned char>(0))) return;
    }
    for (int r = 0; r < rounds; r++) {
        // mix the two
        for (int i = 0; i < n; i++) { c[i] = static_cast<unsigned char>((a[i] + b[i] + r) / 2); }
    }
    int sum = 0;
    for (int i = 0; i < n; i++) { sum += c[i]; }
    std::printf("%d\\n", sum);
}
int main() { blend(1000, 3); }
""")
        check("auto __restrict on a loop over local byte buffers",
              launcher + flags + ["-fwrapv", "-c", "bytes.cpp", "-o", "bytes.o"], output="bytes.o")
        copy = (work / "bytes.o.restrict" / "bytes.cpp").read_text()
        if copy.count("__restrict") < 3:
            raise AssertionError(f"auto __restrict: no loop was moved\n{copy}")
        write("twice.cpp", c71.replace("add_bytes(a, b);", "add_bytes(a, a);"))
        check("auto __restrict keeps the original's refusal",
              launcher + flags + ["-fwrapv", "-c", "twice.cpp", "-o", "twice.o"],
              "one variable is passed by reference twice", "twice.o")
        write("address.cpp", (work / "private.cpp").read_text() + "\nauto escaped = &twice;\n")
        check("ordinary code cannot expose a helper address",
              launcher + flags + ["-fwrapv", "-c", "address.cpp", "-o", "address.o"],
              "ordinary code calls or references the certified helper twice", "address.o")
        write("export.hpp", "namespace { int twice(int); }\nauto exported = &twice;\n")
        write("header-export.cpp", (work / "private.cpp").read_text()
              .replace("static int twice(int n) { return n + n; }",
                       "namespace { int twice(int n) { return n + n; } }")
              .replace("#include", '#include "export.hpp"\n#include', 1))
        check("transitive source glue cannot expose a helper address from a header",
              launcher + flags + ["-fwrapv", "-c", "header-export.cpp", "-o", "export.o"],
              "ordinary code calls or references the certified helper twice", "export.o")

        probe = str(HERE / "tests/probes/v15_growbuf_failure.cpp")
        check("build resource-failure probe with UBSan",
              [args.cxx, *flags, "-O1", "-fsanitize=undefined", "-Wl,--wrap=mprotect", probe, "-o", "uv"])
        check("failed initial reservation", [str(work / "uv"), "fail-reserve"])
        check("build capacity probe with ASan and UBSan",
              [args.cxx, *flags, "-O1", "-no-pie", "-fsanitize=address,undefined", "-Wl,--wrap=mprotect", probe, "-o", "av"])
        check("reservation boundary and recovery", [str(work / "av")])
        check("failed commits and successful retries", [str(work / "av"), "fail-commit"])
        check("failed buffer alignment leaves its backing stack usable", [str(work / "av"), "fail-alignment"])
        check("all StackSet slots in use and slot reuse", [str(work / "uv"), "exhaust-set"],
              "more than 63 GrowBufs", status=-signal.SIGABRT)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Compiler launcher that certifies every C++ compile that uses TopStack.

Use it as CMAKE_CXX_COMPILER_LAUNCHER (or prefix any compile command with it):

    cmake -DCMAKE_CXX_COMPILER_LAUNCHER=/path/to/topstack_launcher.py ...

There is one mode. A file that uses TopStack is compiled only if certify.py
certifies it; a file that does not use TopStack is compiled unchanged. Each certified root
is proved by Goose, by the direct Coq check, or both (the report's "proof" field).
Response files are expanded once, for both checking and compilation.

    TOPSTACK_INCLUDE      TopStack include directory (default: the include/ directory of
                          the TopStack checkout this verifier is in)
    GOOSE                 Goose compiler (default: goose on PATH)
    TOPSTACK_POLICY       strict (default): a file that is not certified fails the build
                          audit: it only warns, and the file is compiled anyway
    TOPSTACK_REPORT_DIR   optional: write <file>.certify.json reports here

Accepted commands: one C++ source per -c compile, and object-only links.
"""
import json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SOURCE_EXT = (".cpp", ".cc", ".cxx", ".C", ".c++")


def response_tokens(contents):
    """GNU driver quoting: backslash escapes the next character, even inside quotes."""
    args = []
    token = []
    quote = None
    active = False
    chars = iter(contents)
    for char in chars:
        if char == "\\":
            escaped = next(chars, None)
            if escaped is None:
                raise ValueError("trailing escape in response file")
            token.append(escaped)
            active = True
        elif quote is not None:
            if char == quote:
                quote = None
            else:
                token.append(char)
        elif char in ("'", '"'):
            quote = char
            active = True
        elif char in " \t\r\n\f\v":
            if active:
                args.append("".join(token))
                token.clear()
                active = False
        else:
            token.append(char)
            active = True
    if quote is not None:
        raise ValueError("unterminated quote in response file")
    if active:
        args.append("".join(token))
    return args


def expand_response_files(args, ancestors=()):
    """Expand paths relative to the driver working directory, as GCC and Clang do."""
    if len(ancestors) >= 32:
        raise ValueError("response files nested too deeply")
    expanded = []
    for arg in args:
        if not arg.startswith("@"):
            expanded.append(arg)
            continue
        path = Path(arg[1:]).resolve(strict=True)
        if path in ancestors:
            raise ValueError(f"recursive response file {path}")
        contents = path.read_bytes().decode("utf-8")
        if "\0" in contents or contents.startswith("\ufeff"):
            raise ValueError(f"unsupported encoding in response file {path}")
        expanded.extend(expand_response_files(response_tokens(contents), (*ancestors, path)))
    return expanded


DRIVER_ENV = ("CPATH", "CPLUS_INCLUDE_PATH", "C_INCLUDE_PATH", "GCC_EXEC_PREFIX",
              "COMPILER_PATH", "CCC_OVERRIDE_OPTIONS", "DEPENDENCIES_OUTPUT",
              "SUNPRO_DEPENDENCIES", "SDKROOT", "CLANG_CONFIG_FILE")


def certified_invocation(args):
    """Classify the supported compile and link commands before running the driver."""
    from certify import ALLOWED_FLAGS, normalize_flags

    flags = normalize_flags(args)
    if "-c" not in flags:
        # Allow the object/library-only form emitted by CMake. Compilation and
        # preprocessing options, source inputs and unrecognized options are refused.
        link_option = re.compile(
            r"-o.+|-L.+|-l[\w.+:-]+|-Wl,[-\w,=.+:/]+|-pthread|-shared|-pie|-no-pie|"
            r"-f(no-)?(PIC|pic|PIE|pie)|-fsanitize=[\w,-]+|-O[0-3sz]?|-g\d?"
        )
        link_input = re.compile(r".+\.(o|obj|a|so(\.\d+)*|lo)")
        if (any(not a.startswith("-") and a.endswith((".o", ".obj", ".a", ".lo")) for a in flags)
                and all(link_option.fullmatch(a) or
                        (not a.startswith("-") and link_input.fullmatch(a)) for a in flags)):
            return None, ()
        raise ValueError("expected a single C++ compile with -c or an object-only link")
    srcs = [a for a in flags if not a.startswith("-")]
    if len(srcs) != 1 or not srcs[0].endswith(SOURCE_EXT):
        raise ValueError("expected exactly one C++ source input in a certified compile")
    src = srcs[0]
    options = [a for a in flags if a != src]
    for flag in options:
        if not ALLOWED_FLAGS.fullmatch(flag) or flag.startswith("--"):
            raise ValueError(f"compile flag {flag!r} is not allowed on the certified path")
    return Path(src), options

def certified_gate(src, include, cxx, goose, flags, *, audit):
    from certify import certify
    try:
        rep = certify(src.resolve(), include, goose, cxx, flags, native=True)
    except (OSError, ValueError) as exc:
        rep = {"result": "NOT_CERTIFIED", "roots": [], "problems": [str(exc)]}
    out = os.environ.get("TOPSTACK_REPORT_DIR")
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / (src.name + ".certify.json")).write_text(json.dumps(rep, indent=1) + "\n")
    print(f"topstack: {src.name}: {rep['result']}", file=sys.stderr)
    if rep["result"] not in ("CERTIFIED", "ORDINARY"):
        for p in rep["problems"][:5]:
            print(f"topstack:   {p}", file=sys.stderr)
        if not audit:
            print(f"topstack: build blocked for {src}", file=sys.stderr)
            return 1
        print(f"topstack: WARNING {src} is not certified (audit policy)", file=sys.stderr)
    checked_command = [cxx, *flags, "-I" + str(include), str(src.resolve())]
    os.execvp(cxx, checked_command)

def main(argv):
    if len(argv) < 2:
        print(__doc__, file=sys.stderr); return 2
    cmd = argv[1:]
    require = os.environ.get("TOPSTACK_REQUIRE")
    if require and require.lower() != "certified":
        print(f"topstack: TOPSTACK_REQUIRE={require} is no longer supported: since V23 there is one "
              "mode, and every file that uses TopStack must be certified (TOPSTACK_POLICY=audit "
              "only warns)", file=sys.stderr)
        return 2
    policy = os.environ.get("TOPSTACK_POLICY", "strict").lower()
    if policy not in ("strict", "audit"):
        print(f"topstack: unknown TOPSTACK_POLICY={policy}", file=sys.stderr); return 2
    audit = policy == "audit"
    try:
        args = expand_response_files(cmd[1:])
        overridden = [name for name in DRIVER_ENV if os.environ.get(name)]
        if overridden:
            raise ValueError("compiler environment overrides: " + ", ".join(overridden))
        src, flags = certified_invocation(args)
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        if audit:
            print(f"topstack: WARNING not checked: {exc} (audit policy)", file=sys.stderr)
            os.execvp(cmd[0], cmd)
        print(f"topstack: build blocked: {exc}", file=sys.stderr)
        return 1
    cmd = [cmd[0], *args]
    if src is None:
        os.execvp(cmd[0], cmd)
    if not any(f.startswith("-std=") for f in flags):
        flags.insert(0, "-std=c++20")
    include = os.environ.get("TOPSTACK_INCLUDE") or (str(HERE.parent / "include") if (HERE.parent / "include" / "topstack").is_dir() else None)
    if not include:
        print("topstack: TOPSTACK_INCLUDE is not set", file=sys.stderr); return 2
    return certified_gate(src, Path(include).resolve(), cmd[0], os.environ.get("GOOSE", "goose"), flags,
                          audit=audit)

if __name__ == "__main__":
    sys.exit(main(sys.argv))

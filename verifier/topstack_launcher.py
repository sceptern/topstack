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
    TOPSTACK_SUMMARY_DIR  optional (V46): certified files write their summaries here, and
                          certified code may call functions that a project header declares
                          and another certified file defines (certify that file first, for
                          example in a target this one depends on). Each certified object
                          gets <object>.topstack.json, and links are checked: every such call
                          must link the certified version it was checked against, and no
                          other code may refer to those functions
    TOPSTACK_CACHE_DIR    optional (V46): reuse the verdict of an identical earlier check
    TOPSTACK_AUTO_RESTRICT  1 (default): add `__restrict` to every GrowBuf and SlotPool
                          reference parameter the checker allows (auto_restrict.py), certify
                          that copy and compile it; 0: compile the file as written

With TOPSTACK_AUTO_RESTRICT=1 the copy is written next to the object file
(<object>.restrict/<source name>); the compile reads the original's directory with -iquote,
maps the copy's directory back to it in file names (-ffile-prefix-map), and the dependency
file names the original source. If the copy is not certified, the original is certified and
compiled as written.

Accepted commands: one C++ source per -c compile, and object-only links.
"""
import json, os, re, subprocess, sys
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

def restricted_copy(src, include, cxx, flags, loops=False):
    """V32: the copy with `__restrict` added, its search flag and its count, or None."""
    import tempfile
    from auto_restrict import rewrite
    from certify import normalize_flags
    from clangutil import system_includes
    norm = normalize_flags(flags)
    user = [f for f in norm if f.startswith(("-D", "-U", "-I", "-iquote", "-isystem", "-std="))]
    text, marked = rewrite(src, ["-std=c++20", *user, "-I" + str(include), *system_includes(cxx)], loops=loops)
    if text is None:
        return None
    out = next((f[2:] for f in norm if f.startswith("-o") and len(f) > 2), None)
    folder = Path(out + ".restrict") if out else Path(tempfile.mkdtemp(prefix="topstack-restrict-"))
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder.resolve() / src.name
    copy.write_text(text)
    return copy, "-iquote" + str(src.parent), marked

def fix_depfile(flags, copy, src):
    from certify import normalize_flags
    dep = next((f[3:] for f in normalize_flags(flags) if f.startswith("-MF") and len(f) > 3), None)
    if dep is None:
        out = next((f[2:] for f in normalize_flags(flags) if f.startswith("-o") and len(f) > 2), None)
        if out is None or not any(f in ("-MD", "-MMD") for f in flags):
            return
        dep = str(Path(out).with_suffix(".d"))
    dep = Path(dep)
    if dep.is_file():
        text = dep.read_text()
        for a, b in ((str(copy), str(src)), (str(copy).replace(" ", "\\ "), str(src).replace(" ", "\\ "))):
            text = text.replace(a, b)
        dep.write_text(text)

def link_check(flags):
    """V46 (TRUSTED): a link may contain certified objects that call functions certified in
    other files. Each such call must find, in this link, the object certified with the same
    summary digest, and no object or archive member but the certified ones that import a
    function may refer to it (ordinary code calling it could break what its callers were
    checked to keep). Libraries named with -l and shared libraries are not read: an exported
    function is not called by them unless they were built against this program."""
    inputs = [a for a in flags if not a.startswith("-") and a.endswith((".o", ".obj", ".lo", ".a"))]
    side = {}
    for o in inputs:
        sc = Path(o + ".topstack.json")
        if not o.endswith(".a") and sc.is_file():
            side[o] = json.loads(sc.read_text())
    exports = {}
    for o, d in side.items():
        for e in d.get("exports", ()):
            exports[e["mangled"]] = (e["digest"], o, e["name"])
    problems = []
    for o, d in side.items():
        for i in d.get("imports", ()):
            e = exports.get(i["mangled"])
            if e is None:
                problems.append(f"{o} calls {i['name']}() from {Path(i['from']).name}, whose certified object is not in this link")
            elif e[0] != i["digest"]:
                problems.append(f"{o} was certified against another version of {i['name']}() ({e[1]}): rebuild it")
    if exports and inputs:
        nm = subprocess.run(["nm", "-A", "-u", *inputs], capture_output=True, text=True)
        if nm.returncode != 0:
            problems.append("nm could not list the symbols the objects refer to: " + nm.stderr.strip()[:200])
        for line in nm.stdout.splitlines():
            parts = line.rsplit(None, 2)
            if len(parts) != 3 or parts[1] != "U" or parts[2] not in exports:
                continue
            who = parts[0].rstrip(":").strip()
            if who not in side or parts[2] not in {i["mangled"] for i in side[who].get("imports", ())}:
                problems.append(f"{who} refers to {exports[parts[2]][2]}(), which only certified code that imports it may call")
    return list(dict.fromkeys(problems))

def write_sidecar(flags, rep, src):
    from certify import normalize_flags
    out = next((f[2:] for f in normalize_flags(flags) if f.startswith("-o") and len(f) > 2), None)
    if out is None:
        return
    sc = Path(out + ".topstack.json")
    if rep.get("result") != "CERTIFIED" or not (rep.get("exports") or rep.get("imports")):
        sc.unlink(missing_ok=True); return
    sc.parent.mkdir(parents=True, exist_ok=True)
    sc.write_text(json.dumps({"source": str(src),
                              "exports": [dict(e, digest=rep["summary_digest"]) for e in rep.get("exports", ())],
                              "imports": rep.get("imports", [])}, indent=1) + "\n")

def add_dependencies(flags, files):
    """V46: the object depends on the summaries it imports, so the build recompiles (and
    rechecks) it when a function it calls changes: the files go at the end of the depfile's
    first rule."""
    from certify import normalize_flags
    norm = normalize_flags(flags)
    dep = next((f[3:] for f in norm if f.startswith("-MF") and len(f) > 3), None)
    if dep is None:
        out = next((f[2:] for f in norm if f.startswith("-o") and len(f) > 2), None)
        if out is None or not any(f in ("-MD", "-MMD") for f in flags):
            return
        dep = str(Path(out).with_suffix(".d"))
    dep = Path(dep)
    if not dep.is_file():
        return
    lines = dep.read_text().splitlines()
    end = next((k for k, l in enumerate(lines) if not l.endswith("\\")), len(lines) - 1)
    lines[end] += " " + " ".join(f.replace(" ", "\\ ") for f in files)
    dep.write_text("\n".join(lines) + "\n")

def certified_gate(src, include, cxx, goose, flags, *, audit):
    from certify import certify_cached, summary_name
    src = src.resolve()
    sdir = os.environ.get("TOPSTACK_SUMMARY_DIR")
    sdir = Path(sdir).resolve() if sdir else None
    cache = os.environ.get("TOPSTACK_CACHE_DIR")
    cache = Path(cache).resolve() if cache else None
    def certify(path, include, goose, cxx, flags, native):
        return certify_cached(path, include, goose, cxx, flags, cache=cache, native=native, summaries=sdir,
                              summary_out=sdir / summary_name(src) if sdir else None)
    rep, compiled, extra, copy, made = None, src, [], None, None
    # V69: first with loops over local byte buffers in functions of their own, then without
    for loops in ((True, False) if os.environ.get("TOPSTACK_AUTO_RESTRICT", "1") != "0" else ()):
        try:
            made = restricted_copy(src, include, cxx, flags, loops)
        except (OSError, ValueError, UnicodeError) as exc:
            print(f"topstack: {src.name}: __restrict not added ({exc})", file=sys.stderr)
            made = None
        if made is not None:
            copy, quote, marked = made
            try:
                rep_copy = certify(copy, include, goose, cxx, [*flags, quote], True)
            except (OSError, ValueError) as exc:
                rep_copy = {"result": "NOT_CERTIFIED", "problems": [str(exc)]}
            if rep_copy["result"] == "CERTIFIED":
                rep = dict(rep_copy, file=str(src), auto_restrict=marked)
                compiled = copy
                extra = [quote, f"-ffile-prefix-map={copy.parent}={src.parent}"]
                break
            else:
                copy = None
    if rep is None:
        try:
            rep = certify(src, include, goose, cxx, flags, True)
        except (OSError, ValueError) as exc:
            rep = {"result": "NOT_CERTIFIED", "roots": [], "problems": [str(exc)]}
        if made is not None and rep["result"] == "CERTIFIED":
            print(f"topstack: {src.name}: __restrict not added (the marked copy was not "
                  "certified); compiling the file as written", file=sys.stderr)
    out = os.environ.get("TOPSTACK_REPORT_DIR")
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / (src.name + ".certify.json")).write_text(json.dumps(rep, indent=1) + "\n")
    write_sidecar(flags, rep, src)
    note = f" ({rep['auto_restrict']} parameter(s) marked __restrict)" if rep.get("auto_restrict") else ""
    print(f"topstack: {src.name}: {rep['result']}{note}", file=sys.stderr)
    if rep["result"] not in ("CERTIFIED", "ORDINARY"):
        for p in rep["problems"][:5]:
            print(f"topstack:   {p}", file=sys.stderr)
        if not audit:
            print(f"topstack: build blocked for {src}", file=sys.stderr)
            return 1
        print(f"topstack: WARNING {src} is not certified (audit policy)", file=sys.stderr)
    checked_command = [cxx, *flags, *extra, "-I" + str(include), str(compiled)]
    summaries = sorted({i["summary"] for i in rep.get("imports", ())})
    if copy is None and not summaries:
        os.execvp(cxx, checked_command)
    code = subprocess.run(checked_command).returncode
    if code == 0 and copy is not None:
        fix_depfile(flags, copy, src)
    if code == 0 and summaries:
        add_dependencies(flags, summaries)
    return code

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
        try:
            problems = link_check(args)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            problems = [f"the link check could not read the objects' certification records: {exc}"]
        for p in problems[:10]:
            print(f"topstack: {p}", file=sys.stderr)
        if problems and not audit:
            print("topstack: link blocked", file=sys.stderr)
            return 1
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

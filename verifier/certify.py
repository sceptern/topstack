#!/usr/bin/env python3
"""Certified verification of TopStack C++ (translation validation).

Other TopStack roots use the existing AST validation path:
  1. an UNTRUSTED parser (below) turns its certified functions (those that use
     TopStack, and the file functions they call) and their structs into one surface
     program. Statements of a certified function that are ordinary C++ become islands;
  2. the checker extracted from Coq (certified/ocaml/tscert) checks the file and prints
     every struct and function back as canonical C++, plus one Goose mirror;
  3. TRUSTED (astcmp.py): clang's AST of each certified struct and function equals the
     AST of its canonical text, up to a fixed list of meaning-preserving equivalences,
     and every island is confined, so whatever the parser did, the checked program is
     the code that will be compiled;
  4. the Goose compiler must accept the mirror in strict (checkfree) mode.
  A root is proved either way: Goose accepts the mirror, or its rewritten program passes the
  reflected check of DirectSafety.v (no Goose assumption). The report's "proof" names which.

TRUSTED in this file: file_level_ok(), header_rules(), name_rules(), typedef_rules(),
glue_rules(), the -fwrapv, -fstack-clash-protection, -ffp-contract=off and -frounding-math rules and the calls to astcmp. Everything else may be wrong without making a
CERTIFIED answer wrong.

Result per file: CERTIFIED, ORDINARY (no TopStack), or NOT_CERTIFIED (with reasons).
Ordinary code in a certified file (other functions, classes, globals, islands) is
ordinary C++: it is not checked for memory safety, only for staying out of the way of
the certified code.
"""
from __future__ import annotations
import argparse, ctypes, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from clang import cindex as cl
for _k, _n in ((155, "CXX_PAREN_LIST_INIT_EXPR"), (156, "PACK_INDEXING_EXPR")):      # V96: kinds clang 18 has and its Python
    if len(cl.CursorKind._kinds) <= _k or cl.CursorKind._kinds[_k] is None:           # bindings may not name: refused with a line, not a crash
        setattr(cl.CursorKind, _n, cl.CursorKind(_k))
from clangutil import K, clang_own, gcc_own, kids as _kids, is_scope, system_includes, use_clang_own, walk, topstack_node


class DepCursor:
    """V24: inside a template, a call of a member of a dependent TopStack value
    (`seen.push(v)` with `seen` a `GrowBuf<T>`), or that member, has no spelling in
    libclang: this view gives it the member's name (untrusted, like the whole parser)."""
    def __init__(self, c, name):
        self._c = c
        self.spelling = name
    def __getattr__(self, a):
        return getattr(self._c, a)
    def __eq__(self, o):
        return (o._c if isinstance(o, DepCursor) else o) == self._c
    def __hash__(self):
        return hash(self._c)


def dep_member_name(m):
    """The member a dependent `x.m` names (the last identifier of its tokens)."""
    toks = [t.spelling for t in m.get_tokens()]
    if len(toks) >= 3 and toks[-2] in (".", "->") and re.fullmatch(r"[A-Za-z_]\w*", toks[-1]):
        return toks[-1]
    return None


def kids(c):
    out = _kids(c)
    if not TPARAMS:
        return out
    res = []
    for x in out:
        if x.kind == K.MEMBER_REF_EXPR and x.spelling == "" and x.referenced is None and (n := dep_member_name(x)):
            x = DepCursor(x, n)
        elif x.kind == K.CALL_EXPR and x.spelling == "" and x.referenced is None:
            ks = _kids(x)
            if ks and ks[0].kind == K.MEMBER_REF_EXPR and ks[0].spelling == "" and (n := dep_member_name(ks[0])):
                x = DepCursor(x, n)
        res.append(x)
    return res
import astcmp
import parallel
import everyday
import virtual_calls
import translation_evidence as evidence

HERE = Path(__file__).resolve().parent
TSCERT = HERE / "certified" / "ocaml" / "tscert"
# Library configuration macros that only switch on extra checks or change paging behaviour.
CONFIG_MACROS = r"(NDEBUG|TOPSTACK_NO_HUGE_PAGES|TOPSTACK_PREFAULT|TOPSTACK_PREFAULT_WINDOW=\d+|TOPSTACK_NO_FAIL|TOPSTACK_CHECKED_REFS|TOPSTACK_POOL_CHECKS(=[01])?)"
ALLOWED_FLAGS = re.compile(r"-D" + CONFIG_MACROS + r"|-U" + CONFIG_MACROS + r"|-I.+|-iquote.+|-isystem.+|-std=(c|gnu)\+\+(20|23|2a|2b)|-O[0-3sz]?|-g\d?|-W[\w=-]*|-f(no-)?(exceptions|rtti|PIC|pic|PIE|pie|wrapv|trapv|stack-clash-protection|fp-contract=(off|on|fast)|rounding-math|sanitize=[\w,-]+|sanitize-trap=[\w,-]+|diagnostics[\w=-]*|stack-protector[\w-]*)|-pthread|-m64|-c|-o.+|-MD|-MMD|-MF.+|-MT.+")
PINS = json.loads((HERE / "certified" / "topstack_pins.json").read_text())["sha256"]

def normalize_flags(flags):
    """Join split options (`-I dir`, `-o file`, ...) so each flag is one string."""
    out, it = [], iter(flags)
    for f in it:
        if f in ("-I", "-iquote", "-isystem", "-D", "-U", "-o", "-MF", "-MT", "-include", "-imacros"):
            out.append(f + next(it, ""))
        else:
            out.append(f)
    return out
RESERVED = re.compile(r"__|_[A-Z]")
BUILTINS = {"__builtin_add_overflow", "__builtin_sub_overflow", "__builtin_mul_overflow"}
def reserved(name): return bool(RESERVED.match(name)) and name not in BUILTINS

class NotCertifiable(Exception): pass

# ---------------------------------------------------------------- TRUSTED part
def in_file(c, path): return c.location.file is not None and c.location.file.name == str(path)

SYSTEM_DIRS: list[Path] = []

STRUCTISH = (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE, K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION, K.UNION_DECL,
             K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)
_TU_INDEX: list = []

def tu_index(tu) -> dict:
    """V47 (TRUSTED): one preorder walk of the translation unit, shared by the passes that
    each used to walk all of it (most of it the compiler's own headers):
    `own`, every node with a file outside the system headers, as (node, file name);
    `fns`, every function or function template declaration in any file;
    `typedefs`, every declaration in any file named like a standard integer type;
    `structs`, every struct, class, union, template or member declaration in any file.
    Each list keeps preorder, so a pass filtering one of them sees exactly the nodes, in the
    order, that its own full walk with the same filter saw. Built after SYSTEM_DIRS is set
    (certify parses after setting it), and kept only for the last translation unit."""
    if _TU_INDEX and _TU_INDEX[0] is tu:
        return _TU_INDEX[1]
    own, fns, typedefs, structs = [], [], [], []
    sys_of: dict = {}
    main = Path(tu.spelling).resolve()
    # the node's file, as `c.location.file.name` gives it (the same libclang call), named
    # once per file rather than once per node
    lib = cl.conf.lib
    fptr, names = cl.c_object_p(), {}
    what: dict = {}            # what a kind is, asked once per kind rather than once per node
    for c in tu.cursor.walk_preorder():
        w = what.get(c._kind_id)
        if w is None:
            k = c.kind; w = what[c._kind_id] = (k in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE), k in STRUCTISH, k.is_declaration())
        if w[0]: fns.append(c)
        if w[1]: structs.append(c)
        if w[2] and c.spelling in astcmp.STD_TYPEDEFS: typedefs.append(c)
        lib.clang_getInstantiationLocation(lib.clang_getCursorLocation(c), ctypes.byref(fptr), None, None, None)
        key = ctypes.cast(fptr, ctypes.c_void_p).value
        if key is None: continue
        name = names.get(key)
        if name is None:
            name = names[key] = cl.File(cl.c_object_p.from_buffer_copy(fptr)).name
        if name not in sys_of:     # the file being certified is never left out, wherever it is
            sys_of[name] = system_header(name) and Path(name).resolve() != main
        if not sys_of[name]: own.append((c, name))
    idx = {"own": own, "fns": fns, "typedefs": typedefs, "structs": structs}
    _TU_INDEX[:] = [tu, idx]
    return idx

def directive(line):
    m = re.match(r"\s*#\s*(\w+)", line)
    return m[1] if m else None

def system_header(path):
    # A compiler-owned search directory may contain distribution-managed symlinks.
    # User-supplied -isystem paths are deliberately excluded from SYSTEM_DIRS.
    absolute = Path(os.path.abspath(path))
    resolved = absolute.resolve()
    return any(absolute.is_relative_to(d) or resolved.is_relative_to(d) for d in SYSTEM_DIRS)


TOPSTACK_HEADER = re.compile(r"(?:^|/)(topstack/[\w.]+\.hpp)$")
LITERAL_INCLUDE = re.compile(r'\s*#\s*include\s*(?:"[^"\n]+"|<[^>\n]+>)\s*(?://.*|/\*.*\*/\s*)?')
GUARD_OPEN = re.compile(r"\s*#\s*ifndef\s+([A-Za-z_]\w*)\s*")
GUARD_DEFINE = re.compile(r"\s*#\s*define\s+([A-Za-z_]\w*)\s*")
GUARD_CLOSE = re.compile(r"\s*#\s*endif\s*(?://.*|/\*.*\*/\s*)?")
PRAGMA_ONCE = re.compile(r"\s*#\s*pragma\s+once\s*")


def header_kind(path):
    resolved = Path(path).resolve()
    for name in (str(path), str(resolved)):
        m = TOPSTACK_HEADER.search(name)
        if m:
            return resolved, m[1]
    return resolved, "system" if system_header(path) else "project"


def check_headers(tu, include, compare=None):
    """Check the complete set of compiler-discovered includes, independently of ORDINARY."""
    headers = dict(header_kind(inc.include.name) for inc in tu.get_includes())
    project = {path for path, kind in headers.items() if kind == "project"}
    problems = []
    for path, kind in headers.items():
        if kind not in ("project", "system") and hashlib.sha256(path.read_bytes()).hexdigest() != PINS.get(kind):
            problems.append(f"{path} is not the pinned TopStack header {kind}")
    nodes = {path: [] for path in project}
    if project:
        locations = {}
        for node, name in tu_index(tu)["own"]:      # V47: a project header is not a system header
            if name not in locations:
                locations[name] = Path(name).resolve()
            path = locations[name]
            if path in project:
                nodes[path].append(node)
    compared = False                                 # V106: only asked when a header has more than its guard
    if compare is not None and any(directive_rules(path, header=True) for path in project):
        issue = compare(); compared = issue is None
        if issue: problems.append(issue)
    for path in sorted(project):
        problems.extend(header_rules(path, nodes[path], include, compared))
    return headers, problems


def directive_rules(path, *, header, compared=False):
    raw = path.read_text(errors="replace")
    problems = []
    if header and compared: raw = re.sub(r"\\[ \t]*\n", "", raw)                       # V106: a macro over several lines is one line to every compiler
    if ("\\\n" in raw or re.search(r"\\[ \t]+\n|\*/[^\S\n]*#|%:|<%|%>|<:|:>", raw)
            or "??" in raw or raw.startswith("\ufeff")):
        problems.append(f"{path.name}: line splices, trigraphs, digraphs or noncanonical directives")
    lines = [(i, line, directive(line)) for i, line in enumerate(raw.splitlines(), 1) if directive(line)]
    if header and len(lines) >= 3:
        opened = GUARD_OPEN.fullmatch(lines[0][1])
        defined = GUARD_DEFINE.fullmatch(lines[1][1])
        if opened and defined and opened[1] == defined[1] and not reserved(opened[1]) \
                and GUARD_CLOSE.fullmatch(lines[-1][1]):
            lines = lines[2:-1]
    seen_define = False
    for i, line, d in lines:
        if d == "include" and LITERAL_INCLUDE.fullmatch(line):
            if seen_define:
                problems.append(f"{path.name} line {i}: every #include comes before the first #define")
        elif d in ("define", "undef") and not header:
            seen_define = True
        elif PRAGMA_ONCE.fullmatch(line):
            continue
        elif header and compared and QUIET_PRAGMA.fullmatch(line): continue
        elif header and compared and d in HEADER_DIRECTIVES and "%:" not in line:
            continue
        else:
            where = " in a project header of a certified file" if header else " (conditional compilation could differ between compilers)"
            problems.append(f"{path.name} line {i}: #{d} is not allowed{where}")
    return problems


# V106: `-DAPP_EXPORTS`, `-DLEVEL=2`, `-DNAME="text"`: a macro of the project given on the command line
PROJECT_MACRO = re.compile(r"""-[DU](?P<name>[A-Za-z_]\w*)(?:=(?:[\w.+-]*|"[^"\\\n]*"))?""")


def project_macro(f, path):
    """Is f a -D or -U that can only matter in the project's headers? Its name is not reserved, not TopStack's, and the certified file doesn't write it."""
    m = PROJECT_MACRO.fullmatch(f)
    return m is not None and not reserved(m["name"]) and not m["name"].lower().startswith("topstack") and m["name"] != "NDEBUG" \
        and not re.search(rf"\b{m['name']}\b", path.read_text(errors="replace"))


def file_level_ok(path: Path, tu, flags, compare=None) -> list[str]:
    """compare: what same_everywhere says of this file; asked when the command line defines macros of the project."""
    problems = directive_rules(path, header=False); macros = []
    for f in flags:
        if ALLOWED_FLAGS.fullmatch(f): continue
        if compare is not None and project_macro(f, path): macros.append(f); continue
        problems.append(f"compile flag {f!r} is not allowed on the certified path")
    if macros and (e := compare()): problems.append(f"compile flag {macros[0]!r}: {e}")
    for t in tu.get_tokens(extent=tu.cursor.extent):
        if t.location.file and t.location.file.name == str(path) and t.kind == cl.TokenKind.IDENTIFIER and reserved(t.spelling):
            problems.append(f"line {t.location.line}: {t.spelling!r} is a reserved name"); break
    for c, name in tu_index(tu)["own"]:              # V47: the file itself is not a system header
        if name != str(path): continue
        if c.kind == K.NAMESPACE and c.spelling == "topstack":
            problems.append(f"line {c.location.line}: declarations in namespace topstack")
        if c.kind in (K.USING_DIRECTIVE, K.USING_DECLARATION) and c.semantic_parent is not None \
                and c.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE):
            problems.append(f"line {c.location.line}: using-directives and using-declarations at namespace scope could change which function a call means")
    return problems


def header_rules(path, nodes, include, compared=False):
    """Check ordinary header code and decline TopStack bodies outside the certified source."""
    problems = directive_rules(path, header=True, compared=compared); written = Path(path).read_text(errors="replace") + (" " + _SEEN[Path(path).resolve()] if compared else "")
    # V46: a plain function declaration (no body, no default arguments) may name TopStack
    # types: it is code nowhere, and a call of it is certified only against the summary of the
    # file that certifies its definition (certify's --summaries)
    decl_spans = [(n.extent.start.offset, n.extent.end.offset) for n in nodes
                  if n.kind == K.FUNCTION_DECL and not n.is_definition()
                  and n.semantic_parent is not None and n.semantic_parent.kind == K.TRANSLATION_UNIT
                  and not any(k.kind == K.PARM_DECL and any(x.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF)
                                                             for x in k.get_children()) for k in n.get_children())]
    for node in nodes:
        line = node.location.line
        if any(a <= node.extent.start.offset and node.extent.end.offset <= b for a, b in decl_spans):
            pass
        elif topstack_node(node, include):
            problems.append(f"{path}:{line}: TopStack use in a project header is not certified")
            break
        if node.kind == K.NAMESPACE and node.spelling in ("topstack", "std"):
            problems.append(f"{path}:{line}: declarations in namespace {node.spelling}")
        # V105: a name the compiler made up (a range for's `__begin1`, a comparison's `__unspec`) isn't written in the header, nor put together by a macro: `written` has the header after preprocessing too
        # V106: macros (an include guard `_JSON_H_`, a question for `__GNUC__`) were followed by same_everywhere; the names left here are those of the code
        if compared and node.kind in (K.MACRO_DEFINITION, K.MACRO_INSTANTIATION) and node.spelling != "_Pragma": continue
        if reserved(node.spelling) and node.spelling in written or node.spelling == "_Pragma":
            problems.append(f"{path}:{line}: reserved name {node.spelling!r}")
        if node.kind in (K.USING_DIRECTIVE, K.USING_DECLARATION) and node.semantic_parent is not None \
                and node.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE):
            problems.append(f"{path}:{line}: namespace-scope using")
    return problems


# V106 (TRUSTED): project headers with macros and conditional code. What such a header says depends on the compiler and on the macros around it, so its text is taken after
# preprocessing, from the compiler that builds the program and from clang, which reads it for the proof: both have to see the same. And its macros may not reach into a header of
# the system or of TopStack: those have to read as they do without the project.
HEADER_DIRECTIVES = {"if", "ifdef", "ifndef", "elif", "else", "endif", "define", "undef", "error", "warning"}
PP_TOKEN = re.compile(rb'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_0-9.]+|[^\sA-Za-z_0-9]')
ENTER = re.compile(rb'^# [0-9]+ "((?:[^"\\]|\\.)*)"((?: [1-4])*)$')
QUIET_PRAGMA = re.compile(r"\s*#\s*pragma\s+(?:(?:GCC|clang)\s+diagnostic\b.*|warning\b.*|region\b.*|endregion\b.*)")      # only about messages
_EXPANDED: dict = {}
_SEEN: dict = {}                      # project header -> what is left of it after preprocessing, for the file looked at last
# the reserved names that <cassert>, <cstddef>, <cerrno> and <cstdarg> put into a file that uses their macros
STANDARD_NAMES = {b"__null", b"__assert_fail", b"__extension__", b"__PRETTY_FUNCTION__", b"__func__", b"__errno_location"}


def same_number(t):
    """0x7fffffff (g++'s INT_MAX) and 2147483647 (clang's) are one number of one type; where the two spellings would have different types, nothing is done."""
    m = re.fullmatch(rb"(0[xX][0-9a-fA-F]+|[1-9][0-9]*)([lL]{0,2})", t)
    if not m or int(m[1], 0) > (2 ** 63 - 1 if m[2] else 2 ** 31 - 1): return t
    return b"%d" % int(m[1], 0) + m[2].upper()


def expanded(compiler, path, args):
    """(tokens of each project file and of the file itself, text of all others in order, their includes) after preprocessing; or an error."""
    run = subprocess.run([*compiler, *args, "-E", "-dI", str(path)], capture_output=True, timeout=60)
    if run.returncode: return None, None, None, f"{compiler[0]} can't preprocess it: " + run.stderr.decode(errors="replace")[:300]
    own, other, asked, name, last = {}, [], [], None, None
    for line in run.stdout.splitlines():
        m = ENTER.fullmatch(line)
        if m:
            f = os.fsdecode(re.sub(rb'\\(["\\])', rb'\1', m[1]))
            if f.startswith("<") or f.endswith("//"): name = None; continue
            resolved, kind = (Path(path).resolve(), "main") if Path(f).resolve() == Path(path).resolve() else header_kind(f)
            name = resolved if kind in ("main", "project") else None
            if name is not None: own.setdefault(name, [])                                   # also a header that is only macros
            if last is not None and b"1" in m[2].split():
                if name is None: asked.append(last)
                last = None
        elif name is not None and re.match(rb"\s*#\s*(?:include|import|include_next)\b", line): last = line
        elif name is not None and QUIET_PRAGMA.fullmatch(line.decode(errors="replace")): continue      # `#pragma clang diagnostic` inside `#ifdef __clang__`
        elif name is not None: own.setdefault(name, []).extend(PP_TOKEN.findall(line))
        elif not re.match(rb"\s*#\s*include", line): other.extend(PP_TOKEN.findall(line))
    return own, other, asked, None


def same_everywhere(path, cxx, flags, include, sysinc):
    """What is wrong with the project's macros and conditional code, or None."""
    key = (str(path), path.read_bytes(), cxx, tuple(flags))
    _SEEN.clear()
    if key in _EXPANDED: _SEEN.update(_EXPANDED[key][1]); return _EXPANDED[key][0]
    def found():
        clang = shutil.which("clang++-18") or shutil.which("clang++")
        if clang is None: return "a project header with macros or conditional code is compared with what clang++ sees, and clang++ isn't here"
        user = [f for f in flags if f.startswith(("-D", "-U", "-I", "-iquote", "-isystem", "-std="))]; here = ["-std=c++20", *user, "-I" + str(include), "-iquote", str(path.parent)]
        native, rest, asked, e = expanded([cxx], path, here)
        if e: return e
        _SEEN.update({f: b" ".join(t).decode(errors="replace") for f, t in native.items()})
        # `#define STOP __builtin_trap` in a header, and STOP() in the file: where the file writes a name that a project header defines, no reserved name may come out
        words = set(re.findall(r"\w+", path.read_text(errors="replace")))
        macros = {w for f in native if f != path.resolve() for w in re.findall(r"define\W+(\w+)", re.sub(r"/\*.*?\*/|\\[ \t]*\n", " ", f.read_text(errors="replace"), flags=re.S))}
        hidden = next((t for t in native.get(path.resolve(), ()) if reserved(t.decode(errors="replace")) and t not in STANDARD_NAMES), None) if words & macros else None
        if hidden is not None: return f"the reserved name {hidden.decode(errors='replace')!r} is in the file after preprocessing"
        other, _, _, e = expanded([clang, "-nostdinc++", *sysinc], path, here)
        if e: return e
        for f in sorted(set(native) | set(other)):
            if [*map(same_number, native.get(f) or [])] != [*map(same_number, other.get(f) or [])]: return f"{f.name}: {Path(cxx).name} and clang++ see different code here after preprocessing"
        with tempfile.TemporaryDirectory() as d:
            alone = Path(d) / "alone.cpp"; alone.write_bytes(b"\n".join(asked) + b"\n")
            _, without, _, e = expanded([cxx], alone, [f for f in here if not re.match(r"-[DU]", f) or ALLOWED_FLAGS.fullmatch(f)])
        if e: return e
        return None if rest == without else "a macro of the project changes what a system or TopStack header says"
    issue = found(); _EXPANDED[key] = issue, dict(_SEEN); return issue


LINE_MARKER = re.compile(rb'^# [0-9]+ "((?:[^"\\]|\\.)*)"(?: [1-4])*$')


def native_headers(path, cxx, flags, include, *, main_output=None):
    """Read the native driver's active includes before allowing the real compile."""
    args = [f for f in flags if f not in ("-c", "-MD", "-MMD")
            and not f.startswith(("-o", "-MF", "-MT"))]
    command = [cxx, "-std=c++20", *args, "-I" + str(include), "-E", str(path)]
    run = subprocess.run(command, capture_output=True, timeout=60)
    if run.returncode:
        return None, "native preprocessing failed: " + run.stderr.decode(errors="replace")[:500]
    headers = {}
    main = False
    for line in run.stdout.splitlines():
        match = LINE_MARKER.fullmatch(line)
        if match:
            name = os.fsdecode(re.sub(rb'\\(["\\])', rb'\1', match[1]))
            main = name == str(path)
            # GCC -g can emit a working-directory marker ending in //.
            if not name.startswith("<") and not name.endswith("//"):
                name_path, kind = header_kind(name)
                if name_path != path and kind != "system":
                    headers[name_path] = kind
        elif main and main_output is not None and not line.lstrip().startswith(b"#"):
            main_output.append(line)
    return headers, None


def anonymous_member(node):
    parent = node.semantic_parent
    return (parent is not None and parent.kind == K.NAMESPACE and parent.is_anonymous()
            and parent.semantic_parent.kind == K.TRANSLATION_UNIT)


def source_declarations(path, tu):
    for node in kids(tu.cursor):
        if not in_file(node, path):
            continue
        if node.kind == K.NAMESPACE and node.is_anonymous():
            yield from (d for d in kids(node) if in_file(d, path))
        else:
            yield node


FN_NAMES: dict = {}        # V35: USR of an overloaded certified free function -> its IR name f@k
TOVL: dict = {}            # V48: name of an overloaded function template -> {parameter count: its IR name g@k}


def tres(g, nargs):
    """V48: the IR name of the function template a call `g(...)` with [nargs] arguments
    names: g itself, or the overload g@k of g that takes [nargs] parameters (the overloads
    of a template each take a different number of parameters and none has a default or a
    pack, so C++ can only pick that one; astcmp E14/E23 check it, TRUSTED)."""
    if g not in TOVL: return g
    k = TOVL[g].get(nargs)
    if k is None: raise NotCertifiable(f"no overload of the template {g} takes {nargs} arguments")
    return k


def irname(c):
    """V35: a free function's IR name: its spelling, or f@k for the k-th overload of f."""
    if c is None: return None
    try: u = c.get_usr()
    except Exception: u = None
    return FN_NAMES.get(u, c.spelling) if u else c.spelling


def unmangle(s):
    """V35: f@k reads as f in a message (its line tells the overloads apart)."""
    if isinstance(s, str): s = re.sub(r"\$s[vmc]\b|\$rg\w+", "", s)            # V68: a SlotArray's parts, named as the SlotArray
    return re.sub(r"/\*@\d+\*/", "", re.sub(r"(\w)@\d+\b", r"\1", s)) if isinstance(s, str) else s


def record_name(node):
    ref = node.referenced
    return ref.spelling if ref is not None else node.spelling


def no_lines(e: str | None) -> str | None:
    """V46: an item without its line numbers. tscert's reader drops `(@ line item)` to
    `item` and keeps the line only for its (untrusted) explanations, so this is the same
    item to the checker; a summary keeps no lines, so a comment in the defining file does
    not change what its callers depend on."""
    return e if e is None else re.sub(r"\(@ \d+ ", "(@ 0 ", e)

def summary_digest(program, exports) -> str:
    """V46: what a summary promises, as one digest: the checked program and its exports."""
    return hashlib.sha256(json.dumps({"program": program, "exports": exports}, sort_keys=True).encode()).hexdigest()

def load_summaries(folder: Path) -> dict:
    """V46: mangled name -> summary, for every function a summary in the folder exports
    (the mangled name, not the USR: `__restrict` on a parameter changes the USR, not the
    function). A summary
    whose digest does not match its contents, and a root two summaries export, are left
    out (so a call of it stays unsupported)."""
    out, seen = {}, {}
    for f in sorted(Path(folder).glob("*.summary.json")):
        try:
            d = json.loads(f.read_text())
            if d.get("version") != 1 or summary_digest(d["program"], d["exports"]) != d["digest"]:
                continue
        except (OSError, ValueError, KeyError, TypeError):
            continue
        d["file"] = str(f)
        for e in d["exports"]:
            seen.setdefault(e["mangled"], set()).add(d["source"])
            out[e["mangled"]] = d
    return {u: d for u, d in out.items() if len(seen[u]) == 1}

def write_if_changed(f: Path, text: str) -> None:
    """Write atomically, and not at all when the file already holds this text (its time
    stamp is what rebuilds the files that import from it)."""
    try:
        if f.read_text() == text: return
    except OSError: pass
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp%d" % os.getpid())
    tmp.write_text(text); os.replace(tmp, f)

def summary_name(source: Path) -> str:
    return f"{source.name}.{hashlib.sha256(str(source).encode()).hexdigest()[:12]}.summary.json"

def name_rules(path: Path, tu, certified_names: set[str], own_usrs: frozenset = frozenset()) -> list[str]:
    """A call `f(...)` in a certified function means the file's own `f`: no overloads, no
    default arguments on certified functions, and no function of the same name in the
    global namespace or namespace topstack (argument-dependent lookup)."""
    problems = []
    seen: dict[str, str] = {}
    first: dict[str, str] = {}
    for c in source_declarations(path, tu):
        if c.kind != K.FUNCTION_DECL:
            continue
        ty = c.type.get_canonical().spelling
        first.setdefault(c.spelling, c.get_usr())
        if seen.setdefault(c.spelling, ty) != ty and c.spelling in certified_names \
                and not (c.get_usr() in FN_NAMES and first[c.spelling] in FN_NAMES):      # V35
            problems.append(f"line {c.location.line}: {c.spelling}() is overloaded")
        if c.spelling in certified_names and not c.is_definition() and "=" in [t.spelling for t in c.get_tokens()]:
            problems.append(f"line {c.location.line}: default arguments are not allowed")
    def reachable(c):
        p = c.semantic_parent
        while p is not None and p.kind == K.NAMESPACE and p.spelling != "topstack":
            if p.semantic_parent is None or p.semantic_parent.kind == K.TRANSLATION_UNIT:
                return False
            p = p.semantic_parent
        return p is not None and (p.kind == K.TRANSLATION_UNIT or (p.kind == K.NAMESPACE and p.spelling == "topstack"))
    others = {c.spelling for c in tu_index(tu)["fns"]           # V47
              if not in_file(c, path) and reachable(c)
              and c.mangled_name not in own_usrs}        # V46: a header's declaration of the file's own function
    for n in sorted(certified_names & others):
        problems.append(f"{n}() has the name of a global or topstack library function; rename it")
    return problems

def typedef_rules(tu) -> list[str]:
    """E11 in astcmp: the comparison reads `std::uint64_t`, `uint64_t`, `int64_t`,
    `uint32_t`, `int32_t`, `uint16_t`, `int16_t`, `uint8_t`, `int8_t` (V15) and `size_t`
    (with or without `std::`) as builtin types. That is
    right when every declaration of these names in the global namespace or in std is a
    system header's typedef of that type, and nothing else in the translation unit outside
    the system headers has these names."""
    problems = []
    def in_system(c):
        return c.location.file is not None and system_header(c.location.file.name)
    def scope_ok(c):
        p = c.semantic_parent
        while p is not None and p.kind == K.NAMESPACE and p.spelling == "std": p = p.semantic_parent
        if p is not None and p.kind == K.NAMESPACE and (p.spelling.startswith("__") or p.spelling == ""):
            q = p.semantic_parent                      # std's inline versioning namespace
            if q is not None and q.kind == K.NAMESPACE and q.spelling == "std": return True
        return p is not None and p.kind == K.TRANSLATION_UNIT
    for c in tu_index(tu)["typedefs"]:              # V47: declarations named like the standard types
        if (c.location.file is not None and header_kind(c.location.file.name)[1] in PINS and not scope_ok(c)
                and c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL, K.USING_DECLARATION)
                and (c.kind == K.USING_DECLARATION or c.underlying_typedef_type.get_canonical().spelling == astcmp.STD_TYPEDEFS[c.spelling])):
            continue        # V69: a pinned TopStack header's own name for the same type, inside its namespace
        if not in_system(c):
            problems.append(f"line {c.location.line}: {c.spelling} is a standard integer type name; declare nothing with it")
        elif c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) and scope_ok(c):
            got = c.underlying_typedef_type.get_canonical().spelling
            if got != astcmp.STD_TYPEDEFS[c.spelling]:
                problems.append(f"{c.spelling} is {got} here, not {astcmp.STD_TYPEDEFS[c.spelling]} (not an LP64 target?)")
    return problems

def str_node(c) -> bool:
    """V69 (TRUSTED): a use of TopStack that is only about topstack::Str (and names nothing else of it)."""
    names = set(re.findall(r"topstack::(\w+)", c.type.get_canonical().spelling))
    r = c.referenced
    return names <= {"Str"} and (r is None or r.kind == K.NAMESPACE or r.location.file is None
                                 or header_kind(r.location.file.name)[1] in ("topstack/str.hpp", "project", "system"))

def string_main(f, include) -> bool:
    """V69 (TRUSTED): `main` when all it uses of TopStack is Str: then it is ordinary code, which makes
    strings, gives them to roots and reads them. A string is checked at each use, and certified code
    takes any length and contents a string of the caller may have (st_file in Surface.v), also after
    an island. Any other function that uses TopStack is certified code."""
    return f.kind == K.FUNCTION_DECL and f.spelling == "main" \
        and all(str_node(x) or not topstack_node(x, include) for x in f.walk_preorder())

def glue_rules(path: Path, tu, include, cert_extents, helpers, objects, project_headers) -> list[str]:
    """Ordinary code in the file (everything outside the certified declarations) stays
    out of the certified code's way: it does not use TopStack, does not call a certified
    helper or method, and does not use a struct with a constructor, destructor or methods.
    It may call roots, which are checked for every argument value."""
    def inside(c):
        o = c.extent.start.offset
        return any(a <= o < b for a, b in cert_extents)
    if not project_headers:
        ordinary_files = {str(path)}
    else:
        ordinary_files = {str(path), *map(str, project_headers)}
    location_paths = {}
    problems = []
    mains = [(f.extent.start.offset, f.extent.end.offset) for f in tu_index(tu)["fns"]
             if in_file(f, path) and f.is_definition() and string_main(f, include)]
    # V46 (TRUSTED): in a project header, a function declaration without a body or default
    # arguments may name TopStack types. It has no code; ordinary code cannot call it
    # (calling it takes a TopStack value, and ordinary code has none); certified code can
    # call it only as an import, and the link check makes sure that the definition linked is
    # the certified one and that nothing else refers to it.
    header_decls = {}
    def scan(c):
        for d in c.get_children():
            if d.kind == K.NAMESPACE: scan(d)
            elif d.kind == K.FUNCTION_DECL and not d.is_definition() and d.location.file is not None \
                    and not any(k.kind == K.PARM_DECL and any(x.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF)
                                                             for x in k.get_children()) for k in d.get_children()):
                header_decls.setdefault(str(Path(d.location.file.name).resolve()), []).append(
                    (d.extent.start.offset, d.extent.end.offset))
    if project_headers: scan(tu.cursor)
    # V70 (TRUSTED): ordinary functions of the file that certified code reaches (from an island) do not
    # reach certified code again: a root running inside a root could change what the outer one knows
    defs, reach, todo = {}, set(), []
    for f in tu_index(tu)["fns"]:
        if in_file(f, path) and f.is_definition(): defs[f.get_usr()] = f
    for u, f in defs.items():
        if inside(f): todo.append(f)
    while todo:
        f = todo.pop()
        for x in f.walk_preorder():
            r = x.referenced if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) else None
            if r is None or r.get_usr() not in defs: continue
            g = defs[r.get_usr()]
            if inside(g):
                if not inside(f): problems.append(f"{path} line {x.location.line}: ordinary code that certified code calls ({f.spelling}) reaches certified code again ({g.spelling})")
            elif r.get_usr() not in reach: reach.add(r.get_usr()); todo.append(g)
    for c, name in tu_index(tu)["own"]:             # V47: ordinary files are not system headers
        if name not in location_paths:
            location_paths[name] = str(Path(name).resolve())
        file = location_paths[name]
        if file not in ordinary_files or (file == str(path) and inside(c)):
            continue
        if file != str(path) and any(a <= c.extent.start.offset and c.extent.end.offset <= b
                                     for a, b in header_decls.get(file, ())):
            continue
        if topstack_node(c, include):
            if file == str(path) and str_node(c) and any(a <= c.extent.start.offset < b for a, b in mains): continue      # V69
            problems.append(f"{file} line {c.location.line}: TopStack is used outside the certified code")
            break
        if c.kind in (K.CALL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and c.referenced is not None \
                and c.referenced.spelling in helpers and c.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR,
                                                                              K.VAR_DECL, K.FUNCTION_TEMPLATE):
            problems.append(f"{file} line {c.location.line}: ordinary code calls or references the certified helper {c.referenced.spelling}() (only roots may be called)")
        if c.kind == K.TYPE_REF and record_name(c) in objects:
            problems.append(f"{file} line {c.location.line}: ordinary code uses {c.spelling}, which has a constructor, destructor or methods")
    return list(dict.fromkeys(problems))

def stack_clash_effective(flags) -> bool:
    """-fstack-clash-protection is on when the last of it and its -fno- form is the positive one."""
    on = False
    for f in flags:
        if f == "-fstack-clash-protection": on = True
        elif f == "-fno-stack-clash-protection": on = False
    return on

def fp_contract_off(flags) -> bool:
    """The last -ffp-contract= is off (GCC's default in GNU modes is fast: a*b+c may become one
    fused multiply-add, which is no composition of the two operations)."""
    v = None
    for f in flags:
        if f.startswith("-ffp-contract="): v = f.split("=", 1)[1]
    return v == "off"

def rounding_math_effective(flags) -> bool:
    """-frounding-math is on when the last of -frounding-math / -fno-rounding-math is the positive
    one. Without it GCC (seen with GCC 13) folds 0.0 - (double)i into -(double)i, which is -0.0
    for i == 0 where IEEE subtraction gives +0.0 (found by the V24 differential test)."""
    on = False
    for f in flags:
        if f == "-frounding-math": on = True
        elif f == "-fno-rounding-math": on = False
    return on

def wrapv_effective(flags) -> bool:
    """-fwrapv is on when the last of -fwrapv / -fno-wrapv is -fwrapv."""
    on = False
    for f in flags:
        if f == "-fwrapv": on = True
        elif f == "-fno-wrapv": on = False
    return on

# ---------------------------------------------------------------- UNTRUSTED parser
def ts(c): return [t.spelling for t in c.get_tokens()]

def strip(c):
    while True:
        while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(c)) == 1:
            c = kids(c)[0]
        e = esc_obj(c)
        if e is None: return c
        c = e

def is_esc_ty(t) -> bool:
    """V49: a topstack::Escape<T> (the class itself, not a pointer or reference to one)."""
    return ESC.fullmatch(t.get_canonical().spelling.replace(" ", "")) is not None

def esc_obj(c, star=False):
    """V49: the Escape variable e behind e->f, e.get() or e's conversion to T* (with star,
    behind *e instead): it stands for the T* it holds. None for anything else."""
    if c.kind != K.CALL_EXPR: return None
    sp = c.spelling
    if star: ok = sp == "operator*"
    else: ok = sp in ("operator->", "get") or (sp.startswith("operator ") and sp.endswith("*"))
    if not ok or not kids(c): return None
    o = kids(c)[0]
    if o.kind == K.MEMBER_REF_EXPR and kids(o) and o.spelling == sp: o = kids(o)[0]
    while o.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(o)) == 1: o = kids(o)[0]
    if o.kind != K.DECL_REF_EXPR or not is_esc_ty(o.type): return None
    if sp == "get" and list(c.get_arguments()): return None
    return o

def deep(c):
    """Strip implicit wrappers, including the ones around a temporary."""
    c = strip(c)
    while c.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR) and len(kids(c)) == 1 and c.spelling in ("", c.type.spelling):
        c = strip(kids(c)[0])
    return c

def sdeep(c):
    """V69: strip() through the copies and conversions that make a Str of a Str."""
    c = strip(c)
    while c.kind == K.CALL_EXPR and c.spelling == "Str" and len(list(c.get_arguments())) == 1:
        c = strip(list(c.get_arguments())[0])
    return c

def index_parts(call):
    """(object cursor, index cursor) of an `o[i]` operator call."""
    ks = kids(call)
    start = call.extent.start.offset
    obj = [x for x in ks if x.extent.start.offset == start and x.spelling != "operator[]"][0]
    return obj, ks[-1]

def member_op(c):
    """'->' or '.' for a member expression."""
    base = kids(c)[0]; end = base.extent.end.offset
    if base.kind == K.CALL_EXPR and base.spelling == "operator->" and esc_obj(base) is not None: return "->"   # V49: e->f
    for t in c.get_tokens():
        if t.extent.start.offset >= end and t.spelling in ("->", "."):
            return t.spelling
    raise NotCertifiable("member access")

TPARAMS: dict = {}     # V21: inside a template, "type-parameter-0-i" -> the parameter's name
DEP_ARGS: dict = {}    # V23: inside a template, a type parameter -> the structs it is instantiated with
LAM_AT: dict = {}      # V24: a lambda's type -> (the free function it is in, its variable)
STMPLS: dict = {}      # V24: certified struct templates, by name -> their parameter kinds ("type"/scalar atom)
SINSTS: dict = {}      # V24: struct template name -> {instantiation key tuple: instance name}
LAM_SINSTS: set = set()    # V41: instances of struct templates for a lambda, `Op<run$f>`
STRUCT_CURSORS: dict = {}   # V23: the certified structs, by name

RESTRICT_BUF = re.compile(r"(topstack::(?:GrowBuf|SlotPool)<[^()]*?>&)__restrict")   # V31

ESC = re.compile(r"topstack::Escape<(.+)>")

ESC_ANY = re.compile(r"(?:const)?topstack::Escape<.+>[&*]*(?:const)?&*")

def is_esc_any(t) -> bool:
    """V49: a type that names an Escape at all: the class, const, a reference or a pointer."""
    return ESC_ANY.fullmatch(t.get_canonical().spelling.replace(" ", "")) is not None

ESC_PLACE = ("topstack::Escape<T> is allowed only as a local variable, declared as "
             "`topstack::Escape<T> e(args);` under two topstack::Scopes: not as a parameter, "
             "a result, a field, a global, a template argument or a lambda capture, and not copied into another "
             "Escape. Pass or copy the T* it holds instead (`T* q = e;`)")

def ctype(t, esc=False) -> str:
    if is_scope(t) and not t.get_canonical().is_const_qualified(): return "topstack::Scope"       # V102
    s = re.sub(r"\bstruct ", "", t.get_canonical().spelling).replace("(anonymous namespace)::", "").replace(" ", "")
    if (m := ESC.fullmatch(s)) is not None: s = m[1] + "*"     # V49: an Escape<T> holds a T*
    s = RESTRICT_BUF.sub(r"\1", s)     # V31: astcmp E20 decides where `__restrict` is allowed
    for k, v in TPARAMS.items():
        s = s.replace(k, v)
    if TPARAMS:                            # a dependent TopStack type is spelled without its namespace
        s = re.sub(r"(?<![\w:])(GrowBuf|SlotPool|SlotArray|RecordBuf)<", r"topstack::\1<", s)
    if STMPLS:                             # V24: an instance of a struct template, as Coq names it
        while True:                        # V40: innermost first, so `Box<Box<Pt>>` names Box<Pt> first
            t2 = re.sub(r"(?<![\w:])(\w+)<([^<>]*)>", lambda m: sinst_norm(m).replace("<", "\x01").replace(">", "\x02"), s)
            if t2 == s: break
            s = t2
        s = s.replace("\x01", "<").replace("\x02", ">")
    return s

def sinst_norm(m) -> str:
    """V24: `S<a,b>` for a struct template S: its arguments spelled as Coq prints them
    (spaces as ~), and the instantiation recorded."""
    base, args = m[1], [a.replace("\x01", "<").replace("\x02", ">") for a in m[2].split(",")]
    if base not in STMPLS: return m[0]
    kinds = STMPLS[base]
    if len(args) != len(kinds): return m[0]
    out, key = [], []
    for k, a in zip(kinds, args):
        if k == "type" and a in SCAL:
            out.append(CTY[SCAL[a]].replace(" ", "~")); key.append(f"(type {SCAL[a]})")
        elif k == "type" and a in STRUCT_CURSORS and re.fullmatch(r"[A-Za-z_]\w*", a):   # V39: a struct argument
            out.append(a); key.append(f"(type {a})")
        elif k == "type" and any(a in d.values() for d in SINSTS.values()):           # V40: an instance of a struct template
            out.append(a); key.append(f"(type {a})")
        elif k == "type" and a.startswith("(lambdaat"):                                   # V41: a lambda variable's type
            at = [v for kk, v in LAM_AT.items()                                           # spelled as ctype spells it
                  if re.sub(r"\bstruct ", "", kk).replace("(anonymous namespace)::", "").replace(" ", "") == a]
            if len(at) != 1 or len(at[0]) != 1: return m[0]
            h = f"{at[0][0][0]}${at[0][0][1]}"
            out.append(h); key.append(f"(lam {h})")
            LAM_SINSTS.add(f"{base}<{h}>")
        elif k != "type" and re.fullmatch(r"-?\d+[uUlL]*", a):
            v = lit_value(a.lstrip("-")) * (-1 if a.startswith("-") else 1)
            out.append(str(v)); key.append(f"(val {v})")
        else:
            return m[0]
    name = f"{base}<{','.join(out)}>"
    SINSTS.setdefault(base, {})[tuple(key)] = name
    return name

def own_method(c) -> bool:
    """V67: a call of a method the program defines itself, such as its own class's push() or size():
    the names below mean TopStack's only when TopStack declares them."""
    r = c.referenced
    return (r is not None and r.kind == K.CXX_METHOD and r.location.file is not None
            and header_kind(r.location.file.name)[1] == "project")        # not TopStack's, not std::string_view's

def is_sname(t: str) -> bool:
    """A struct's name: an identifier, or (V24) an instance of a struct template."""
    return bool(re.fullmatch(r"[A-Za-z_]\w*", t)) or (bool(re.fullmatch(r"(\w+)<[^<>]*>", t)) and t.split("<")[0] in STMPLS) \
        or any(t in d.values() for d in SINSTS.values())          # V40: a nested instance, Box<Box<Pt>>

def struct_of(c) -> str:
    """V24: the struct a method belongs to: its name, or its instance's name."""
    if c.kind == K.CLASS_TEMPLATE: return c.spelling
    n = ctype(c.type)
    return n if "<" in n else c.spelling

# V21: the C++ spelling of a scalar atom, as Coq's cty prints it (template instance names)
CTY = {"int": "int", "char": "char", "u32": "unsigned", "i64": "long long", "u64": "unsigned long long",
       "bool": "bool", "f32": "float", "f64": "double", "i8": "signed char", "u8": "unsigned char",
       "i16": "short", "u16": "unsigned short", "str": "topstack::Str"}

def is_lambda_type(t) -> bool:
    return t.get_canonical().spelling.startswith("(lambda at ")

FNPTR = re.compile(r"(.+)\(\*(const)?\)\((.*)\)")

LINK = re.compile(r"topstack::Basic(Ref|Ref16|Link8)<(\w+),(true|false)>")

def link_ty(t: str):
    """(width, 'opt'|'req', target) for a TopStack link type (Ref, OptRef, Ref16, ...), else None."""
    m = LINK.fullmatch(t)
    if not m: return None
    return {"Ref": "32", "Ref16": "16", "Link8": "8"}[m[1]], ("opt" if m[3] == "true" else "req"), m[2]

# The scalar types (V11), by their canonical clang spelling without spaces (an LP64 target:
# int64_t is long, uint64_t and size_t unsigned long), and their names in the S-expression.
SCAL = {"int": "int", "char": "char", "unsignedint": "u32", "long": "i64", "longlong": "i64",
        "unsignedlong": "u64", "unsignedlonglong": "u64", "bool": "bool",
        "float": "f32", "double": "f64",                    # V13
        "short": "i16", "unsignedshort": "u16", "signedchar": "i8", "unsignedchar": "u8",   # V15
        "topstack::Str": "str"}                             # V69: a handle, a scalar of its own

STR = "topstack::Str"
STR_FORMS = ("a Str is used through `=`, `+=` with a string or a char, `+`, `==` and the other comparisons, `s[i]`, `s.size()`, "
             "`s.empty()`, `s.copy()`, `s.substr(i, n)`, `s.find(x, i)`, `s.append_int(n);`, `s.clear();`, `s.truncate(n);`, "
             "`s.pop_back();`, `s.reserve(n);`, `s.free();`, `s.alive()`, `topstack::Str::keep(s)` and `s.write(stdout);`")

MATH = {"sqrt", "exp", "log", "log2", "log10", "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "cbrt",
        "floor", "ceil", "trunc", "round", "fabs", "abs", "pow", "atan2", "fmod", "hypot"}

def math_ref(c):
    """V70: std::sqrt(x) and the like on float or double arguments: "$msqrt" ("$fsqrt" on floats), or None."""
    r = c.referenced if c.kind == K.CALL_EXPR else None
    if r is None or r.kind != K.FUNCTION_DECL or r.spelling not in MATH or not r.location.is_in_system_header: return None
    kd = c.type.get_canonical().kind
    if kd not in (cl.TypeKind.FLOAT, cl.TypeKind.DOUBLE) or any(p.type.get_canonical().kind != kd for p in r.get_arguments()): return None
    return ("$f" if kd == cl.TypeKind.FLOAT else "$m") + r.spelling

def str_ref(c):
    """V69: the function of str.hpp a call names, or None."""
    r = c.referenced if c.kind == K.CALL_EXPR else None
    if r is None or r.location.file is None or not r.location.file.name.endswith("topstack/str.hpp"): return None
    return r.spelling

def str_codes(c) -> list:
    """V69: the bytes of an ordinary string literal, as written (adjacent literals joined)."""
    import ast
    out = b""
    for t in ts(c):
        if not re.fullmatch(r'"(?:[^"\\]|\\.)*"', t, re.S): raise NotCertifiable(f"string literal {t[:40]}")
        body = re.sub(r"\\(.)", lambda m: {"?": "?", "e": "\\x1b", "E": "\\x1b"}.get(m[1], m[0]), t[1:-1], flags=re.S)
        out += ast.literal_eval('b"' + "".join(ch if ord(ch) < 128 else "".join(f"\\x{b:02x}" for b in ch.encode()) for ch in body) + '"')
    if 0 in out: raise NotCertifiable("a string literal with a zero byte (C++ ends the text there)")
    return list(out)

def elem(s: str) -> str:
    if s in SCAL: return SCAL[s]
    if is_sname(s): return s
    raise NotCertifiable(f"element type {s}")

def map_kv(t: str):
    """V65: the scalar key and value types of topstack::HashMap<K,V>, or None."""
    m = re.fullmatch(r"topstack::HashMap<(\w+),(\w+)>", t)
    if not m: return None
    if m[1] not in SCAL or m[2] not in SCAL:
        raise NotCertifiable(f"a HashMap of scalar keys and values (here {m[1]} and {m[2]})")
    return SCAL[m[1]], SCAL[m[2]]

def slots_t(t: str):
    """V68: the element type of topstack::SlotArray<T>, or None."""
    t = t.rstrip("&")
    return t[len("topstack::SlotArray<"):-1] if t.startswith("topstack::SlotArray<") and t.endswith(">") else None

SLOT_FORMS = ("a SlotArray is used through `if (!s.resize(n)) return ...;`, `s.truncate(n);`, `s.clear();`, `s.size()`, "
              "`s.count()`, `s.has(i)`, `s.get(i)`, `s.get(i) = v;`, `s.emplace(i, v);`, `s.erase(i);`, `s.mark(i)` and `s.set_mark(i, m);`")

def lit_value(tok: str) -> int:
    t = tok.rstrip("uUlL").replace("'", "")
    if re.fullmatch(r"0[0-7]+", t): return int(t, 8)
    return int(t, 0)

RET = r"return(false)?;?"

def is_ret(c):
    """`return;`, `return false;` or (V76) `std::abort();`, with or without braces. Which of them stops
    this function is the checked form's to say: another one is a mismatch with it."""
    if c.kind == K.COMPOUND_STMT and len(kids(c)) == 1: c = kids(c)[0]
    return is_abort(c) or c.kind == K.RETURN_STMT and re.fullmatch(RET, "".join(ts(c))) is not None

def is_abort(c):
    """V76: `std::abort();` (or `abort();`), the library's."""
    c = strip(c)
    return c.kind == K.CALL_EXPR and re.fullmatch(r"(std::)?abort\(\);?", "".join(ts(c))) is not None \
        and c.referenced is not None and Path(c.referenced.location.file.name if c.referenced.location.file else "").name in ("stdlib.h", "cstdlib", "stdlib.h.inc")

def own_function(g, fn) -> bool:
    """A function of the same file as fn."""
    f = g.location.file
    return f is not None and fn.location.file is not None and f.name == fn.location.file.name

def root_stops(fn) -> bool:
    """V76: whether this root writes `std::abort();` where something fails, `if (!b.push(x)) std::abort();`. One that
    writes `return;` there keeps that everywhere, and a lone std::abort() in it is ordinary code (an assert)."""
    ab = rt = False
    for x in fn.walk_preorder():
        if x.kind != K.IF_STMT or len(kids(x)) != 2: continue
        b = body_of(kids(x)[1])
        if len(b) != 1: continue
        if is_abort(b[0]): ab = True
        elif is_ret(b[0]):
            c = strip(kids(x)[0]); c = deep(kids(c)[0]) if c.kind == K.UNARY_OPERATOR and ts(c)[:1] == ["!"] else c
            if c.kind == K.CALL_EXPR or re.search(r"std::cin|__builtin_\w+_overflow", "".join(ts(c))): rt = True
    return ab and not rt

def is_copy(c) -> bool:
    """A copy of a struct: the implicit copy (or move) constructor around one name."""
    c = strip(c)
    return c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.CONSTRUCTOR \
        and (c.referenced.is_copy_constructor() or c.referenced.is_move_constructor()) \
        and len(list(c.get_arguments())) == 1 and deep(list(c.get_arguments())[0]).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR)

def obj_src(c):
    """The object a copy copies (S x = y;  return y;  f(y) for S by value)."""
    if is_copy(c): return deep(list(strip(c).get_arguments())[0])
    c = deep(c)
    if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): return c
    raise NotCertifiable("a struct value is a named object here")

SV = "std::basic_string_view<char>"   # V43: std::string_view, as ctype spells it

def sv_src(a):
    """V43: what a std::string_view argument or initializer comes from: ("name", x) for another
    string_view variable, ("str", literal cursor) for a string literal, else refused."""
    lits = [x for x in a.walk_preorder() if x.kind == K.STRING_LITERAL]
    refs = [x for x in a.walk_preorder() if x.kind == K.DECL_REF_EXPR]
    if len(lits) == 1 and not refs: return ("str", lits[0])
    if len(refs) == 1 and not lits and plain_ty(ctype(refs[0].type)) == SV \
            and all(x.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR, K.DECL_REF_EXPR, K.PAREN_EXPR) for x in a.walk_preorder()):
        return ("name", refs[0].spelling)
    raise NotCertifiable("a std::string_view comes from a string literal or another std::string_view "
                         "variable (a view of a GrowBuf or of other memory is outside the subset)")

def plain_ty(t: str) -> str:
    """A local's type without a top-level const (E7 in astcmp)."""
    if t.startswith("const") and not t.endswith("*") and "[" not in t: t = t[5:]
    if t.endswith("*const"): t = t[:-5]
    return t

def body_of(c):
    """The statements of a body, braced or not."""
    return kids(c) if c.kind == K.COMPOUND_STMT else [c]

OPS = {"+": "add", "-": "sub", "*": "mul", "/": "div", "%": "rem",
       "&": "band", "|": "bor", "^": "bxor", "<<": "shl", ">>": "shr"}        # V13: bitwise

class Parser:
    def __init__(self, fns: dict, kind: str, structs=(), this: str | None = None, fields=(),
                 include=None, islands=None, island_ids=None, objects=()):
        self.structs = set(structs)
        self.scopes = []          # names of open topstack::Scope objects, innermost last
        self.pools = set()        # V15: names of topstack::SlotPool objects
        self.pool_t = {}          # V22: their element types
        self.tpools = set()       # V22: the pools of topstack::Tracked<T>
        self.safes = {}           # V22: topstack::SafePtr names -> their pool
        self.recbufs = {}         # V15: RecordBuf name -> its kinds
        self.fns = fns            # name -> FUNCTION_DECL of the file's certified functions
        self.site = 0
        self.kind = kind          # root, helper (bool), void, int, char, (ptr T), (val T), ctor, dtor
        self.stops = False        # V76: a root that stops with std::abort()
        self.preds = PREDS        # the bool functions that are predicates (V14)
        self.this = this          # the struct, inside a method, constructor or destructor
        self.fields_of_this = set(fields)
        self.names = set()        # names of the TopStack code seen so far (params, locals)
        self.include = include
        self.islands = islands if islands is not None else []      # (k, begin, end)
        self.island_ids = island_ids if island_ids is not None else [0]
        self.objects = set(objects)
        self.lams = {}            # V21: lambda or closure variable -> its parameter cursors
        self.mut_lams = set()     # V23: the mutable ones
        self.lam_caps = {}        # V41: each lambda's captures, as (param flag)
        self.fps = {}             # V21: function pointer variable -> (kind, param types)
        self.fp_cands = {}        # V21: function pointer variable -> the functions assigned to it
        self.tmpls = TMPLS        # V21: template name -> cursor
        self.factories = FACTORIES  # V21: closure factory name -> cursor
        self.owner = None           # V24: the free function this body is (lambdas passed on)

    def binop(self, c):
        ks = kids(c); end = ks[0].extent.end.offset
        for t in c.get_tokens():
            if t.extent.start.offset >= end: return t.spelling
        raise NotCertifiable("operator")

    def chain(self, c):
        """A member chain: ('name', 'x.a.b'), ('arrow', p, 'a.b') or ('index', (o, i), 'a.b')."""
        c = strip(c)
        if c.kind == K.DECL_REF_EXPR:
            if c.spelling not in self.names: raise NotCertifiable(f"{c.spelling} is not a variable of the TopStack code")
            return ("name", c.spelling, None)
        if c.kind == K.MEMBER_REF_EXPR:
            ks = kids(c)
            base = strip(ks[0]) if ks else None
            if not c.spelling and TPARAMS and base is not None:              # V23: x.f with x of a type parameter
                toks = ts(c)
                if len(toks) < 2 or toks[-2] != "." or not re.fullmatch(r"[A-Za-z_]\w*", toks[-1]):
                    raise NotCertifiable("a member of a T value: x.f")
                k, b, path = self.chain(base)
                if k != "name": raise NotCertifiable("a member of a T value: x.f")
                return ("name", f"{b}.{toks[-1]}", None)
            if base is None or base.kind == K.CXX_THIS_EXPR:            # f or this->f
                if self.this is None or c.spelling not in self.fields_of_this: raise NotCertifiable("member access")
                return ("name", "this." + c.spelling, None)
            if member_op(c) == "->": return ("arrow", self.name(base), c.spelling)
            if base.kind == K.CALL_EXPR and base.spelling == "operator[]":
                return ("index", index_parts(base), c.spelling)
            k, b, path = self.chain(base)
            if k == "name": return ("name", f"{b}.{c.spelling}", None)
            return (k, b, f"{path}.{c.spelling}")
        raise NotCertifiable(f"name {' '.join(ts(c))}")

    def name(self, c):
        k, b, _ = self.chain(c)
        if k != "name": raise NotCertifiable(f"name {' '.join(ts(c))}")
        return b

    def is_sizeof(self, c):
        c = strip(c)
        return c.kind == K.CXX_UNARY_EXPR and ts(c)[:1] == ["sizeof"]

    def sizeof_name(self, c):
        c = strip(c)
        inner = [x for x in kids(c)]
        if len(inner) != 1: raise NotCertifiable("sizeof form")
        return self.name(inner[0])

    def is_null(self, c):
        """`nullptr`, or (V56) `NULL` (GNU `__null`) where C++ converts it to a pointer."""
        d = deep(c)
        if d.kind == K.CXX_NULL_PTR_LITERAL_EXPR: return True
        return d.kind == K.GNU_NULL_EXPR and c.type.get_canonical().kind == cl.TypeKind.POINTER

    def is_ptr(self, c):
        c = strip(c)
        return c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and ctype(c.type).endswith("*")

    def ptr_field(self, c):
        """V53: `p->f` with f a pointer field: (p, f), else None."""
        c = strip(c)
        if c.kind != K.MEMBER_REF_EXPR or not ctype(c.type).endswith("*"): return None
        try: kd, b, path = self.chain(c)
        except NotCertifiable: return None
        return (b, path) if kd == "arrow" else None

    def notnull(self, p):
        """`p != nullptr`: a pointer, or (V53) a pointer field `q->f`."""
        pf = self.ptr_field(p)
        return f"(notnullf {pf[0]} {pf[1]})" if pf else f"(notnull {self.name(p)})"

    def cond(self, c):
        """A condition: a pointer means `p != nullptr`."""
        c = strip(c)
        if self.is_ptr(c): return self.notnull(c)
        return self.expr(c)

    def expr(self, c):
        if DFLT and isinstance(c, cl.Cursor) and c in DFLT: c = DFLT[c]           # V25: a default argument
        c = strip(c); k = c.kind; ks = kids(c)
        if (sf := self.str_form(c)) is not None: return sf                                # V69
        if (eo := esc_obj(c, star=True)) is not None: return f"(deref {self.name(eo)})"   # V49: *e
        if k == K.INTEGER_LITERAL:
            return self.num(c, "")
        if k == K.FLOATING_LITERAL:
            return self.flt(c, "")
        if k == K.CXX_BOOL_LITERAL_EXPR:
            return "(true)" if ts(c)[0] == "true" else "(false)"
        if k in (K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR):
            t = plain_ty(ctype(c.type))
            if t not in SCAL: raise NotCertifiable(f"cast to {t}")
            sub = [x for x in ks if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if len(sub) != 1: raise NotCertifiable("cast form")
            if t not in ("float", "double") and strip(sub[0]).kind == K.CALL_EXPR and math_ref(strip(sub[0])):
                # V70: a whole number from the math library: ordinary code may set it (nothing says it fits)
                raise NotCertifiable("a math function's result turned into a whole number is a statement of ordinary code: `int k = 0; k = static_cast<int>(std::sqrt(x));`")
            return f"(cast {SCAL[t]} {self.expr(sub[0])})"
        if k == K.CONDITIONAL_OPERATOR:                                             # V25: c ? a : b
            t = plain_ty(ctype(c.type))
            if t not in SCAL: raise NotCertifiable(f"a conditional of type {t}")
            cc, a, b = ks
            return f"(cond {SCAL[t]} {self.cond(cc)} {self.expr(a)} {self.expr(b)})"
        sa = self.safe_access(c)                                                    # V22
        if sa is not None:
            return f"(sderef {sa[1]})" if sa[0] == "sderef" else f"(pat {sa[1]} {sa[2]} {sa[3]})"
        if k == K.CALL_EXPR and c.spelling == "empty" and not own_method(c) and not list(c.get_arguments()):      # V22: RecordBuf
            mref = strip(kids(c)[0])
            if mref.kind == K.MEMBER_REF_EXPR and kids(mref) and deep(kids(mref)[0]).spelling in self.recbufs:
                return f"(empty {deep(kids(mref)[0]).spelling})"
        if k == K.CALL_EXPR and c.spelling == "alive" and not own_method(c) and not list(c.get_arguments()):
            mref = strip(kids(c)[0])
            if mref.kind == K.MEMBER_REF_EXPR and kids(mref) and deep(kids(mref)[0]).spelling in self.safes:
                return f"(alive {deep(kids(mref)[0]).spelling})"
            raise NotCertifiable("alive() form")
        if k == K.CALL_EXPR and c.spelling == "index_of" and len(list(c.get_arguments())) == 1:   # V15
            mref = strip(kids(c)[0])
            if mref.kind != K.MEMBER_REF_EXPR or not kids(mref) or self.name(kids(mref)[0]) not in self.pools:
                raise NotCertifiable("index_of form")
            q = deep(list(c.get_arguments())[0])
            if q.kind != K.DECL_REF_EXPR: raise NotCertifiable("pool.index_of(p) takes a pointer variable")
            return f"(indexof {self.name(kids(mref)[0])} {self.name(q)})"
        if k == K.CALL_EXPR and c.spelling == "bytes" and not own_method(c) and not list(c.get_arguments()):   # V26: an offset
            mref = strip(kids(c)[0])
            if mref.kind != K.MEMBER_REF_EXPR or not kids(mref) or strip(kids(mref)[0]).kind != K.DECL_REF_EXPR \
                    or strip(kids(mref)[0]).spelling not in self.recbufs:
                raise NotCertifiable("bytes() of a RecordBuf, for read_at")
            self.site += 1
            return f"(xcall {self.site} $recat (var {strip(kids(mref)[0]).spelling}))"
        if k == K.CALL_EXPR and c.spelling == "size" and not own_method(c) and not list(c.get_arguments()):
            mref = strip(kids(c)[0])
            if mref.kind != K.MEMBER_REF_EXPR or not kids(mref): raise NotCertifiable("size form")
            return f"(size {self.name(kids(mref)[0])})"
        if k == K.CALL_EXPR and c.spelling == "basic_string_view" and plain_ty(ctype(c.type)) == SV:   # V43
            kd, v = sv_src(c)
            return f"(var {v})" if kd == "name" else self.strlit(c)
        if k == K.CHARACTER_LITERAL:
            lit = ts(c)[0]
            esc = {"0": 0, "a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, "'": 39, "\\": 92, '"': 34}   # V69
            if (m := re.fullmatch(r"'\\([0abtnvfr'\\\"])'", lit)): return f"(chr {esc[m[1]]})"
            if not re.fullmatch(r"'[^'\\]'", lit) or ord(lit[1]) > 126: raise NotCertifiable(f"character literal {lit}")
            return f"(chr {ord(lit[1])})"
        if k == K.UNARY_OPERATOR:
            op = ts(c)[0]
            if op == "!=":                                                   # V78: `p->f != nullptr`, f an OptRef (C++20 calls its operator== and negates)
                q = strip(ks[0]); xs = list(q.get_arguments()) if q.kind == K.CALL_EXPR and q.spelling == "operator==" else []
                m = strip(xs[0]) if len(xs) == 2 else None; lk = link_ty(ctype(m.type).replace("const ", "")) if m is not None else None
                if lk and lk[1] == "opt" and m.kind == K.MEMBER_REF_EXPR and deep(xs[1]).kind == K.CXX_NULL_PTR_LITERAL_EXPR:
                    kd, b, path = self.chain(m)
                    if kd == "arrow": return f"(notnullf {b} {path})"
            if op == "-" and strip(ks[0]).kind == K.INTEGER_LITERAL:
                return self.num(strip(ks[0]), "-")
            if op == "-" and strip(ks[0]).kind == K.FLOATING_LITERAL:
                return self.flt(strip(ks[0]), "-")
            if op == "!": return f"(not {self.cond(ks[0])})"
            if op == "*": return f"(deref {self.name(ks[0])})"
            if op == "-": return f"(neg {self.expr(ks[0])})"                # V13
            if op == "~": return f"(compl {self.expr(ks[0])})"
            raise NotCertifiable(f"unary {op}")
        if k in (K.CALL_EXPR, K.MEMBER_REF_EXPR) and (sr := self.slot_read(c)) is not None: return sr    # V68
        if self.is_sizeof(c):
            return f"(sizeof {self.sizeof_name(c)})"
        if k in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR):
            kd, b, path = self.chain(c)
            if kd == "name": return f"(var {b})"
            if kd == "arrow": return f"(arrow {b} {path})"
            obj, idx = b
            return f"(indexf {self.name(obj)} {self.expr(idx)} {path})"
        if k == K.BINARY_OPERATOR:
            op = self.binop(c)
            if op in ("&&", "||"):
                return f"({'and' if op == '&&' else 'or'} {self.cond(ks[0])} {self.cond(ks[1])})"
            names = {"<": "lt", "<=": "le", ">": "gt", ">=": "ge", "==": "eq", "!=": "ne",
                     "+": "add", "-": "sub", "*": "mul", "/": "div", "%": "rem",
                     "&": "band", "|": "bor", "^": "bxor", "<<": "shl", ">>": "shr"}
            if op not in names: raise NotCertifiable(f"operator {op}")
            a, b = ks
            if op in ("==", "!=") and (self.is_null(a) or self.is_null(b)):
                p = b if self.is_null(a) else a
                return self.notnull(p) if op == "!=" else f"(not {self.notnull(p)})"
            if op in ("==", "!=") and self.is_ptr(strip(a)) and self.is_ptr(strip(b)):
                # V64: two pointers compared: by the objects they name (Coq's XPtrEq)
                if self.ptr_field(strip(a)) or self.ptr_field(strip(b)):
                    raise NotCertifiable("a pointer field compared with a pointer: read the field into a pointer first")
                return f"(ptreq {'ne' if op == '!=' else 'eq'} {self.name(strip(a))} {self.name(strip(b))})"
            rhs = strip(b)
            def size_of(x):
                x = strip(x)
                if x.kind == K.CALL_EXPR and x.spelling == "size" and not own_method(x) and not list(x.get_arguments()) and kids(x):
                    mref = strip(kids(x)[0])
                    if mref.kind == K.MEMBER_REF_EXPR:
                        return self.name(strip(kids(mref)[0])) if kids(mref) else self.name(mref)
                return None
            if op == "<" and size_of(b):
                return f"(ltsize {self.expr(a)} {size_of(b)})"
            # V25 (E18): b.size() > i, i >= b.size(), b.size() <= i
            if op == ">" and size_of(a): return f"(ltsize {self.expr(b)} {size_of(a)})"
            if op == ">=" and size_of(b): return f"(not (ltsize {self.expr(a)} {size_of(b)}))"
            if op == "<=" and size_of(a): return f"(not (ltsize {self.expr(b)} {size_of(a)}))"
            if op == "<" and self.is_sizeof(rhs):
                return f"(ltsizeof {self.expr(a)} {self.sizeof_name(rhs)})"
            return f"({names[op]} {self.expr(a)} {self.expr(b)})"
        if k == K.CALL_EXPR and c.spelling == "operator[]":
            obj, idx = index_parts(c)
            return f"(index {self.name(obj)} {self.expr(idx)})"
        if k == K.ARRAY_SUBSCRIPT_EXPR and len(ks) == 2:          # a string literal array
            return f"(index {self.name(ks[0])} {self.expr(ks[1])})"
        if k == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.FUNCTION_DECL \
                and irname(c.referenced) in self.fns:            # a nested (pure) call
            s = self.site; self.site += 1
            return f"(xcall {s} {irname(c.referenced)} {' '.join(self.xarg(p, a) for p, a in zip(c.referenced.get_arguments(), c.get_arguments()))})"
        if k == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.FUNCTION_DECL \
                and (c.referenced.spelling in self.tmpls or c.referenced.spelling in TOVL) and c.referenced.get_num_template_arguments() > 0:   # V21
            g = self.tmpl_name(c.referenced)
            s = self.site; self.site += 1
            return f"(xcall {s} {g} {' '.join(self.lam_arg(a) or self.expr(a) for a in c.get_arguments())})"
        if (dt := dep_tcall(c, TPARAMS)):                                                               # V39
            s = self.site; self.site += 1
            return f"(xcall {s} {dep_tname(*dt)} {' '.join(self.expr(a) for a in list(deep(c).get_arguments()))})"
        if (m := math_ref(c)):                                                                          # V70
            s = self.site; self.site += 1
            return f"(xcall {s} {m} {' '.join(self.expr(a) for a in c.get_arguments())})"
        if self.lam_target(c):                                                                          # V21
            s = self.site; self.site += 1
            return f"(xcall {s} {self.lam_target(c)} {' '.join(self.expr(a) for a in list(c.get_arguments())[1:])})"
        if self.dep_target(c):                                                                          # V24
            s = self.site; self.site += 1
            return f"(xcall {s} {self.dep_target(c)} {' '.join(self.expr(a) for a in list(c.get_arguments()))})"
        if self.fp_target(c):                                                                           # V22
            s = self.site; self.site += 1
            return f"(xcall {s} {self.fp_target(c)} {' '.join(self.expr(a) for a in c.get_arguments())})"
        if TPARAMS and k == K.CALL_EXPR and c.referenced is None:
            raise NotCertifiable("a template's body calls something that depends on its type parameters "
                                 "(a member of a T-typed value, or an overloaded function): outside the subset")
        raise NotCertifiable(f"expression {k.name}")

    def str_form(self, c):
        """V69: an expression whose value is a Str, or that asks one something; None for anything else."""
        def call(op, *a):
            s = self.site; self.site += 1
            return f"(xcall {s} {op} {' '.join(a)})"
        k = c.kind
        if k == K.STRING_LITERAL:
            return call("$slit", *(f"(num {b})" for b in str_codes(c)))
        if k == K.UNARY_OPERATOR and kids(c) and str_ref(e := strip(kids(c)[0])) == "operator==" and ts(c)[:1] != ["!"]:
            a = list(e.get_arguments())
            return call("$sne", self.expr(a[0]), self.expr(a[1]))
        if k != K.CALL_EXPR: return None
        if c.spelling == "basic_string_view" and len(list(c.get_arguments())) == 1 \
                and strip(list(c.get_arguments())[0]).kind == K.STRING_LITERAL and plain_ty(ctype(c.type)) == SV:
            return self.expr(list(c.get_arguments())[0])
        if c.spelling in ("operator<", "operator>", "operator<=", "operator>=") and kids(c) \
                and str_ref(e := strip(kids(c)[0])) == "operator<=>":
            a = list(e.get_arguments())
            return call({"<": "$slt", ">": "$sgt", "<=": "$sle", ">=": "$sge"}[c.spelling[8:]], self.expr(a[0]), self.expr(a[1]))
        f = str_ref(c)
        if f is None: return None
        a = [x for x in c.get_arguments()]
        if f == "Str":
            if not a: return "(numt str 0)"
            if len(a) == 1: return self.expr(a[0])
        if f == "operator+": return call("$scat", self.expr(a[0]), self.expr(a[1]))
        if f == "operator==": return call("$seq", self.expr(a[0]), self.expr(a[1]))
        if f == "keep" and len(a) == 1: return call("$skeep", self.expr(a[0]))
        if f in ("size", "operator[]"): return None                     # as a GrowBuf's
        if f in ("empty", "alive", "copy", "substr", "find") and kids(c):
            m = strip(kids(c)[0])
            given = [x for x in a if ts(x)]                              # (not the defaults)
            if m.kind == K.MEMBER_REF_EXPR and kids(m):
                return call({"empty": "$sempty", "alive": "$salive", "copy": "$scopy", "substr": "$ssub", "find": "$sfind"}[f],
                            self.expr(kids(m)[0]), *(self.expr(x) for x in given))
        raise NotCertifiable(f"{STR_FORMS} (`{f}` here)")

    def str_item(self, c):
        """V69: a statement on a Str: x = e;  x += e;  x.append_int(e);  x.clear(); ..."""
        f = str_ref(c)
        if f is None: return None
        a = list(c.get_arguments())
        if f == "operator=" and len(a) == 2:
            lhs, rhs = strip(a[0]), a[1]
            if self.is_call(sdeep(rhs)):
                if self.chain(lhs)[0] != "name": raise NotCertifiable("a call's result stored straight into a field: put it in a variable first")
                return self.call(sdeep(rhs), f"(set {self.name(lhs)})")
            _, write = self.lvalue(lhs)
            return write(self.expr(rhs))
        if f == "operator+=" and len(a) == 2:
            return f"(strop += {self.str_var(a[0])} {self.expr(a[1])})"
        if kids(c) and strip(kids(c)[0]).kind == K.MEMBER_REF_EXPR and kids(strip(kids(c)[0])):
            x = kids(strip(kids(c)[0]))[0]
            if f in ("append_int", "reserve", "truncate") and len(a) == 1: return f"(strop {f} {self.str_var(x)} {self.expr(a[0])})"
            if f in ("clear", "free", "pop_back"): return f"(strop {f} {self.str_var(x)})"
            if f == "write" and len(a) == 1 and deep(a[0]).spelling == "stdout": return f"(strop write {self.str_var(x)})"
        raise NotCertifiable(f"{STR_FORMS} (`{f}` here)")

    def str_var(self, x):
        x = strip(x)
        if x.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or self.chain(x)[0] != "name":
            raise NotCertifiable("a Str is changed through a variable: `topstack::Str s = p->f;` names the same string, then `s += ...;`")
        return self.name(x)

    def flt(self, c, sign):
        """A float literal (V13): its digits as written, and float (a suffix f) or double."""
        tok = ts(c)[0]
        m = re.fullmatch(r"([0-9]+\.[0-9]+(?:[eE][-+]?[0-9]+)?)([fF]?)", tok)
        if not m: raise NotCertifiable(f"float literal {tok} (write it as digits.digits, with an optional exponent and f)")
        w = "32" if m[2] else "64"
        return f"(flt {w} {sign}{m[1].replace('E', 'e')})"

    def num(self, c, sign):
        """An integer literal: (num v) for an int, (numt T v) for the other types."""
        v = lit_value(ts(c)[0]); t = SCAL.get(plain_ty(ctype(c.type)))
        if t is None: raise NotCertifiable("literal type")
        return f"(num {sign}{v})" if t == "int" else f"(numt {t} {sign}{v})"

    def ptrval(self, c):
        """A pointer used as a field value: nullptr or a pointer name."""
        if self.is_null(c): return "(nullv)"
        if self.is_call(c):                                                     # V56: a clearer refusal
            raise NotCertifiable("a call's result stored straight into a pointer field (`p->left = f(...)`): "
                                 "put it in a pointer variable first (`Node* t = f(...); p->left = t;`)")
        if (pf := self.ptr_field(deep(c))): return f"(arrow {pf[0]} {pf[1]})"      # V53: q->g
        return f"(ptrof {self.name(deep(c))})"

    def flat_values(self, init_list):
        out = []
        given = kids(init_list)
        rd = init_list.type.get_canonical().get_declaration()
        fields = [f for f in rd.get_children() if f.kind == K.FIELD_DECL]
        for j, y in enumerate(given):
            sub = next((x for x in y.walk_preorder() if x.kind == K.INIT_LIST_EXPR), None)
            yt = ctype(y.type)
            if sub is not None and yt in self.structs: out += self.flat_values(sub)
            elif deep(y).kind == K.GNU_NULL_EXPR and j < len(fields) \
                    and fields[j].type.get_canonical().kind == cl.TypeKind.POINTER:
                out.append("(nullv)")                     # V56: NULL for a pointer field
            elif yt.endswith("*") or self.is_null(y): out.append(self.ptrval(y))
            else: out.append(self.expr(y))
        st = plain_ty(ctype(init_list.type))
        fd = FIELDDFLT.get(st)
        if fd is not None and len(given) < len(fd):                          # V50: T{} and T{a}
            rest = fd[len(given):]
            if any(r is None for r in rest):
                raise NotCertifiable(f"{st}{{...}} leaves out a field whose default is not a number, character or bool literal: give every field")
            out += rest
        return out

    def strlit(self, c):
        """A string literal as a Text field's value: (str codes...)."""
        lits = [x for x in c.walk_preorder() if x.kind == K.STRING_LITERAL]
        if len(lits) != 1: raise NotCertifiable("a Text field is pushed with a string literal")
        t = ts(lits[0])[0]
        if not re.fullmatch(r'"[ !#-\[\]-~]*"', t): raise NotCertifiable("a Text's literal: printable, no quote or backslash")
        return "(str " + " ".join(str(ord(ch)) for ch in t[1:-1]) + ")"

    def recbuf_call(self, cc):
        """V15: o.push(K{...}) and o.for_each(topstack::overload{lambdas...})."""
        o = self.name(kids(strip(kids(cc)[0]))[0]); ks = self.recbufs[o]
        args = list(cc.get_arguments())
        at = None
        if cc.spelling == "read_at":                                                 # V26
            if len(args) != 2 or deep(args[0]).kind != K.DECL_REF_EXPR or deep(args[0]).spelling not in self.names:
                raise NotCertifiable("read_at(offset, topstack::overload{...}) with an offset variable from bytes()")
            at = deep(args[0]).spelling; args = args[1:]
        if len(args) != 1: raise NotCertifiable("RecordBuf call form")
        if cc.spelling == "push":
            k = plain_ty(ctype(args[0].type))
            if k not in ks: raise NotCertifiable(f"push of {k}, not a kind of {o}")
            il = [x for x in args[0].walk_preorder() if x.kind == K.INIT_LIST_EXPR]
            vals = []
            fts = [ctype(f.type) for f in args[0].type.get_canonical().get_declaration().get_children() if f.kind == K.FIELD_DECL]
            es = kids(il[0]) if il else []
            if len(es) != len(fts): raise NotCertifiable(f"push of {k}: a value for each field")
            for e, ft in zip(es, fts):
                if ft.startswith("topstack::Array<"):                               # V24: {e1, e2, ...}
                    li = deep(e)
                    while li.kind == K.UNEXPOSED_EXPR and kids(li): li = deep(kids(li)[0])
                    if li.kind != K.INIT_LIST_EXPR: raise NotCertifiable("an Array field is pushed with a brace list {e1, e2, ...}")
                    s0 = self.site; self.site += 1
                    vals.append(f"(xcall {s0} $list {' '.join(self.expr(x) for x in kids(li))})")
                else:
                    vals.append(self.strlit(e) if ft.startswith("topstack::Text<") else self.expr(e))
            return f"(recpush {o} ({' '.join(ks)}) {k} {' '.join(vals)})"
        lams = [x for x in args[0].walk_preorder() if x.kind == K.LAMBDA_EXPR]
        if not lams: raise NotCertifiable("for_each takes topstack::overload{...} of lambdas")
        hs, dflt = [], None
        saved = self.kind; self.kind = "void"
        try:
            for lam in lams:
                if "".join(ts(lam)[:3]) != "[&]": raise NotCertifiable("a for_each handler captures by reference: [&]")
                ps = [x for x in kids(lam) if x.kind == K.PARM_DECL]
                body = [x for x in kids(lam) if x.kind == K.COMPOUND_STMT]
                if len(ps) != 1 or len(body) != 1: raise NotCertifiable("a for_each handler takes one record")
                pt = "".join(ts(ps[0]))
                if "auto" in pt:
                    if ps[0].spelling: raise NotCertifiable("the catch-all handler is [&](const auto&)")
                    dflt = " ".join(self.block(kids(body[0])))
                    continue
                k = plain_ty(ctype(ps[0].type)).replace("const", "").rstrip("&")
                if cc.spelling == "edit":                                           # V21
                    if pt.startswith("const") or not pt.rstrip(ps[0].spelling).endswith("&"):
                        raise NotCertifiable("an edit handler takes K& (its fields are written back)")
                elif not pt.startswith("const") or not pt.rstrip(ps[0].spelling).endswith("&"):
                    raise NotCertifiable("a for_each handler takes const K&")
                if ps[0].spelling: self.names.add(ps[0].spelling)
                hs.append(f"({k} {ps[0].spelling or '@'} ({' '.join(self.block(kids(body[0])))}))")   # @: unnamed (V22)
        finally:
            self.kind = saved
        self.site += 1
        if cc.spelling == "edit":                                                    # V21
            if dflt is not None: raise NotCertifiable("an edit has a handler for every kind")
            return f"(recedit {self.site} {o} ({' '.join(ks)}) ({' '.join(hs)}))"
        d = f"(dflt ({dflt}))" if dflt is not None else "nodflt"
        if at is not None:                                                           # V26
            return f"(readat {self.site} {o} {at} ({' '.join(ks)}) ({' '.join(hs)}) {d})"
        return f"(foreach {self.site} {o} ({' '.join(ks)}) ({' '.join(hs)}) {d})"

    def lambda_sexp(self, name, lam, factory_params=None):
        """V21: `auto name = [caps](params) -> T { body };` (name `-` for a factory's)."""
        toks = ts(lam)
        if not toks or toks[0] != "[": raise NotCertifiable("lambda form")
        i = 1; cap = []
        while toks[i] != "]": cap.append(toks[i]); i += 1
        groups, cur = [], []
        for t in cap:
            if t == ",": groups.append(cur); cur = []
            else: cur.append(t)
        if cur: groups.append(cur)
        dflt, explicit = 0, {}
        for g in groups:
            if g == ["&"]: dflt = 1
            elif g == ["="]: dflt = 2
            elif len(g) == 2 and g[0] == "&" and re.fullmatch(r"[A-Za-z_]\w*", g[1]): explicit[g[1]] = True
            elif len(g) == 1 and re.fullmatch(r"[A-Za-z_]\w*", g[0]) and g[0] != "this": explicit[g[0]] = False
            else: raise NotCertifiable("a lambda captures variables by name, by reference or by copy ([&], [=], [&x], [x])")
        ps = [x for x in kids(lam) if x.kind == K.PARM_DECL]
        body = [x for x in kids(lam) if x.kind == K.COMPOUND_STMT]
        if len(body) != 1: raise NotCertifiable("lambda body")
        if "mutable" in toks[:toks.index("{")] if "{" in toks else False:        # V23: its copies are its state
            mut = True; self.mut_lams.add(name)
        else: mut = False
        lo, hi = lam.extent.start.offset, lam.extent.end.offset
        order = list(explicit)
        for x in body[0].walk_preorder():
            r = x.referenced if x.kind == K.DECL_REF_EXPR else None
            if r is None or r.kind not in (K.VAR_DECL, K.PARM_DECL): continue
            if r.semantic_parent is not None and r.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
            if lo <= r.extent.start.offset < hi: continue                    # the lambda's own
            if r.spelling not in order: order.append(r.spelling)
        caps = []
        for v in order:
            decl = next((x.referenced for x in body[0].walk_preorder() if x.kind == K.DECL_REF_EXPR
                         and x.spelling == v and x.referenced is not None), None)
            byref = explicit[v] if v in explicit else dflt == 1
            if v not in explicit and dflt == 0: raise NotCertifiable(f"the lambda uses {v} without capturing it")
            if decl is None:
                if factory_params is not None and v in factory_params: t = factory_params[v]
                else: raise NotCertifiable(f"capture {v} form")
            else:
                t = plain_ty(ctype(decl.type)).rstrip("&")
            if t in SCAL: prm = f"({'ref' if byref else 'val'} {SCAL[t]} {v})"
            elif t.startswith("topstack::GrowBuf<") and byref: prm = f"(buf {elem(t[18:-1])} {v})"
            elif t in self.structs and byref: prm = f"(struct {t} {v})"
            elif t == SV and not byref: prm = f"(view {v})"                                  # V43: by copy
            elif t == SV: raise NotCertifiable(f"a lambda captures the std::string_view {v} by copy, not by reference")
            else: raise NotCertifiable(f"a lambda captures {v} (of type {t}) {'by reference' if byref else 'by copy'}")
            caps.append(f"({prm} {'explicit' if v in explicit else 'implicit'})")
        # the result: written (-> T), else what its returns return
        rk = "void"; deduced = 0
        if "->" in toks and "{" in toks and toks.index("->") < toks.index("{"):
            rt = "".join(toks[toks.index("->") + 1:toks.index("{")])
            rk = "void" if rt == "void" else f"(val {SCAL[rt]})" if rt in SCAL else None
            if rk is None: raise NotCertifiable(f"lambda result type {rt}")
        else:
            for x in body[0].walk_preorder():
                if x.kind == K.RETURN_STMT and kids(x) and not any(
                        y.kind == K.LAMBDA_EXPR and y.extent.start.offset > lam.extent.start.offset
                        and y.extent.start.offset <= x.extent.start.offset < y.extent.end.offset
                        for y in body[0].walk_preorder()):
                    t = plain_ty(ctype(kids(x)[0].type))
                    if t not in SCAL: raise NotCertifiable("a lambda returns a scalar")
                    rk = f"(val {SCAL[t]})"; deduced = 6; break       # V24: no -> T
        saved = (self.kind, set(self.names))
        self.kind = rk
        try:
            self.names |= {p.spelling for p in ps}
            items = self.block(kids(body[0]))
        finally:
            self.kind, self.names = saved
        self.lams[name] = ps
        self.lam_caps[name] = caps                                                     # V41
        if self.owner is not None:                                                     # V24
            LAM_AT.setdefault(lam.type.get_canonical().spelling, []).append((self.owner, name))
        return f"(lam {name} {dflt + 3 * mut + deduced} (caps {' '.join(caps)}) (params {' '.join(param_sexp(p) for p in ps)}) {rk} ({' '.join(items)}))"

    def fp_init(self, n, rhs):
        """V21: what a function pointer is set to: (fpname g) or (fpcond c g1 g2)."""
        r = deep(rhs)
        def fname(x):
            x = deep(x)
            if x.kind == K.UNARY_OPERATOR and ts(x)[:1] == ["&"]: x = deep(kids(x)[0])
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL \
                    and irname(x.referenced) != x.referenced.spelling:                  # V35
                raise NotCertifiable(f"a function pointer to {x.referenced.spelling}(), which is overloaded")
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL \
                    and x.referenced.spelling in self.fns:
                return x.referenced.spelling
            raise NotCertifiable("a function pointer is set to &f or c ? &f : &g, f and g functions of the file")
        if r.kind == K.CONDITIONAL_OPERATOR:
            c, a, b = kids(r)
            return f"(fpcond {self.cond(c)} {fname(a)} {fname(b)})"
        return f"(fpname {fname(r)})"

    def values(self, arg):
        """The element value: [e] for a scalar, the leaves of T{e1, ...} for a struct."""
        for x in arg.walk_preorder():
            if x.kind == K.INIT_LIST_EXPR:
                return self.flat_values(x)
        return [self.expr(arg)]

    def arg_values(self, args):
        """The leaves for make/push: one argument T{...} or e, or the fields one by one
        (a struct with links is built in place: make<T>(a, b, ...))."""
        args = list(args)
        if len(args) == 1: return self.values(args[0])
        out = []
        for y in args:
            yt = ctype(y.type)
            if yt in self.structs: out += self.values(y)
            elif yt.endswith("*") or self.is_null(y): out.append(self.ptrval(y))
            else: out.append(self.expr(y))
        return out

    def alloc(self, init):
        """(owner, values) for topstack::make<T>(v), o.make<T>(v), o.push(v); V26: a struct's
        last {this} links left out are given the value $self."""
        o, vals = self.alloc0(init)
        et = ctype(strip(init).type).rstrip("*").strip()
        miss = LEAFSELF.get(et, [])[len(vals):]
        if miss and all(miss): vals = list(vals) + ["(var $self)"] * len(miss)
        return o, vals

    def alloc0(self, init):
        init = strip(init)
        while init.kind == K.UNEXPOSED_EXPR and kids(init): init = strip(kids(init)[0])
        t = "".join(ts(init))
        if t.startswith("topstack::make<"):
            # V77: in a function or method that opens no Scope the object is on the stack of the caller's innermost Scope
            # ($up, as for heap_new; Coq's mu_file). A root, constructor or destructor has no caller in the certified code.
            if not self.scopes and self.kind in ("root", "ctor", "dtor"): raise NotCertifiable("topstack::make without an open Scope")
            made = plain_ty(ctype(init.type)).rstrip(" *")
            if not list(init.get_arguments()) and FIELDDFLT.get(made):                 # V84: a refusal that says what to write
                raise NotCertifiable(f"make<{made}>() with no values: give every field one, `topstack::make<{made}>(a, b)`")
            return (self.scopes[-1] if self.scopes else "$up"), self.arg_values(init.get_arguments())
        if init.kind == K.CALL_EXPR and init.spelling in ("make", "push") and not own_method(init):
            mref = strip(kids(init)[0])
            obj = strip(kids(mref)[0]) if kids(mref) else None
            if obj is None or obj.kind == K.CXX_THIS_EXPR:
                if self.this is None: raise NotCertifiable("allocation form")
                return "this." + mref.spelling, self.arg_values(init.get_arguments())
            return self.name(obj), self.arg_values(init.get_arguments())
        if (sc := self.slot_call(init)) is not None: raise NotCertifiable(f"{SLOT_FORMS} (`{sc[1]}` here)")     # V68
        raise NotCertifiable("allocation form")

    def args(self, params, args):
        out = []
        params = list(params); args = list(args)
        if len(params) != len(args): raise NotCertifiable("argument count")
        for p, a in zip(params, args):
            pt = plain_ty(ctype(p.type))
            if pt in SCAL: out.append(f"(exp {self.expr(a)})")
            elif FNPTR.fullmatch(pt): out.append(f"(exp {self.fp_value(a)})")              # V23
            elif pt == SV:                                                                     # V43
                kd, v = sv_src(a)
                out.append(f"(name {v})" if kd == "name" else f"(exp {self.strlit(a)})")
            elif pt in self.structs: out.append(f"(name {self.name(obj_src(a))})")   # V14: a struct by value
            elif pt.endswith("*") and self.is_null(a): out.append("(null)")
            elif pt.endswith("*") and (pf := self.ptr_field(deep(a))): out.append(f"(exp (arrow {pf[0]} {pf[1]}))")   # V53
            else: out.append(f"(name {self.name(a)})")
        return out

    def tmpl_name(self, ref):
        """V21: a call of a template's specialization: its instance name, recorded."""
        n = ref.get_num_template_arguments()
        args, keys = [], []
        for i in range(n):
            try: kd = ref.get_template_argument_kind(i)
            except ValueError:                             # V48: libclang has no name for a pack's kind
                raise NotCertifiable("a parameter pack in a certified template")
            if kd == cl.TemplateArgumentKind.TYPE and is_lambda_type(ref.get_template_argument_type(i)):   # V24
                at = LAM_AT.get(ref.get_template_argument_type(i).get_canonical().spelling, [])
                if len(at) != 1: raise NotCertifiable("a lambda passed to a template is a lambda variable of a free function")
                h = f"{at[0][0]}${at[0][1]}"
                args.append(h); keys.append(f"(lam {h})"); continue
            if kd == cl.TemplateArgumentKind.TYPE:
                tt = plain_ty(ctype(ref.get_template_argument_type(i)))
                t = SCAL.get(tt)
                if t is None and tt in self.structs and tt in STRUCT_CURSORS:          # V23: a struct
                    args.append(tt); keys.append(f"(type {tt})"); continue
                if t is None: raise NotCertifiable("a template argument is a scalar type or a struct of the file")
                args.append(CTY[t]); keys.append(f"(type {t})")
            elif kd == cl.TemplateArgumentKind.INTEGRAL:
                v = ref.get_template_argument_value(i)
                args.append(str(v)); keys.append(f"(val {v})")
            else:
                raise NotCertifiable("template argument kind")
        g = tres(ref.spelling, len(list(ref.get_arguments())))                     # V48
        INSTS.setdefault(g, {})[tuple(keys)] = True
        return (g + "<" + ", ".join(args) + ">").replace(" ", "~")

    def lam_target(self, c):
        """V21: `f(...)` for a lambda or closure variable f: f's name, else None."""
        c = deep(c)
        if c.kind != K.CALL_EXPR or c.spelling != "operator()": return None
        obj = deep(kids(c)[0]) if kids(c) else None
        if obj is not None and obj.kind == K.DECL_REF_EXPR and obj.spelling in self.lams: return obj.spelling
        return None

    def lam_arg(self, a):
        """V24: a lambda variable passed to a template: (var f), else None."""
        x = deep(a)
        if x.kind == K.DECL_REF_EXPR and x.spelling in self.lams and is_lambda_type(x.type): return f"(var {x.spelling})"
        return None

    def dep_target(self, c):
        """V24: in a template, `f(...)` for a parameter f whose type is a type parameter
        (a lambda passed in): f's name, else None."""
        if not TPARAMS: return None
        c = deep(c)
        if c.kind != K.CALL_EXPR or not kids(c): return None
        f = deep(kids(c)[0])
        if f.kind == K.DECL_REF_EXPR and f.referenced is not None and f.referenced.kind == K.PARM_DECL \
                and plain_ty(ctype(f.referenced.type)).rstrip("&") in TPARAMS.values():
            return f.spelling
        # V41: in a struct template's method, `f(...)` for its field `F f;` (a lambda stored in it)
        if f.kind == K.MEMBER_REF_EXPR and f.referenced is not None and f.referenced.kind == K.FIELD_DECL \
                and self.this is not None and plain_ty(ctype(f.referenced.type)) in TPARAMS.values() \
                and (not kids(f) or deep(kids(f)[0]).kind == K.CXX_THIS_EXPR):
            if kids(f) and ts(f)[:2] == ["this", "->"]: raise NotCertifiable("a lambda field is called as f(...), not this->f(...)")
            return f.spelling
        return None

    def fp_target(self, c):
        """V21: `f(...)` through a function pointer variable f: f's name, else None.
        V23: also a function pointer parameter, and a field (`o.f(...)`, `f(...)` in a method)."""
        c = deep(c)
        if c.kind != K.CALL_EXPR or c.referenced is None: return None
        if c.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and c.referenced.spelling in self.fps:
            return c.referenced.spelling
        if c.referenced.kind == K.FIELD_DECL and FNPTR.fullmatch(plain_ty(ctype(c.referenced.type))):
            callee = [x for x in kids(c)][0]
            return self.name(callee)
        return None

    def xarg(self, p, a):
        """An argument inside an expression (V23: a function pointer parameter takes &g or a pointer)."""
        if FNPTR.fullmatch(plain_ty(ctype(p.type))): return self.fp_value(a)
        return self.expr(a)

    def fp_value(self, a):
        """V23: a function pointer value: `&g` or `g` (g a function of the file), or a
        function pointer variable, parameter or field."""
        x = deep(a)
        if x.kind == K.UNARY_OPERATOR and ts(x)[:1] == ["&"]: x = deep(kids(x)[0])
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL:
            if irname(x.referenced) != x.referenced.spelling:                            # V35
                raise NotCertifiable(f"a function pointer to {x.referenced.spelling}(), which is overloaded")
            if x.referenced.spelling not in self.fns: raise NotCertifiable("a function pointer to a function of the file")
            return f"(var &{x.referenced.spelling})"
        if any("(lambda at " in (d.type.spelling or "") for d in x.walk_preorder()):           # V45
            raise NotCertifiable("a lambda passed where a function pointer is expected (take it as `template <class F>` "
                                 "and call f(x), or pass a static function with &f)")
        if FNPTR.fullmatch(plain_ty(ctype(x.type))):
            return f"(var {self.name(x)})"
        raise NotCertifiable("a function pointer value: &f, or a function pointer")

    def dep_method(self, c):
        """V23: in a template, `x.m(...)` with x of a type parameter T that is instantiated
        with structs only: (T, x, m, the method of the first such struct), after checking
        that every one of them has a method m of the same signature."""
        c = strip(c)                       # (not deep(): x.m() without arguments is a call of one child)
        while c.kind == K.UNEXPOSED_EXPR and len(kids(c)) == 1: c = strip(kids(c)[0])
        if not TPARAMS or c.kind != K.CALL_EXPR or c.referenced is not None or not kids(c): return None
        mref = strip(kids(c)[0])
        if mref.kind != K.MEMBER_REF_EXPR or not kids(mref): return None
        base = strip(kids(mref)[0])
        tn = plain_ty(ctype(base.type)).rstrip("&")
        if tn not in DEP_ARGS: return None
        toks = [t for t in ts(mref)]
        m = toks[-1] if toks and re.fullmatch(r"[A-Za-z_]\w*", toks[-1]) else None
        if m is None or (len(toks) >= 2 and toks[-2] != "."): raise NotCertifiable("a member call on a T value: x.m(...)")
        sigs, first = set(), None
        for sname in DEP_ARGS[tn]:
            ms = [x for x in kids(STRUCT_CURSORS[sname]) if x.kind == K.CXX_METHOD and x.spelling == m]
            if len(ms) != 1: raise NotCertifiable(f"{sname} has no method {m} (or more than one)")
            sigs.add((ms[0].result_type.get_canonical().spelling,
                      tuple(a.type.get_canonical().spelling for a in ms[0].get_arguments())))
            first = first or ms[0]
        if len(sigs) != 1: raise NotCertifiable(f"the structs {tn} stands for have different methods {m}")
        return tn, self.name(base), m, first

    def is_call(self, c):
        if self.dep_method(c): return True
        c = deep(c)
        if self.lam_target(c) or self.fp_target(c) or self.dep_target(c): return True
        if dep_tcall(c, TPARAMS): return True                                 # V39
        if c.kind != K.CALL_EXPR or c.referenced is None: return False
        ref = c.referenced
        if ref.kind == K.FUNCTION_DECL:
            return irname(ref) in self.fns or ((ref.spelling in self.tmpls or ref.spelling in TOVL) and ref.get_num_template_arguments() > 0)
        return ref.kind == K.CXX_METHOD and ref.semantic_parent is not None and struct_of(ref.semantic_parent) in self.structs

    def is_pred(self, c):
        """A call of a bool predicate (V14): a value, not a success test."""
        c = deep(c); ref = c.referenced
        return ref is not None and ref.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and fn_key(ref) in self.preds

    def call(self, call, dst):
        if (dm := self.dep_method(call)):                                     # V23: x.m() on a T value
            tn, obj, m, meth = dm
            c0 = strip(call)
            while c0.kind == K.UNEXPOSED_EXPR and len(kids(c0)) == 1: c0 = strip(kids(c0)[0])
            s = self.site; self.site += 1
            return f"(call {s} (meth {tn} {obj} {m}) {dst} {' '.join(self.args(meth.get_arguments(), c0.get_arguments()))})"
        call = deep(call)
        ref = call.referenced
        if (dtc := dep_tcall(call, TPARAMS)):                                 # V39: a template from a template
            tc = TMPLS[dtc[0]]
            prms = [k for k in kids(tc) if k.kind == K.PARM_DECL]
            out = []
            for q, a in zip(prms, call.get_arguments()):
                x = deep(a)
                if q.type.spelling.replace(" ", "").endswith("&"):
                    if x.kind != K.DECL_REF_EXPR: raise NotCertifiable("a reference argument is a variable")
                    out.append(f"(name {x.spelling})")
                else: out.append(f"(exp {self.expr(a)})")
            s = self.site; self.site += 1
            return f"(call {s} (free {dep_tname(*dtc)}) {dst} {' '.join(out)})"
        if (dt := self.dep_target(call)):                                     # V24: a lambda passed in
            s = self.site; self.site += 1
            return f"(call {s} (free {dt}) {dst} {' '.join(f'(exp {self.expr(a)})' for a in call.get_arguments())})"
        lt, ft = self.lam_target(call), self.fp_target(call)
        if lt or ft:                                                          # V21
            params = self.lams[lt] if lt else None
            cargs = list(call.get_arguments())[1:] if lt else list(call.get_arguments())   # operator(): the object first
            if lt:
                out = self.args(params, cargs)
            else:
                fpt = self.fps.get(ft) or fnptr_sig(plain_ty(ctype(deep([x for x in kids(call)][0]).type)))
                if len(cargs) != len(fpt[1]): raise NotCertifiable("argument count")
                out = [f"(exp {self.expr(a)})" for a in cargs]
            s = self.site; self.site += 1
            return f"(call {s} (free {lt or ft}) {dst} {' '.join(out)})"
        if ref is None: raise NotCertifiable("call to a non-certified function")
        if ref.kind == K.FUNCTION_DECL and (ref.spelling in self.tmpls or ref.spelling in TOVL) and ref.get_num_template_arguments() > 0:
            callee = f"(free {self.tmpl_name(ref)})"
            params = list(ref.get_arguments()); cargs = list(call.get_arguments())
            if len(params) != len(cargs): raise NotCertifiable("argument count")
            out = [f"(name {la[5:-1]})" if (la := self.lam_arg(a)) else self.args([p], [a])[0] for p, a in zip(params, cargs)]   # V24
            s = self.site; self.site += 1
            return f"(call {s} {callee} {dst} {' '.join(out)})"
        if ref.kind == K.FUNCTION_DECL and irname(ref) in self.fns:
            callee = f"(free {irname(ref)})"
            params = self.fns[irname(ref)].get_arguments()
        elif ref.kind == K.CXX_METHOD and struct_of(ref.semantic_parent) in self.structs:
            mref = strip(kids(call)[0])
            if mref.kind != K.MEMBER_REF_EXPR: raise NotCertifiable("method call form")
            base = strip(kids(mref)[0]) if kids(mref) else None
            if base is None or base.kind == K.CXX_THIS_EXPR:
                if self.this is None: raise NotCertifiable("method call form")
                obj = "this"
            else:
                if member_op(mref) != ".": raise NotCertifiable("method call through a pointer")
                obj = self.name(base)
            callee = f"(meth {struct_of(ref.semantic_parent)} {obj} {irname(ref)})"
            params = ref.get_arguments()
        else:
            raise NotCertifiable("call to a non-certified function")
        s = self.site; self.site += 1
        return f"(call {s} {callee} {dst} {' '.join(self.args(params, call.get_arguments()))})"

    def init_of(self, d):
        init = [x for x in kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
        if init and init[-1].kind == K.INIT_LIST_EXPR and len(kids(init[-1])) == 1 \
                and plain_ty(ctype(d.type)) in SCAL or (init and init[-1].kind == K.INIT_LIST_EXPR
                                                                   and plain_ty(ctype(d.type)).endswith("*") and len(kids(init[-1])) == 1):
            return [kids(init[-1])[0]]                               # int x{e}
        return init

    def link_get(self, c):
        """`(get (arrow p f))` / `(get (indexf b i f))` for p->f.get() / b[i].f.get(), else None."""
        c = deep(c)
        if c.kind != K.CALL_EXPR or c.spelling != "get" or list(c.get_arguments()): return None
        mref = strip(kids(c)[0]) if kids(c) else None
        if mref is None or mref.kind != K.MEMBER_REF_EXPR or not kids(mref) or member_op(mref) != ".": return None
        base = strip(kids(mref)[0])
        if not link_ty(plain_ty(ctype(base.type))): return None
        kd, b, path = self.chain(base)
        if kd == "arrow": return f"(get (arrow {b} {path}))"
        if kd == "index":
            obj, idx = b
            return f"(get (indexf {self.name(obj)} {self.expr(idx)} {path}))"
        raise NotCertifiable("link read form")

    def esc_decl(self, d, ty, n, init):
        """V49: `topstack::Escape<T> n(args);`: a T owned by the Scope just outside the
        innermost one (Coq's hn_scope checks that it is, in this body)."""
        toks = ts(d)
        if n not in toks or toks[toks.index(n) + 1: toks.index(n) + 2] != ["("] or toks[-1] != ")":
            raise NotCertifiable("an Escape is declared as `topstack::Escape<T> e(args);` "
                                 "(not copied from another Escape: copy the T* it holds instead, `T* q = e;`)")
        c = strip(init[-1]) if init else None
        while c is not None and c.kind == K.UNEXPOSED_EXPR and kids(c): c = strip(kids(c)[0])
        if c is None or c.kind != K.CALL_EXPR: raise NotCertifiable("an Escape is declared as `topstack::Escape<T> e(args);`")
        args = list(c.get_arguments())
        if not args and c.referenced is None: args = kids(c)            # in a template
        if any(is_esc_any(a.type) for a in args):
            raise NotCertifiable("an Escape is not copied into another Escape: copy the T* it holds instead, `T* q = e;`")
        vs = self.arg_values(args)
        if not vs: raise NotCertifiable("topstack::Escape<T> e(args) takes the object's initial value")
        if not self.scopes:
            raise NotCertifiable("topstack::Escape<T> needs a topstack::Scope open: its object belongs to the "
                                 "Scope just outside the innermost one")
        # V59: under this function's only Scope, the object belongs to the caller's innermost
        # Scope at the call ($up; Coq's ue_file puts the body in the caller there)
        own = self.scopes[-2] if len(self.scopes) >= 2 else "$up"
        return f"(escnew {elem(ty[:-1])} {n} {own} {' '.join(vs)})"

    def ptr_decl(self, et, n, init, i, stmts, out):
        """T* n = ...; returns how many extra statements it used."""
        src = strip(init[-1]) if init else None
        if not init or self.is_null(init[-1]): out.append(f"(ptrnull {et} {n})"); return 0
        g = self.link_get(src)
        if g: out.append(f"(ptrload {et} decl {n} {g})"); return 0
        rhs = "".join(ts(init[-1]))
        if src.kind == K.UNARY_OPERATOR and rhs.startswith("&"):
            sub = strip(kids(src)[0])
            if sub.kind == K.CALL_EXPR and sub.spelling == "operator[]":
                obj, idx = index_parts(sub)
                out.append(f"(ptraddr {et} {n} {self.name(obj)} {self.expr(idx)})"); return 0
            kd, b, path = self.chain(sub)
            if kd == "name": out.append(f"(ptrlocal {et} {n} {b})"); return 0              # V23: &x, a local
            if kd == "arrow": out.append(f"(ptrfield {et} {n} {b} {path})"); return 0
            if kd == "index":
                obj, idx = b
                out.append(f"(ptraddrf {et} {n} {self.name(obj)} {self.expr(idx)} {path})"); return 0
            raise NotCertifiable("address form")
        if self.is_call(src):
            out.append(self.call(src, f"(ptr {et} {n})")); return 0
        if deep(src).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and "(" not in rhs:
            kd, b, path = self.chain(deep(src))
            if kd == "name": out.append(f"(ptrcopy {et} {n} {b})")
            elif kd == "arrow": out.append(f"(ptrload {et} decl {n} (arrow {b} {path}))")
            else:
                obj, idx = b
                out.append(f"(ptrload {et} decl {n} (indexf {self.name(obj)} {self.expr(idx)} {path}))")
            return 0
        if rhs.startswith("topstack::heap_new<"):                     # V27: no null test follows
            # V63: in a function or method that opens no Scope, the object is the caller's
            # innermost Scope's ($up; Coq's ue_file puts the body in the caller there). A root,
            # constructor or destructor has no caller in the certified code: still refused.
            if not self.scopes and self.kind in ("root", "ctor", "dtor"):
                raise NotCertifiable("topstack::heap_new without an open Scope")
            own = self.scopes[-1] if self.scopes else "$up"
            c = strip(init[-1])
            while c.kind == K.UNEXPOSED_EXPR and kids(c): c = strip(kids(c)[0])
            args = list(c.get_arguments())
            if not args and c.kind == K.CALL_EXPR and c.referenced is None:   # V30: heap_new<T>(e) in a template
                args = kids(c)[1:]
            vs = self.arg_values(args)
            if not vs: raise NotCertifiable("topstack::heap_new takes the object's initial value")
            out.append(f"(heapnew {et} {n} {own} {' '.join(vs)})"); return 0
        o, vs = self.alloc(init[-1])
        if i + 1 >= len(stmts) or stmts[i + 1].kind != K.IF_STMT:
            raise NotCertifiable("an allocation is followed by `if (!p) return;`")
        out.append(f"({'poolmake' if o in self.pools else 'ptrmake'} {et} {n} {o} {' '.join(vs)})")
        return 1          # the following `if (!p) return;` is part of the item

    def safe_access(self, c):
        """V22: `*s` (s a SafePtr), `*o[i]` (o a pool of Tracked) or `o[i]` (o a pool of
        scalars): ('sderef', s) or ('pat', 'star'|'plain', o, i-sexp); else None."""
        c = strip(c)
        if c.kind == K.CALL_EXPR and c.spelling == "operator[]":
            obj, idx = index_parts(c)
            if strip(obj).kind == K.DECL_REF_EXPR and strip(obj).spelling in self.pools \
                    and strip(obj).spelling not in self.tpools:
                return ("pat", "plain", strip(obj).spelling, self.expr(idx))
            return None
        if c.kind != K.CALL_EXPR or c.spelling != "operator*": return None
        args = [x for x in kids(c) if not (strip(x).kind == K.DECL_REF_EXPR and strip(x).spelling == "operator*")]
        if len(args) != 1: return None
        a = strip(args[0])
        if deep(a).kind == K.DECL_REF_EXPR and deep(a).spelling in self.safes:
            return ("sderef", deep(a).spelling)
        if a.kind == K.CALL_EXPR and a.spelling == "operator[]":
            obj, idx = index_parts(a)
            if strip(obj).kind == K.DECL_REF_EXPR and strip(obj).spelling in self.tpools:
                return ("pat", "star", strip(obj).spelling, self.expr(idx))
        return None

    def make_index_call(self, c):
        """V22: `o.make_index(args)` on a pool: (o, values), else None."""
        c = deep(c)
        if c.kind != K.CALL_EXPR or c.spelling != "make_index": return None
        mref = strip(kids(c)[0])
        if mref.kind != K.MEMBER_REF_EXPR or not kids(mref): return None
        obj = strip(kids(mref)[0])
        if obj.kind != K.DECL_REF_EXPR or obj.spelling not in self.pools: return None
        return obj.spelling, self.arg_values(c.get_arguments())

    def map_call(self, c):
        """V65: `o.f(args)` on a HashMap variable o: (o, f, args), else None."""
        if c is None: return None
        c = deep(c)
        if c.kind != K.CALL_EXPR or not kids(c): return None
        mref = strip(kids(c)[0])
        if mref.kind != K.MEMBER_REF_EXPR or not kids(mref): return None
        obj = strip(kids(mref)[0])
        if obj.kind != K.DECL_REF_EXPR or obj.referenced is None: return None
        if map_kv(plain_ty(ctype(obj.type)).rstrip("&")) is None: return None
        return self.name(obj), c.spelling, list(c.get_arguments()), map_kv(plain_ty(ctype(obj.type)).rstrip("&"))

    def slot_call(self, c):
        """V68: `s.f(args)` on a SlotArray s (a variable, a parameter or a field): (s, f, args), else None."""
        if c is None: return None
        c = deep(c)
        if c.kind != K.CALL_EXPR or not kids(c): return None
        mref = strip(kids(c)[0])
        if mref.kind != K.MEMBER_REF_EXPR or not kids(mref): return None
        obj = strip(kids(mref)[0])
        if obj.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or slots_t(plain_ty(ctype(obj.type))) is None: return None
        meth = c.spelling or mref.spelling
        if not meth:                                      # a template's pattern: `s.f(...)`, not looked up yet
            end = obj.extent.end.offset
            tk = [x.spelling for x in mref.get_tokens() if x.extent.start.offset >= end]
            meth = tk[-1] if tk else ""
        return self.name(obj), meth, list(c.get_arguments())

    def slot_read(self, c):
        """V68: a SlotArray read inside an expression, else None."""
        fld = None
        c = strip(c)
        if c.kind == K.MEMBER_REF_EXPR and kids(c) and member_op(c) == ".":
            fld = c.spelling or ts(c)[-1]; c = kids(c)[0]
        elif c.kind != K.CALL_EXPR: return None
        sc = self.slot_call(c)
        if sc is None or sc[1] == "size" or (fld is not None and sc[1] != "get"): return None
        o, f, a = sc
        s = self.site; self.site += 1
        if fld is not None and len(a) == 1: return f"(xcall {s} $getf (var {o}) {self.expr(a[0])} (var {fld}))"
        if f in ("has", "get", "mark") and len(a) == 1: return f"(xcall {s} ${f} (var {o}) {self.expr(a[0])})"
        if f == "count" and not a: return f"(xcall {s} $count (var {o}))"
        raise NotCertifiable(f"{SLOT_FORMS} (`{f}` here)")

    def slot_item(self, cc):
        """V68: a statement `s.f(args);` on a SlotArray, else None."""
        sc = self.slot_call(cc)
        if sc is None: return None
        o, f, a = sc
        s = self.site; self.site += 1
        ix = lambda: self.expr(a[0])
        if f == "truncate" and len(a) == 1: return f"(slotop {s} trunc {o} {self.expr(a[0])})"
        if f == "clear" and not a: return f"(slotop {s} clear {o})"
        if f == "erase" and len(a) == 1: return f"(slotop {s} erase {o} {ix()})"
        if f == "set_mark" and len(a) == 2: return f"(slotop {s} mark {o} {ix()} {self.expr(a[1])})"
        if f == "emplace" and len(a) == 1: return f"(slotop {s} emplace {o} {ix()})"
        if f == "emplace" and len(a) == 2:
            return f"(slotop {s} emplace {o} {ix()} {' '.join(self.arg_values(a[1:]))})"
        if f == "emplace": raise NotCertifiable("a SlotArray's emplace takes the index and one value: `s.emplace(i, T{...});`")
        if f == "resize": raise NotCertifiable("a resize can fail, so its result is checked: `if (!s.resize(n)) return ...;`")
        raise NotCertifiable(f"{SLOT_FORMS} (`{f}` here)")

    def slot_compound(self, lhs):
        if (st := self.slot_target(lhs)) is not None:
            g = f"{st[0]}.get(i)" + (f".{st[2]}" if st[2] else "")
            raise NotCertifiable(f"a SlotArray's item is changed as `{g} = {g} + 1;` (not with ++, -- or op=)")

    def slot_target(self, lhs):
        """V68: (s, index, field or None) for `s.get(i)` or `s.get(i).f` written to, else None."""
        lhs = strip(lhs); fld = None
        if lhs.kind == K.MEMBER_REF_EXPR and kids(lhs) and member_op(lhs) == ".":
            fld = lhs.spelling or ts(lhs)[-1]; lhs = strip(kids(lhs)[0])
        if lhs.kind != K.CALL_EXPR: return None
        sc = self.slot_call(lhs)
        if sc is None or sc[1] != "get" or len(sc[2]) != 1: return None
        return sc[0], self.expr(sc[2][0]), fld

    def lvalue(self, lhs_s):
        """(read, write) for an assignment target: its current value, and a function
        from a new value to the item."""
        if (st := self.slot_target(lhs_s)) is not None:                      # V68: s.get(i) = v;  s.get(i).f = v;
            o, i, f = st; n = self.site; self.site += 3
            rd = f"(xcall {n + 1} $get (var {o}) {i})" if f is None else f"(xcall {n + 1} $getf (var {o}) {i} (var {f}))"
            return rd, lambda v: f"(slotop {n} {'set' if f is None else f'(setf {f})'} {o} {i} {v})"
        if lhs_s.kind == K.UNARY_OPERATOR and ts(lhs_s)[0] == "*":
            p = self.name(kids(lhs_s)[0])
            return f"(deref {p})", lambda v: f"(store {p} {v})"
        if (eo := esc_obj(strip(lhs_s), star=True)) is not None:              # V49: *e = v
            p = self.name(eo)
            return f"(deref {p})", lambda v: f"(store {p} {v})"
        sa = self.safe_access(lhs_s)                                        # V22
        if sa is not None and sa[0] == "sderef":
            return f"(sderef {sa[1]})", lambda v: f"(sstore {sa[1]} {v})"
        if sa is not None:
            return f"(pat {sa[1]} {sa[2]} {sa[3]})", lambda v: f"(pwrite {sa[1]} {sa[2]} {sa[3]} {v})"
        if lhs_s.kind == K.CALL_EXPR and lhs_s.spelling == "operator[]":
            obj, idx = index_parts(lhs_s); o = self.name(obj); i = self.expr(idx)
            return f"(index {o} {i})", lambda v: f"(write {o} {i} {v})"
        if lhs_s.kind == K.ARRAY_SUBSCRIPT_EXPR and len(kids(lhs_s)) == 2:          # V24: a fixed array
            o = self.name(kids(lhs_s)[0]); i = self.expr(kids(lhs_s)[1])
            return f"(index {o} {i})", lambda v: f"(write {o} {i} {v})"
        kd, b, path = self.chain(lhs_s)
        if kd == "arrow": return f"(arrow {b} {path})", lambda v: f"(arrowset {b} {path} {v})"
        if kd == "index":
            obj, idx = b; o = self.name(obj); i = self.expr(idx)
            return f"(indexf {o} {i} {path})", lambda v: f"(writef {o} {i} {path} {v})"
        return f"(var {b})", lambda v: f"(set {b} {v})"

    def statement(self, c, i, stmts):
        """The items for statement c, and how many following statements it used."""
        t = "".join(ts(c))
        if c.kind == K.RETURN_STMT:
            k, ex = self.kind, kids(c)
            if k == "root":                              # a root's return stops the certified run
                if not re.fullmatch(RET, t): raise NotCertifiable("return value")
                return ["(ret (null))" if self.stops else "(fail)"], 0
            if k == "helper":                            # false: failure; true: an early success (V14)
                if t.rstrip(";") == "returnfalse": return ["(fail)"], 0
                if t.rstrip(";") == "returntrue": return ["(ret (null))"], 0
                raise NotCertifiable("a bool success helper returns true or false")
            if k in ("void", "ctor", "dtor"):
                if ex: raise NotCertifiable("return value")
                return ["(ret (null))"], 0
            if not ex: raise NotCertifiable("a value function returns a value")
            if k.startswith("(ptr"):
                if (pf := self.ptr_field(deep(ex[0]))): return [f"(ret (exp (arrow {pf[0]} {pf[1]})))"], 0   # V53
                if deep(ex[0]).kind == K.CALL_EXPR: return [f"(ret (exp {self.expr(ex[0])}))"], 0   # V57: return g(...);
                return ["(ret (null))" if self.is_null(ex[0]) else f"(ret (name {self.name(deep(ex[0]))}))"], 0
            if k.startswith("(obj"):
                return [f"(ret (name {self.name(obj_src(ex[0]))}))"], 0
            return [f"(ret (exp {self.expr(ex[0])}))"], 0
        if is_abort(c):                                  # V76: in a root or a bool helper, ordinary code (an island)
            if self.kind == "helper" or self.kind == "root" and not self.stops: raise NotCertifiable("here a failure is `return;` (or `return false;`)")
            return ["(fail)"], 0
        if c.kind in (K.BREAK_STMT, K.CONTINUE_STMT):
            return ["(break)" if c.kind == K.BREAK_STMT else "(continue)"], 0
        if c.kind == K.NULL_STMT:
            return [], 0
        if c.kind == K.COMPOUND_STMT:
            raise NotCertifiable("a nested block")
        if c.kind == K.DECL_STMT:
            ds = kids(c)
            if len(ds) != 1 or ds[0].kind != K.VAR_DECL: raise NotCertifiable("one declaration per statement")
            d = ds[0]; ty = plain_ty(ctype(d.type, esc=is_esc_ty(d.type))); n = d.spelling
            init = self.init_of(d); out = []; extra = 0
            if is_esc_ty(d.type):                                     # V49: topstack::Escape<T> e(args);
                out.append(self.esc_decl(d, ty, n, init))
                self.names.add(n)
                return out, 0
            mk = deep(init[-1]) if init else None
            if mk is not None and mk.kind == K.CALL_EXPR and mk.spelling == "mark" and kids(mk) \
                    and kids(strip(kids(mk)[0])) and strip(kids(strip(kids(mk)[0]))[0]).spelling in self.recbufs:   # V21
                o = strip(kids(strip(kids(mk)[0]))[0]).spelling                                         # V22
                return [f"(recmark {o} {n} ({' '.join(self.recbufs[o])}))"], 0
            mc = self.map_call(mk)                                                                       # V65
            if mc is not None and mc[1] != "size":
                o, meth, args, kv = mc
                if meth == "get_or" and ty in SCAL and SCAL[ty] != kv[1]:
                    raise NotCertifiable(f"`{n} = {o}.get_or(...)`: the variable has the map's value type ({kv[1]})")
                if meth == "get_or" and len(args) == 2 and ty in SCAL:
                    s_ = self.site; self.site += 1; self.names.add(n)
                    return [f"(mapget {s_} {SCAL[ty]} {n} {o} {self.expr(args[0])} {self.expr(args[1])})"], 0
                if meth == "contains" and len(args) == 1 and ty == "bool":
                    s_ = self.site; self.site += 1; self.names.add(n)
                    return [f"(maphas {s_} {n} {o} {self.expr(args[0])})"], 0
                raise NotCertifiable(f"a HashMap is used through `if (!m.put(k, v)) return ...;`, `V x = m.get_or(k, d);`, "
                                     f"`bool x = m.contains(k);`, `m.remove(k);`, `m.size()` and `m.clear();` "
                                     f"(not {meth}: an index or a visit order is outside the subset)")
            if slots_t(ty) is not None:                                                                   # V68
                if ty.endswith("&"): raise NotCertifiable("a reference to a SlotArray: use the SlotArray itself")
                self.names.add(n)
                return [f"(slots {elem(slots_t(ty))} {n})"], 0
            if map_kv(ty) is not None:                                                                    # V65
                kv = map_kv(ty); self.names.add(n)
                return [f"(map {kv[0]} {kv[1]} {n})"], 0
            lam = next((x for x in d.walk_preorder() if x.kind == K.LAMBDA_EXPR), None)
            src = deep(init[-1]) if init else None
            if lam is not None and is_lambda_type(d.type) and init and deep(init[-1]).kind == K.LAMBDA_EXPR:     # V21
                out.append(self.lambda_sexp(n, lam))
            elif is_lambda_type(d.type) and src is not None and src.kind == K.DECL_REF_EXPR and src.spelling in self.lams:
                # V23: a copy of a lambda (or closure) that is not mutable: the same function
                # on the same captured values, so another name for it
                if src.spelling in self.mut_lams: raise NotCertifiable("a copy of a mutable lambda (it has its own state)")
                self.lams[n] = self.lams[src.spelling]
                out.append(f"(alias mut auto {n} {src.spelling})")
            elif is_lambda_type(d.type) and init and deep(init[-1]).kind == K.CALL_EXPR \
                    and deep(init[-1]).referenced is not None and deep(init[-1]).referenced.spelling in self.factories:
                call = deep(init[-1]); g = call.referenced.spelling
                fl = [x for x in self.factories[g].walk_preorder() if x.kind == K.LAMBDA_EXPR]
                self.lams[n] = [x for x in kids(fl[0]) if x.kind == K.PARM_DECL] if fl else []
                out.append(f"(clos {n} {g} {' '.join(self.expr(a) for a in call.get_arguments())})")
            elif FNPTR.fullmatch(ty):                                                                         # V21
                m = FNPTR.fullmatch(ty)
                rt = m[1]; pts = [x for x in m[3].split(",") if x]
                if rt != "void" and rt not in SCAL or any(x not in SCAL for x in pts):
                    raise NotCertifiable("a function pointer of scalars")
                rk = "void" if rt == "void" else f"(val {SCAL[rt]})"
                if not init: raise NotCertifiable("a function pointer is initialized")
                self.fps[n] = (rk, [SCAL[x] for x in pts])
                cands = self.fp_cands.get(n, [])
                out.append(f"(fnptr {'const' if m[2] else 'mut'} {n} {rk} (pts {' '.join(SCAL[x] for x in pts)}) "
                           f"(cands {' '.join(cands)}) {self.fp_init(n, init[-1])})")
            elif ty.startswith("topstack::GrowBuf<") and init and "std::move" in "".join(ts(d)):         # V21
                src = [x for x in init[-1].walk_preorder() if x.kind == K.DECL_REF_EXPR and x.spelling != "move"]
                if len(src) != 1: raise NotCertifiable("GrowBuf<T> d = std::move(s);")
                out.append(f"(move {elem(ty[18:-1])} {n} {self.name(src[0])})")
            elif ty == SV:                                                                                    # V43
                if not init: raise NotCertifiable("a std::string_view is initialized with a string literal")
                kd, v = sv_src(init[-1])
                if kd != "str": raise NotCertifiable("a std::string_view local is initialized with a string literal "
                                                     "(a copy of another view is outside the subset)")
                out.append(f"(view {n} {self.strlit(init[-1])[5:-1]})")
            elif ty in (SV + "&", "const" + SV + "&"):
                raise NotCertifiable("a std::string_view is held by value, not by reference")
            elif ty.endswith("&") and init:                                                                   # V21
                if (sc := self.slot_call(init[-1])) is not None:                                      # V68
                    raise NotCertifiable(f"a reference to a SlotArray's item: read it (`T x = {sc[0]}.get(i);`) or write it "
                                         f"(`{sc[0]}.get(i) = v;`, `{sc[0]}.get(i).f = v;`) through get")
                base = ty[:-1]; cst = base.startswith("const")
                if cst: base = base[5:]
                if base in SCAL: t = SCAL[base]
                elif base in self.structs: t = base
                else: raise NotCertifiable(f"a reference to {base}")
                out.append(f"(alias {'const' if cst else 'mut'} {t} {n} {self.name(deep(init[-1]))})")
            elif ty == "topstack::Scope": out.append(f"(scope {n})"); self.scopes.append(n)
            elif ty == "topstack::Scratch": out.append(f"(scratch {n})")
            elif ty.startswith("topstack::GrowBuf<"):
                out.append(f"(buf {elem(ty[18:-1])} {n})")
            elif ty.startswith("topstack::SlotPool<topstack::Tracked<"):       # V22
                t = elem(ty[len("topstack::SlotPool<topstack::Tracked<"):-2])
                out.append(f"(tpool {t} {n})"); self.pools.add(n); self.tpools.add(n); self.pool_t[n] = t
            elif ty.startswith("topstack::SlotPool<"):                         # V15
                out.append(f"(pool {elem(ty[19:-1])} {n})"); self.pools.add(n); self.pool_t[n] = elem(ty[19:-1])
            elif ty.startswith("topstack::SafePtr<"):                          # V22
                t = elem(ty[len("topstack::SafePtr<"):-1])
                ix = [x for x in init[-1].walk_preorder() if x.kind == K.CALL_EXPR and x.spelling == "operator[]"] if init else []
                if len(ix) != 1: raise NotCertifiable("a SafePtr is made from a pool's slot: `topstack::SafePtr<T> s(pool[i]);`")
                obj, idx = index_parts(ix[0])
                if strip(obj).kind != K.DECL_REF_EXPR or strip(obj).spelling not in self.tpools:
                    raise NotCertifiable("a SafePtr is made from a slot of a pool of topstack::Tracked<T>")
                o = strip(obj).spelling
                out.append(f"(safe {t} {n} {o} {self.expr(idx)})"); self.safes[n] = o
            elif init and self.make_index_call(init[-1]) is not None:          # V22
                o, vs = self.make_index_call(init[-1])
                if i + 1 >= len(stmts) or stmts[i + 1].kind != K.IF_STMT:
                    raise NotCertifiable("make_index is followed by `if (x == static_cast<std::size_t>(-1)) return;`")
                out.append(f"(poolidx {self.pool_t[o]} {n} {o} {' '.join(vs)})"); extra = 1
            elif ty.startswith("topstack::RecordBuf<"):                        # V15
                ks = ty[len("topstack::RecordBuf<"):-1].split(",")
                if not all(re.fullmatch(r"[A-Za-z_]\w*", k) for k in ks): raise NotCertifiable("RecordBuf kinds")
                out.append(f"(recbuf {n} {' '.join(ks)})"); self.recbufs[n] = ks
            elif (am := re.fullmatch(r"(\w+)\[(\d+)\]", ty)) and am[1] in SCAL:                 # V24: T a[N] = {...};
                il = [x for x in init if x.kind == K.INIT_LIST_EXPR]
                if len(il) != 1: raise NotCertifiable("a fixed array is initialized with a brace list (`= {}` for zeros)")
                es = [x for x in kids(il[0]) if x.kind != K.UNEXPOSED_EXPR or kids(x)]
                if any(self.is_call(e) for e in es): raise NotCertifiable("a fixed array's initial values call nothing")
                if not 0 < int(am[2]) <= 4096 or len(es) > int(am[2]): raise NotCertifiable("a fixed array has 1 to 4096 elements")
                st = SCAL[am[1]]
                out.append(f"(arr {st} {n} {am[2]} {' '.join(self.cond(e) if st == 'bool' else self.expr(e) for e in es)})")
            elif re.fullmatch(r"constchar\[\d+\]", ty):
                lit = [x for x in init if x.kind == K.STRING_LITERAL]
                if len(lit) != 1: raise NotCertifiable("a char array is initialized with a string literal")
                tok = ts(lit[0])
                if len(tok) != 1 or not re.fullmatch(r'"[^"\\]*"', tok[0]): raise NotCertifiable("string literal form")
                out.append(f"(lit {n} {' '.join(str(ord(ch)) for ch in tok[0][1:-1])})")
            elif ty.startswith("topstack::Caught<"):                           # V36: auto r = catch_from<E>(g, ...);
                cf = deep(init[-1]) if init else None
                ref = cf.referenced if cf is not None and cf.kind == K.CALL_EXPR else None
                if ref is None or ref.spelling != "catch_from" or ref.semantic_parent is None \
                        or ref.semantic_parent.spelling != "topstack":
                    raise NotCertifiable("a topstack::Caught comes from `auto r = topstack::catch_from<E>(f, args...);`")
                et = ty[len("topstack::Caught<"):-1].rsplit(",", 1)[-1]
                if et not in SCAL or SCAL[et] in ("f32", "f64"):
                    raise NotCertifiable("catch_from<E>: the error is an integer or a bool")
                ca = list(cf.get_arguments())
                g0 = deep(ca[0]) if ca else None
                if g0 is None or g0.kind != K.DECL_REF_EXPR or g0.referenced is None \
                        or g0.referenced.kind != K.FUNCTION_DECL or irname(g0.referenced) not in self.fns:
                    raise NotCertifiable("catch_from calls a certified function by its name (not a lambda)")
                g = irname(g0.referenced); gps = list(self.fns[g].get_arguments())
                if len(gps) != len(ca) - 1: raise NotCertifiable("argument count")
                s = self.site; self.site += 1
                out.append(f"(catch {s} {SCAL[et]} {n} {g} {' '.join(self.args(gps, ca[1:]))})")
            elif ty in SCAL:
                st = SCAL[ty]
                if not init:                                        # V25: T x; assigned before any read
                    self.names.add(n)
                    return [f"(var {st} {n} (var $uninit))"], 0
                if self.is_call(sdeep(init[-1]) if st == "str" else init[-1]):
                    out.append(self.call(sdeep(init[-1]) if st == "str" else init[-1], f"(var {st} {n})"))
                else: out.append(f"(var {st} {n} {self.cond(init[-1]) if st == 'bool' else self.expr(init[-1])})")
            elif ty.endswith("*"):
                extra = self.ptr_decl(elem(ty[:-1]), n, init, i, stmts, out)
            elif ty in LAM_SINSTS and init and is_copy(init[-1]):
                # V44: S<decltype(f)> y = x;  a copy of such an object, its captures (its state) too
                self.structs.add(ty); self.objects.add(ty)
                out.append(f"(objcopy {ty} {n} {self.name(obj_src(init[-1]))})")
            elif ty in LAM_SINSTS:
                # V41: S<decltype(f)> x{f}: an object of a struct template that holds the lambda f
                il = init[-1] if init else None
                refs = [x for x in il.walk_preorder() if x.kind == K.DECL_REF_EXPR] if il is not None else []
                h = re.fullmatch(r"\w+<(\w+)\$(\w+)>", ty)
                if il is None or il.kind != K.INIT_LIST_EXPR or len(kids(il)) != 1 or len(refs) != 1 or h is None \
                        or refs[0].spelling != h[2] or h[1] != self.owner or refs[0].spelling not in self.lams:
                    raise NotCertifiable("an object of a struct template for a lambda is made as S<decltype(f)> x{f}: the lambda field comes first and the braces hold only the lambda")
                # V42: a mutable lambda too; its copies are the object's own state
                if not all(c.startswith("((val ") for c in self.lam_caps.get(h[2], [])):
                    raise NotCertifiable("a lambda held by a struct template captures only numbers, by copy")
                self.structs.add(ty); self.objects.add(ty)
                out.append(f"(local {ty} {n} (name {h[2]}))")
            elif ty in self.structs and init and init[-1].kind == K.INIT_LIST_EXPR:
                # V14: S x{a, b}: the fields from the braces
                out.append(f"(local {ty} {n}{''.join(' (exp ' + self.expr(e) + ')' for e in kids(init[-1]))})")
            elif ty in self.structs and init and self.is_call(init[-1]):
                out.append(self.call(init[-1], f"(obj {ty} {n})"))                 # V14: S x = f(...);
            elif ty in self.structs and init and is_copy(init[-1]):
                out.append(f"(objcopy {ty} {n} {self.name(obj_src(init[-1]))})")    # V14: S x = y;
            elif ty in self.structs:
                ctor = [x for x in init if x.kind == K.CALL_EXPR]
                args = []
                if ctor and list(ctor[0].get_arguments()):
                    ref = ctor[0].referenced
                    if ref is None or ref.kind != K.CONSTRUCTOR: raise NotCertifiable("constructor call")
                    args = self.args(ref.get_arguments(), ctor[0].get_arguments())
                out.append(f"(local {ty} {n}{''.join(' ' + a for a in args)})")
            elif init and any("(lambda at " in (d.type.spelling or "") for d in init[-1].walk_preorder()):    # V45
                raise NotCertifiable(f"a lambda stored in a field of the plain struct {ty} (hold it in a struct template, "
                                     "`template <class F> struct S { F f; }`, or store a static function with &f)")
            else: raise NotCertifiable(f"declaration of type {ty}")
            self.names.add(n)
            return out, extra
        if c.kind == K.IF_STMT:
            ks = kids(c)
            cond = strip(ks[0])
            inner = strip(kids(cond)[0]) if cond.kind == K.UNARY_OPERATOR and ts(cond)[:1] == ["!"] and kids(cond) else None
            ret_only = len(ks) == 2 and is_ret(ks[1])
            if ret_only:
                m = re.fullmatch(r"!\(std::cin>>([\w.]+)\)", "".join(ts(cond)))
                if m:
                    return [f"(read {self.bname(m[1])})"], 0
                if cond.kind == K.CALL_EXPR and re.fullmatch(r"__builtin_(add|sub|mul)_overflow", cond.spelling or ""):
                    args = list(cond.get_arguments())
                    if len(args) != 3: raise NotCertifiable("overflow builtin arity")
                    dst = strip(args[2])
                    return [f"(arith {cond.spelling[10:13]} {self.name(kids(dst)[0])} {self.expr(args[0])} {self.expr(args[1])})"], 0
                if cond.kind == K.BINARY_OPERATOR and self.binop(cond) == "<=" and strip(kids(cond)[1]).kind == K.INTEGER_LITERAL \
                        and ts(strip(kids(cond)[1])) == ["0"] and i + 1 < len(stmts):
                    d = self.div_next(stmts[i + 1], self.name(kids(cond)[0]))
                    if d is not None: return [d], 1
                if inner is not None and inner.kind == K.CALL_EXPR and inner.spelling == "push" and not own_method(inner):
                    o, vs = self.alloc(inner); return [f"(push {o} {' '.join(vs)})"], 0
                sc = self.slot_call(inner) if inner is not None else None                      # V68
                if sc is not None and sc[1] == "resize" and len(sc[2]) == 1:
                    s_ = self.site; self.site += 1
                    return [f"(slotop {s_} resize {sc[0]} {self.expr(sc[2][0])})"], 0
                mc = self.map_call(inner) if inner is not None else None                       # V65
                if mc is not None and mc[1] == "put" and len(mc[2]) == 2:
                    s_ = self.site; self.site += 1
                    return [f"(mapput {s_} {mc[0]} {self.expr(mc[2][0])} {self.expr(mc[2][1])})"], 0
                if inner is not None and self.is_call(inner) and not self.is_pred(inner):
                    return [self.call(inner, "bool")], 0
            then = self.block(body_of(ks[1]))
            other = self.block(body_of(ks[2])) if len(ks) > 2 else []
            return [f"(if {self.cond(ks[0])} ({' '.join(then)}) ({' '.join(other)}))"], 0
        if c.kind == K.FOR_STMT:
            ks = kids(c)
            if len(ks) != 4 or ks[0].kind != K.DECL_STMT: raise NotCertifiable("for form")
            k = kids(ks[0])[0].spelling
            cnd = strip(ks[1])
            if cnd.kind != K.BINARY_OPERATOR or self.binop(cnd) != "<": raise NotCertifiable("for condition")
            bound = strip(kids(cnd)[1])
            inc = "".join(ts(ks[2]))
            if inc not in (k + "++", "++" + k, k + "+=1", k + "=" + k + "+1"): raise NotCertifiable("for increment")
            post = "post" if inc.endswith("++") and not inc.startswith("++") else "pre"
            b = self.expr(bound)
            self.names.add(k)
            # V25: a loop from a literal s >= 1 is the loop from 0 that skips k < s (the printer
            # prints that form as the loop from s)
            vd = kids(ks[0])[0]; ini = [x for x in kids(vd) if x.kind != K.TYPE_REF]
            s0 = 0
            skip = ""
            if len(ini) == 1 and strip(ini[0]).kind == K.INTEGER_LITERAL:
                s0 = int(self.num(strip(ini[0]), "")[len("(num "):-1]) if self.num(strip(ini[0]), "").startswith("(num ") else 0
                skip = f"(if (lt (var {k}) (num {s0})) ((continue) (continue)) ()) " if s0 >= 1 else ""
            elif len(ini) == 1:
                # V33: a loop from a variable y, or y + 1: the checker accepts it when it knows
                # 0 <= start (an enclosing loop's index, or y > 0 / y >= 0 tested around it)
                st = strip(ini[0])
                if st.kind == K.DECL_REF_EXPR or (st.kind == K.BINARY_OPERATOR and self.binop(st) == "+"):
                    skip = f"(if (lt (var {k}) {self.expr(st)}) ((continue) (continue)) ()) "
                else:
                    raise NotCertifiable("a counting loop starts from a literal, a variable or a variable + 1")
            return [f"(for {k} {b} {post} ({skip}{' '.join(self.block(body_of(ks[3])))}))"], 0
        if c.kind == K.CXX_FOR_RANGE_STMT:                                     # V21
            ks = kids(c)
            v = next((x for x in ks if x.kind == K.VAR_DECL), None)
            if v is None or len(ks) < 3: raise NotCertifiable("range for form")
            vt = ctype(v.type)
            cref = vt.endswith("&")
            if cref:
                if not vt.startswith("const"): raise NotCertifiable("a range for takes elements by value or by const reference")
                vt = vt[5:-1]
            vt = plain_ty(vt)
            if vt not in SCAL: raise NotCertifiable("a range for over scalars")
            rng = [x for x in ks if x is not v and x is not ks[-1] and x.kind != K.TYPE_REF]
            if len(rng) != 1: raise NotCertifiable("range for form")
            o = self.name(deep(rng[0]))
            self.names.add(v.spelling)
            return [f"(range {SCAL[vt]} {'cref' if cref else 'val'} {v.spelling} {o} ({' '.join(self.block(body_of(ks[-1])))}))"], 0
        if c.kind == K.WHILE_STMT:
            ks = kids(c)
            return [f"(while {self.cond(ks[0])} ({' '.join(self.block(body_of(ks[-1])))}))"], 0
        cc = strip(c)
        if (si := self.str_item(cc)) is not None: return [si], 0                                       # V69
        oc = deep(c)
        if oc.kind == K.CALL_EXPR and oc.spelling == "operator=" and oc.referenced is not None \
                and oc.referenced.kind == K.CXX_METHOD and struct_of(oc.referenced.semantic_parent) in self.structs:
            # V14: a = b;  or  a = f(...);  for a struct copied memberwise
            ks = kids(oc); st = struct_of(oc.referenced.semantic_parent)
            lhs = self.name(strip(ks[0])); rhs = deep(ks[-1])
            if self.is_call(rhs): return [self.call(rhs, f"(objset {st} {lhs})")], 0
            return [f"(objset {st} {lhs} {self.name(obj_src(rhs))})"], 0
        if cc.kind == K.BINARY_OPERATOR and self.binop(cc) == "=" and FNPTR.fullmatch(plain_ty(ctype(kids(cc)[0].type))):
            # V23: a function pointer field or parameter set to &g (or c ? &g : &h), or copied
            lhs = self.name(kids(cc)[0]); rhs = deep(kids(cc)[1])
            if rhs.kind == K.CONDITIONAL_OPERATOR or "&" in ts(rhs)[:1] or (
                    rhs.kind == K.DECL_REF_EXPR and rhs.referenced is not None and rhs.referenced.kind == K.FUNCTION_DECL):
                return [f"(fnset {lhs} {self.fp_init(lhs, kids(cc)[1])})"], 0
            return [f"(set {lhs} {self.fp_value(kids(cc)[1])})"], 0
        if cc.kind == K.BINARY_OPERATOR and self.binop(cc) == "=":
            lhs, rhs = kids(cc)
            lhs_s = strip(lhs)
            lt = plain_ty(ctype(lhs_s.type))
            if lt.endswith("*") and lhs_s.kind not in (K.UNARY_OPERATOR,) and not (lhs_s.kind == K.CALL_EXPR):
                kd, b, path = self.chain(lhs_s)
                if kd == "arrow": return [f"(arrowset {b} {path} {self.ptrval(rhs)})"], 0
                if kd == "index":
                    obj, idx = b
                    return [f"(writef {self.name(obj)} {self.expr(idx)} {path} {self.ptrval(rhs)})"], 0
                et = elem(lt[:-1])
                g = self.link_get(rhs)
                if g: return [f"(ptrload {et} set {b} {g})"], 0
                if self.is_call(rhs): return [self.call(rhs, f"(ptrset {et} {b})")], 0
                r = deep(rhs)
                if self.is_null(rhs): return [f"(ptrsetnull {et} {b})"], 0
                if r.kind == K.UNARY_OPERATOR and "".join(ts(r)).startswith("&"):          # V23
                    sk, sb, _ = self.chain(strip(kids(r)[0]))
                    if kd == "name" and sk == "name":                                   # V38: p = &y;
                        return [f"(ptrre {b} {sb})"], 0
                    raise NotCertifiable("a pointer to a local is re-pointed only as `p = &y;`, y a local")
                rk, rb, rpath = self.chain(r)
                if rk == "name": return [f"(ptrset {et} {b} {rb})"], 0
                if rk == "arrow": return [f"(ptrload {et} set {b} (arrow {rb} {rpath}))"], 0
                obj, idx = rb
                return [f"(ptrload {et} set {b} (indexf {self.name(obj)} {self.expr(idx)} {rpath}))"], 0
            if lhs_s.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and self.is_call(rhs):
                kd, b, _ = self.chain(lhs_s)
                if kd == "name": return [self.call(rhs, f"(set {b})")], 0
            _, write = self.lvalue(lhs_s)
            return [write(self.expr(rhs))], 0
        if cc.kind == K.COMPOUND_ASSIGNMENT_OPERATOR:                      # x op= e
            op = self.binop(cc)[:-1]
            if op not in OPS: raise NotCertifiable(f"operator {op}=")
            lhs, rhs = kids(cc)
            self.slot_compound(strip(lhs))
            read, write = self.lvalue(strip(lhs))
            return [write(f"({OPS[op]} {read} {self.expr(rhs)})")], 0
        if cc.kind == K.UNARY_OPERATOR and ("++" in ts(cc)[:1] + ts(cc)[-1:] or "--" in ts(cc)[:1] + ts(cc)[-1:]):
            op = "add" if "++" in ts(cc)[:1] + ts(cc)[-1:] else "sub"
            self.slot_compound(strip(kids(cc)[0]))
            read, write = self.lvalue(strip(kids(cc)[0]))
            return [write(f"({op} {read} (num 1))")], 0
        if cc.kind == K.CALL_EXPR and cc.spelling == "operator=":            # p->link = q;
            a = list(cc.get_arguments())
            if len(a) != 2 or not link_ty(plain_ty(ctype(strip(a[0]).type))): raise NotCertifiable("assignment form")
            kd, b, path = self.chain(strip(a[0]))
            if kd == "arrow": return [f"(arrowset {b} {path} {self.ptrval(a[1])})"], 0
            if kd == "index":
                obj, idx = b
                return [f"(writef {self.name(obj)} {self.expr(idx)} {path} {self.ptrval(a[1])})"], 0
            raise NotCertifiable("link assignment form")
        if cc.kind == K.CALL_EXPR and cc.spelling in ("truncate", "clear") and kids(strip(kids(cc)[0])) \
                and strip(kids(strip(kids(cc)[0]))[0]).kind == K.DECL_REF_EXPR \
                and strip(kids(strip(kids(cc)[0]))[0]).spelling in self.recbufs:          # V21: RecordBuf
            o = strip(kids(strip(kids(cc)[0]))[0]).spelling; ks = self.recbufs[o]
            if cc.spelling == "clear": return [f"(recclear {o} ({' '.join(ks)}))"], 0
            a = list(cc.get_arguments())
            if len(a) != 1 or deep(a[0]).kind != K.DECL_REF_EXPR: raise NotCertifiable("truncate(m) with a mark variable")
            return [f"(rectrunc {o} {deep(a[0]).spelling} ({' '.join(ks)}))"], 0
        if cc.kind == K.CALL_EXPR and cc.spelling in ("push", "for_each", "edit", "read_at") and kids(strip(kids(cc)[0])) \
                and strip(kids(strip(kids(cc)[0]))[0]).kind == K.DECL_REF_EXPR \
                and strip(kids(strip(kids(cc)[0]))[0]).spelling in self.recbufs:          # V15: RecordBuf
            return [self.recbuf_call(cc)], 0
        if cc.kind == K.CALL_EXPR and cc.spelling in ("free", "free_index") and not own_method(cc):        # V15: SlotPool
            mref = strip(kids(cc)[0])
            if not kids(mref) or self.name(kids(mref)[0]) not in self.pools: raise NotCertifiable("free form")
            o = self.name(kids(mref)[0]); a = list(cc.get_arguments())
            if len(a) != 1: raise NotCertifiable("free form")
            if cc.spelling == "free":
                q = deep(a[0])
                if q.kind != K.DECL_REF_EXPR: raise NotCertifiable("pool.free(p) takes a pointer variable")
                return [f"(free {o} (name {self.name(q)}))"], 0
            return [f"(free {o} (exp {self.expr(a[0])}))"], 0
        if cc.kind == K.CALL_EXPR and cc.spelling == "set" and kids(cc) and kids(strip(kids(cc)[0])) \
                and ctype(strip(kids(strip(kids(cc)[0]))[0]).type).startswith("topstack::Array<"):     # V24: a.set(i, v)
            obj = self.name(kids(strip(kids(cc)[0]))[0]); a = list(cc.get_arguments())
            if len(a) != 2: raise NotCertifiable("Array set form")
            return [f"(write {obj} {self.expr(a[0])} {self.expr(a[1])})"], 0
        si = self.slot_item(cc)                                                   # V68
        if si is not None: return [si], 0
        mc = self.map_call(cc)                                                    # V65
        if mc is not None and mc[1] == "remove" and len(mc[2]) == 1:
            s_ = self.site; self.site += 1
            return [f"(mapdel {s_} {mc[0]} {self.expr(mc[2][0])})"], 0
        if mc is not None and mc[1] != "clear":
            raise NotCertifiable(f"a HashMap is used through `if (!m.put(k, v)) return ...;`, `V x = m.get_or(k, d);`, "
                                 f"`bool x = m.contains(k);`, `m.remove(k);`, `m.size()` and `m.clear();` "
                                 f"(a put is checked: it can fail; {mc[1]} here)")
        if cc.kind == K.CALL_EXPR and cc.spelling in ("truncate", "clear") and not own_method(cc):
            mref = strip(kids(cc)[0])
            if not kids(mref): raise NotCertifiable("truncate/clear form")
            obj = self.name(kids(mref)[0])
            return [f"(trunc {obj} {self.expr(list(cc.get_arguments())[-1])})" if cc.spelling == "truncate" else f"(clear {obj})"], 0
        fr = cc.referenced if cc.kind == K.CALL_EXPR else None
        if fr is not None and fr.spelling == "fail" and fr.semantic_parent is not None \
                and fr.semantic_parent.spelling == "topstack":                    # V36: topstack::fail(e);
            a = list(cc.get_arguments()); ps = list(fr.get_arguments())
            if len(a) != 1 or len(ps) != 1: raise NotCertifiable("topstack::fail(e) takes one error")
            pt = plain_ty(ctype(ps[0].type))
            if pt not in SCAL or SCAL[pt] in ("f32", "f64"):
                raise NotCertifiable("topstack::fail(e): the error is an integer or a bool")
            s = self.site; self.site += 1
            return [f"(throw {s} {SCAL[pt]} {self.cond(a[0]) if SCAL[pt] == 'bool' else self.expr(a[0])})"], 0
        hd = re.fullmatch(r"topstack::heap_delete\((\w+)\);?", t)               # V30
        if hd:
            ref = [x for x in cc.walk_preorder() if x.kind == K.DECL_REF_EXPR and x.spelling == hd[1]]
            if not ref or ref[0].referenced is None or ref[0].referenced.kind not in (K.VAR_DECL, K.PARM_DECL):
                raise NotCertifiable("topstack::heap_delete takes a pointer variable or parameter")
            return [f"(heapdel {self.name(ref[0])})"], 0
        if self.is_call(cc):
            return [self.call(cc, "none")], 0
        if TPARAMS and cc.kind == K.CALL_EXPR and cc.referenced is None:
            raise NotCertifiable("a template's body calls something that depends on its type parameters "
                                 "(a member of a T-typed value, or an overloaded function): outside the subset")
        if cc.kind == K.CALL_EXPR and cc.spelling in ("push", "make") and not own_method(cc):
            raise NotCertifiable(f"`{t[:60]}`: an allocation can fail, so its result is checked: "
                                 "`if (!b.push(...)) return;` or `T* p = make...; if (!p) return;`")
        raise NotCertifiable(f"statement {cc.kind.name}: {t[:60]}")

    def islandable(self, c):
        """Could c be ordinary code (an island)? The comparison checks it properly."""
        for x in c.walk_preorder():
            if topstack_node(x, self.include): return False
            if x.kind in (K.RETURN_STMT,): return False
            if x.kind == K.DECL_REF_EXPR and x.spelling in self.names and x.referenced is not None \
                    and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and (plain_ty(ctype(x.type)) not in SCAL
                                                                         or plain_ty(ctype(x.type)) == STR              # V69
                                                                         or plain_ty(ctype(x.type)).rstrip("&") in DEP_ARGS):
                return False
            if x.kind == K.MEMBER_REF_EXPR and self.this is not None and (not kids(x) or strip(kids(x)[0]).kind == K.CXX_THIS_EXPR):
                return False
            if x.kind == K.TYPE_REF and record_name(x) in self.objects:
                return False
            if x.kind == K.CALL_EXPR and x.referenced is not None and irname(x.referenced) in self.fns:
                return False
            if x.kind == K.OVERLOADED_DECL_REF and (x.spelling in TMPLS or x.spelling in TOVL):   # V39 (V48)
                return False
        return True

    def island(self, run):
        k = self.island_ids[0]; self.island_ids[0] += 1
        decls = [v.spelling for st in run if st.kind == K.DECL_STMT for v in kids(st)
                 if v.kind == K.VAR_DECL and ctype(v.type) == "int"]
        outs = []
        for st in run:
            for x in st.walk_preorder():
                tgt = None
                if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and kids(x):
                    try:
                        if x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or self.binop(x) == "=": tgt = strip(kids(x)[0])
                    except NotCertifiable:
                        pass
                elif x.kind == K.UNARY_OPERATOR and kids(x) and ({"++", "--"} & set(ts(x)[:1] + ts(x)[-1:])):
                    tgt = strip(kids(x)[0])
                if tgt is not None and tgt.kind == K.DECL_REF_EXPR and tgt.spelling in self.names \
                        and tgt.spelling not in decls and tgt.spelling not in outs:
                    outs.append(tgt.spelling)
        self.names |= set(decls)
        self.islands.append((k, run[0].extent.start.offset, run[-1].extent.end.offset))
        return f"(island {k} (decls {' '.join(decls)}) (outs {' '.join(outs)}))"

    @staticmethod
    def tag(c, item):
        """(@ LINE item): the statement's line, for explanations (ignored by the checker)."""
        return f"(@ {c.location.line} {item})"

    def block(self, stmts, top=False):
        out = []; i = 0; nscopes = len(self.scopes); run = []
        while i < len(stmts):
            c = stmts[i]
            try:
                items, extra = self.statement(c, i, stmts)
            except (NotCertifiable, IndexError, AttributeError) as ex:
                if not self.islandable(c):
                    if not str(ex).startswith("line "):
                        raise NotCertifiable(f"line {c.location.line}: {ex}") from None
                    raise
                run.append(c); i += 1
                if c.kind == K.DECL_STMT:          # its int variables are usable from here on
                    self.names |= {v.spelling for v in kids(c) if v.kind == K.VAR_DECL and ctype(v.type) == "int"}
                continue
            if run: out.append(self.tag(run[0], self.island(run))); run = []
            out += [self.tag(c, x) for x in items]
            i += 1 + extra
        if run: out.append(self.tag(run[0], self.island(run)))
        self.scopes[nscopes:] = []
        return out

    def div_next(self, c, b):
        """`x = a / b;` (or %) right after `if (b <= 0) return;`."""
        cc = strip(c)
        if cc.kind != K.BINARY_OPERATOR or self.binop(cc) != "=": return None
        lhs, rhs = kids(cc); r = strip(rhs)
        if r.kind != K.BINARY_OPERATOR or self.binop(r) not in ("/", "%"): return None
        a, d = kids(r)
        try:
            if self.name(d) != b: return None
            return f"(divck {'div' if self.binop(r) == '/' else 'rem'} {self.name(lhs)} {self.expr(a)} {self.name(d)})"
        except NotCertifiable:
            return None

    def bname(self, text):
        """The canonical name of a name written as text in a method (field f is this.f)."""
        if self.this is not None and "." not in text and text in self.fields_of_this and text not in self.names:
            return "this." + text
        return text

def fnptr_sig(t: str):
    """V23: a function pointer type R(*)(T1,...) of scalars: (rk, [pts]) in S-expression form, else None."""
    m = FNPTR.fullmatch(t)
    if not m: return None
    rt = m[1]; pts = [x for x in m[3].split(",") if x]
    if rt != "void" and rt not in SCAL or any(x not in SCAL for x in pts):
        raise NotCertifiable("a function pointer of scalars")
    return ("void" if rt == "void" else f"(val {SCAL[rt]})", [SCAL[x] for x in pts])

def param_sexp(p) -> str:
    t = plain_ty(ctype(p.type)); n = p.spelling
    if t in SCAL: return f"(val {SCAL[t]} {n})"
    if (sg := fnptr_sig(t)) is not None:                                    # V23
        return f"(fnp {sg[0]} (pts {' '.join(sg[1])}) {n})"
    if t == "const" + STR + "&": raise NotCertifiable("a Str is passed by value (8 bytes, the same string), or as `topstack::Str&` to be set")     # V69
    if t.endswith("&") and t[:-1] in SCAL: return f"(ref {SCAL[t[:-1]]} {n})"
    if t == SV: return f"(view {n})"                                         # V43
    if t in (SV + "&", "const" + SV + "&"): raise NotCertifiable("a std::string_view is passed by value, not by reference")
    if t.startswith("topstack::GrowBuf<") and t.endswith(">&"): return f"(buf {elem(t[18:-2])} {n})"
    if t.endswith("&") and slots_t(t) is not None: return f"(slots {elem(slots_t(t))} {n})"      # V68
    if t.startswith("topstack::HashMap<") and t.endswith(">&"):              # V65: a HashMap by reference
        kv = map_kv(t[:-1])
        if kv: return f"(map {kv[0]} {kv[1]} {n})"
    if t.startswith("topstack::SlotPool<") and t.endswith(">&"):               # V26: a pool by reference
        if t.startswith("topstack::SlotPool<topstack::Tracked<"): raise NotCertifiable("a SlotPool of Tracked values passed to a function")
        return f"(pool {elem(t[19:-2])} {n})"
    if t.endswith("*"): return f"(ptr {elem(t[:-1])} {n})"
    if t.endswith("&") and is_sname(t[:-1]): return f"(struct {t[:-1]} {n})"
    if is_sname(t): return f"(objv {t} {n})"          # V14: a struct by value
    raise NotCertifiable(f"parameter type {t}")

PREDS: set = set()
TMPLS: dict = {}        # V21: certified function templates, by name
DFLT: dict = {}         # V25: a defaulted argument of a call -> its parameter's default expression
LEAFSELF: dict = {}     # V26: struct -> for each leaf, whether it is a {this} link
FIELDDFLT: dict = {}    # V50: plain struct -> for each field, its default if a literal scalar, else None

def is_literal(c):
    """V50: a number, character or bool literal, possibly negated (AST comparison E23 checks it too)."""
    c = strip(c)
    while c.kind == K.UNEXPOSED_EXPR and len(kids(c)) == 1: c = strip(kids(c)[0])
    if c.kind == K.UNARY_OPERATOR and ts(c)[:1] == ["-"] and kids(c):
        c = strip(kids(c)[0])
        return c.kind in (K.INTEGER_LITERAL, K.FLOATING_LITERAL)
    return c.kind in (K.INTEGER_LITERAL, K.FLOATING_LITERAL, K.CHARACTER_LITERAL, K.CXX_BOOL_LITERAL_EXPR)
FACTORIES: dict = {}    # V21: certified closure factories, by name
INSTS: dict = {}        # V21: template name -> {instantiation key tuple: True}

def dep_tcall(c, tparams: dict):
    """V39: in a function template's body, a call `g(a, ...)` of another certified function
    template g whose arguments depend on the caller's type parameters (clang leaves it
    unresolved until an instance is made). g's arguments, as C++ deduces them for the forms
    accepted here: each type parameter P of g is the type of the argument passed to g's first
    parameter declared `P` or `P&`, and that argument is a variable or parameter whose type is
    one of the caller's type parameters (or a reference to one) or a number type. Returns
    (g, [caller type parameter name, or (type t) for a number type t]), or None when the call
    is not of this kind. (Untrusted: the comparison checks the deduction, astcmp E22.)"""
    if not tparams: return None
    c = deep(c)
    if c.kind != K.CALL_EXPR or c.referenced is not None or not kids(c): return None
    f = deep(kids(c)[0])
    if f.kind not in (K.DECL_REF_EXPR, K.OVERLOADED_DECL_REF): return None
    g = f.spelling or (f.referenced.spelling if f.referenced is not None and f.referenced.kind == K.OVERLOADED_DECL_REF else "")
    args = list(c.get_arguments()) if c.get_arguments() is not None else []
    if not args: args = [x for x in kids(c)][1:]
    if g in TOVL:                                                           # V48: the overload taking that many
        if len(args) not in TOVL[g]: raise NotCertifiable(f"no overload of the template {g} takes {len(args)} arguments")
        g = TOVL[g][len(args)]
    if g not in TMPLS: return None
    tc = TMPLS[g]
    tps = [k for k in kids(tc) if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)]
    prms = [k for k in kids(tc) if k.kind == K.PARM_DECL]
    if len(args) != len(prms): raise NotCertifiable(f"a call of the template {g} inside a template passes every argument")
    out = []
    if "<" in ts(f):                                                        # V40
        out = written_targs(g, ts(f), tps, tparams)
        if len(out) == len(tps): return g, out
    for tp in tps[len(out):]:                                               # V44: after a written prefix
        if tp.kind != K.TEMPLATE_TYPE_PARAMETER:
            raise NotCertifiable(f"a call of the template {g} inside a template: only type parameters are deduced")
        at = [i for i, q in enumerate(prms) if q.type.spelling.replace(" ", "") in (tp.spelling, tp.spelling + "&")]
        if not at: raise NotCertifiable(f"a call of the template {g} inside a template: each type parameter is a parameter's type, `P` or `P&`")
        a = deep(args[at[0]])
        if a.kind != K.DECL_REF_EXPR or a.referenced is None or a.referenced.kind not in (K.PARM_DECL, K.VAR_DECL):
            raise NotCertifiable(f"a call of the template {g} inside a template passes a variable or parameter for each type parameter")
        t = plain_ty(ctype(a.type)).rstrip("&")
        if t in tparams.values(): out.append(t)
        elif t.replace(" ", "") in SCAL and t not in tparams.values(): out.append(f"(type {SCAL[t.replace(' ', '')]})")
        else: raise NotCertifiable(f"a call of the template {g} inside a template: an argument's type is a type parameter or a number type")
    return g, out

def written_targs(g: str, toks: list, tps: list, tparams: dict) -> list:
    """V40: `g<A, B>(...)` inside a template: the written arguments, one for each of g's
    template parameters (none left to deduction). A type argument is one of the caller's type
    parameters or a number type; a value argument is an integer literal or one of the caller's
    value parameters. (Untrusted: astcmp E23 compares the written arguments with the canonical
    text's, and the checker checks the instance's body and every argument's type.)"""
    i = toks.index("<")
    if toks[:i] != [g.split("@")[0]] or toks[-1] != ">":                  # V48: g@k is written g
        raise NotCertifiable(f"a call of the template {g} inside a template writes its arguments as `{g}<...>(...)`")
    parts, cur = [], []
    for t in toks[i + 1:-1]:
        if t in ("<", ">", "(", ")", "::"): raise NotCertifiable(f"a call of the template {g} inside a template: a written template argument is a type parameter, a number type or a literal")
        if t == ",": parts.append(cur); cur = []
        else: cur.append(t)
    parts.append(cur)
    if len(parts) > len(tps): raise NotCertifiable(f"a call of the template {g} inside a template writes too many template arguments")
    tps = tps[:len(parts)]                                         # V44: the rest are deduced (dep_tcall)
    vparams = [k.spelling for k in kids(TMPLS_CALLER[0]) if k.kind == K.TEMPLATE_NON_TYPE_PARAMETER] if TMPLS_CALLER else []
    out = []
    for tp, w in zip(tps, parts):
        txt = " ".join(w)
        if txt == "unsigned": txt = "unsigned int"
        if tp.kind == K.TEMPLATE_TYPE_PARAMETER:
            if txt in tparams.values(): out.append(txt)
            elif txt.replace(" ", "") in SCAL and txt not in tparams.values(): out.append(f"(type {SCAL[txt.replace(' ', '')]})")
            elif re.fullmatch(r"\w+", txt) and txt in STRUCT_CURSORS: out.append(f"(type {txt})")
            else: raise NotCertifiable(f"a call of the template {g} inside a template: a written type argument is one of the template's type parameters, a number type or a struct of the file")
        else:
            if len(w) == 1 and re.fullmatch(r"[0-9]+", w[0]): out.append(f"(val {int(w[0])})")
            elif len(w) == 1 and w[0] in vparams: out.append(w[0])
            elif len(w) == 3 and w[0] in vparams and w[1] in ("+", "-", "*") and re.fullmatch(r"[0-9]+", w[2]) \
                    and int(w[2]) < 2**31:                                                  # V44: P + k
                pk = [k for k in kids(TMPLS_CALLER[0]) if k.kind == K.TEMPLATE_NON_TYPE_PARAMETER and k.spelling == w[0]]
                if not pk or plain_ty(ctype(pk[0].type)) not in ("int", "char", "long", "longlong", "signedchar",
                                                                   "unsignedchar", "short", "unsignedshort"):
                    raise NotCertifiable(f"a call of the template {g} inside a template: in a written value argument "
                                         f"`{' '.join(w)}`, {w[0]} has a signed type (an unsigned one wraps around)")
                out.append(f"{w[0]} {w[1]} {int(w[2])}")
            else: raise NotCertifiable(f"a call of the template {g} inside a template: a written value argument is an integer literal, "
                                       "one of the template's value parameters, or such a parameter plus, minus or times a literal (`M + 1`)")
    return out

TMPLS_CALLER: list = []    # V40: the template whose body is being read, for written value arguments

def dep_tname(g: str, out: list) -> str:
    """V39: the IR name of the instance a dependent template call names (in the pattern)."""
    txt = [CTY.get(a[6:-1], a[6:-1]) if a.startswith("(type ") else a[5:-1] if a.startswith("(val ") else a for a in out]
    return (g + "<" + ", ".join(txt) + ">").replace(" ", "~")
GLOBAL_NAMES: set = set()   # V21: certified globals

def fn_key(f) -> str:
    """A free function's name, or S::m for a method."""
    return f"{f.semantic_parent.spelling}::{irname(f)}" if f.kind == K.CXX_METHOD else irname(f)      # V37

def bool_predicates(cert, cert_structs) -> set:
    """The bool functions whose result is a value (V14). The others are success helpers: they return true, or false where
    they fail, and every call tests that and stops the way its own function does (V76): `return;` in a root (or
    `std::abort();`, see root_stops), `return false;` in a success helper, `std::abort();` in any other function."""
    fns = list(cert) + [m for sd in cert_structs for m in kids(sd) if m.kind == K.CXX_METHOD]
    bools = {fn_key(f) for f in fns if f.result_type.get_canonical().spelling == "bool"}
    owners = list(cert) + [m for sd in cert_structs for m in kids(sd)]
    called = {fn_key(x.referenced) for o in owners for x in o.walk_preorder() if x.kind == K.CALL_EXPR
              and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD)}
    preds, calls = set(), []                       # calls: (the function called, the one it is in, how that call is tested)
    for o in owners:
        k = fn_key(o) if o.kind in (K.FUNCTION_DECL, K.CXX_METHOD) else ""
        root = o.kind == K.FUNCTION_DECL and k not in called and o.result_type.get_canonical().spelling == "void"
        stop = root and root_stops(o)
        tested = {}
        for x in o.walk_preorder():
            if x.kind == K.IF_STMT:
                ks = kids(x); cond = strip(ks[0]) if ks else None
                if cond is not None and cond.kind == K.UNARY_OPERATOR and ts(cond)[:1] == ["!"]:
                    inner = deep(kids(cond)[0])
                    body = body_of(ks[1]) if len(ks) > 1 else []
                    if inner.kind == K.CALL_EXPR and len(body) == 1 and len(ks) == 2:
                        t = "abort" if is_abort(body[0]) else "".join(ts(body[0])).rstrip(";") if body[0].kind == K.RETURN_STMT else None
                        tested[(inner.extent.start.line, inner.extent.start.column)] = t
            if x.kind == K.CALL_EXPR and x.referenced is not None \
                    and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and fn_key(x.referenced) in bools:
                t = tested.get((x.extent.start.line, x.extent.start.column))
                if root: ok = t == ("abort" if stop else "return")
                elif k in bools: ok = None
                else: ok = t == "abort"
                calls.append((fn_key(x.referenced), k, t, ok))
            if k in bools and (is_abort(x) or x.kind == K.RETURN_STMT and "".join(ts(x)).rstrip(";") not in ("returntrue", "returnfalse")):
                preds.add(k)
    while True:                                    # in a bool function it depends on which of the two that is
        more = {g for g, k, t, ok in calls if not (ok if ok is not None else t == ("abort" if k in preds else "returnfalse"))} - preds
        if not more: return preds
        preds |= more

def ret_kind(rt: str, called_void: bool, pred: bool = False) -> str:
    rt = re.sub(r"\bstruct ", "", rt).replace("(anonymous namespace)::", "").replace(" ", "")      # V91: as ctype does
    if rt == "void": return "void" if called_void else "root"
    if rt == "bool": return "(val bool)" if pred else "helper"
    if rt in ("int", "char"): return rt
    if rt in SCAL: return f"(val {SCAL[rt]})"
    if rt.endswith("*"): return f"(ptr {elem(rt[:-1])})"
    if re.fullmatch(r"[A-Za-z_]\w*", rt): return f"(obj {rt})"              # V14: a struct by value
    raise NotCertifiable(f"return type {rt}")

def body_sexp(fn, kind, ctx, this=None, fields=()):
    body = [x for x in kids(fn) if x.kind == K.COMPOUND_STMT]
    if len(body) != 1: raise NotCertifiable("function body")
    stmts = kids(body[0])
    p = Parser(ctx["fns"], kind, ctx["structs"], this, fields, ctx["include"], ctx["islands"], ctx["island_ids"], ctx["objects"])
    p.names |= {a.spelling for a in kids(fn) if a.kind == K.PARM_DECL} | GLOBAL_NAMES
    for a in kids(fn):                                                     # V26: pool parameters
        if a.kind == K.PARM_DECL and (pt := plain_ty(ctype(a.type))).startswith("topstack::SlotPool<") and pt.endswith(">&"):
            p.pools.add(a.spelling); p.pool_t[a.spelling] = elem(pt[19:-2])
    if fn.kind == K.FUNCTION_DECL and not TPARAMS: p.owner = irname(fn)          # V24
    p.names |= {a.spelling for a in kids(fn) if a.kind == K.TEMPLATE_NON_TYPE_PARAMETER}
    if fn.semantic_parent is not None and fn.semantic_parent.kind == K.CLASS_TEMPLATE:          # V24
        p.names |= {a.spelling for a in kids(fn.semantic_parent) if a.kind == K.TEMPLATE_NON_TYPE_PARAMETER}
    for a in kids(fn):                                                     # V23: function pointer parameters
        if a.kind == K.PARM_DECL and (sg := fnptr_sig(plain_ty(ctype(a.type)))) is not None:
            p.fps[a.spelling] = sg
    # V21: the functions each function pointer of this body is ever set to
    def fnames(x):
        out = [y.referenced for y in x.walk_preorder() if y.kind == K.DECL_REF_EXPR and y.referenced is not None
               and y.referenced.kind == K.FUNCTION_DECL]
        for g in out:                                                          # V35
            if irname(g) != g.spelling:
                raise NotCertifiable(f"line {x.location.line}: a function pointer to {g.spelling}(), which is overloaded")
        return [g.spelling for g in out]
    for x in fn.walk_preorder():
        if x.kind == K.VAR_DECL and FNPTR.fullmatch(ctype(x.type)):
            p.fp_cands.setdefault(x.spelling, [])
            for g in fnames(x):
                if g not in p.fp_cands[x.spelling]: p.fp_cands[x.spelling].append(g)
        if x.kind == K.BINARY_OPERATOR and kids(x) and strip(kids(x)[0]).kind == K.DECL_REF_EXPR \
                and strip(kids(x)[0]).spelling in p.fp_cands:
            for g in fnames(kids(x)[1]):
                if g not in p.fp_cands[strip(kids(x)[0]).spelling]: p.fp_cands[strip(kids(x)[0]).spelling].append(g)
    ret = None
    p.stops = kind == "root" and root_stops(fn)
    if kind in ("root", "void", "ctor", "dtor") and stmts and stmts[-1].kind == K.RETURN_STMT and not kids(stmts[-1]):
        stmts = stmts[:-1]                                            # a trailing `return;`
    if kind == "helper":
        if not stmts or "".join(ts(stmts[-1])).rstrip(";") != "returntrue":
            raise NotCertifiable("a bool function ends with `return true;`")
        stmts = stmts[:-1]
    elif kind in ("int", "char") or kind.startswith("(ptr") or kind.startswith("(val") or kind.startswith("(obj"):
        if not stmts or stmts[-1].kind != K.RETURN_STMT or not kids(stmts[-1]):
            raise NotCertifiable("a value function ends with `return e;`")
        ret = kids(stmts[-1])[0]
        stmt_line = stmts[-1].location.line
        stmts = stmts[:-1]
    items = p.block(stmts, top=True)
    r = " (ret (exp (num 1)))" if p.stops else ""
    if ret is not None:
        if kind.startswith("(ptr"):
            pf = p.ptr_field(deep(ret))                                           # V53: return q->f;
            r = (f" (ret (exp (arrow {pf[0]} {pf[1]})))" if pf else
                 f" (ret (exp {p.expr(ret)}))" if deep(ret).kind == K.CALL_EXPR else  # V57: return g(...);
                 " (ret (null))" if p.is_null(ret) else f" (ret (name {p.name(deep(ret))}))")
        elif kind.startswith("(obj"):
            r = f" (ret (name {p.name(obj_src(ret))}))"
        else:
            r = f" (ret (@ {stmt_line} (exp {p.expr(ret)})))"      # V67: the line, for explanations
    return f"({' '.join(items)})" + r

def esc_scan(c) -> None:
    """V49: refuse topstack::Escape anywhere but where the model has it: a local
    `topstack::Escape<T> e(args);` used as the T* it holds (e->f, *e, e.get(), T* q = e,
    passing e where a T* is taken) or deleted with topstack::heap_delete(e). So not as a
    parameter, a result, a field, a global, a reference, a const object, an argument of
    Escape type (a copy, or a template's deduced T) or inside a lambda that did not declare it."""
    if c.kind in (K.FIELD_DECL, K.VAR_DECL) and c.semantic_parent is not None \
            and c.semantic_parent.kind != K.FUNCTION_DECL and is_esc_any(c.type):
        raise NotCertifiable(ESC_PLACE)
    if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.FUNCTION_TEMPLATE):
        if any(is_esc_any(a.type) for a in c.get_arguments()) or is_esc_any(c.result_type):
            raise NotCertifiable(ESC_PLACE)
    lam_ext = []
    for x in c.walk_preorder():
        if x.kind == K.LAMBDA_EXPR: lam_ext.append(x.extent)
        if x.kind in (K.PARM_DECL, K.FIELD_DECL) and is_esc_any(x.type): raise NotCertifiable(ESC_PLACE)
        if x.kind == K.VAR_DECL and is_esc_any(x.type) and not is_esc_ty(x.type): raise NotCertifiable(ESC_PLACE)
        if x.kind == K.CALL_EXPR and x.spelling not in ("heap_delete", "Escape") \
                and not x.spelling.startswith("operator"):
            if any(is_esc_any(a.type) for a in x.get_arguments()): raise NotCertifiable(ESC_PLACE)
        if x.kind == K.DECL_REF_EXPR and is_esc_any(x.type) and x.referenced is not None:
            d = x.referenced.extent
            for e in lam_ext:
                if e.start.offset <= x.extent.start.offset < e.end.offset \
                        and not (e.start.offset <= d.start.offset < e.end.offset):
                    raise NotCertifiable(ESC_PLACE)

def fn_sexp(fn, ctx) -> str:
    esc_scan(fn)                                                             # V49
    if is_lambda_type(fn.result_type):                                       # V21: a closure factory
        body = [x for x in kids(fn) if x.kind == K.COMPOUND_STMT]
        stmts = kids(body[0]) if body else []
        if len(stmts) != 1 or stmts[0].kind != K.RETURN_STMT or not kids(stmts[0]) \
                or deep(kids(stmts[0])[0]).kind != K.LAMBDA_EXPR:
            raise NotCertifiable("a closure factory is `return [k](...) {...};`")
        params = [param_sexp(p) for p in fn.get_arguments()]
        pr = Parser(ctx["fns"], "void", ctx["structs"], None, (), ctx["include"], ctx["islands"], ctx["island_ids"], ctx["objects"])
        pr.names |= {a.spelling for a in fn.get_arguments()} | GLOBAL_NAMES
        fparams = {a.spelling: plain_ty(ctype(a.type)) for a in fn.get_arguments()}
        lam = pr.lambda_sexp("-", deep(kids(stmts[0])[0]), fparams)
        return f"(fn {fn.spelling} clos (params {' '.join(params)}) ({lam}))"
    kind = ret_kind(fn.result_type.get_canonical().spelling, irname(fn) in ctx["called"], irname(fn) in ctx["preds"])
    params = [param_sexp(p) for p in fn.get_arguments()]
    return f"(fn {irname(fn)} {kind} (params {' '.join(params)}) {body_sexp(fn, kind, ctx)})"

def nested_insts(used_t) -> None:
    """V39: the instances that calls inside templates name: for each instance of a caller,
    the callee's arguments with the caller's in place, until no new instance appears.
    (Untrusted: a missing instance leaves a call of an undefined function, which the checker
    rejects.)"""
    edges = []
    for tn, tc in used_t.items():
        tnames = [k.spelling for k in kids(tc) if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)]
        TPARAMS.clear(); added = []; TMPLS_CALLER[:] = [tc]
        pos = 0
        for k in kids(tc):
            if k.kind == K.TEMPLATE_TYPE_PARAMETER:
                TPARAMS[f"type-parameter-0-{pos}"] = k.spelling; pos += 1
                if k.spelling not in SCAL: SCAL[k.spelling] = k.spelling; added.append(k.spelling)
            elif k.kind == K.TEMPLATE_NON_TYPE_PARAMETER: pos += 1
        try:
            for x in tc.walk_preorder():
                if x.kind != K.CALL_EXPR: continue
                try: d = dep_tcall(x, dict(TPARAMS))
                except NotCertifiable: d = None
                if d: edges.append((tn, tnames, d[0], d[1]))
        finally:
            TPARAMS.clear(); TMPLS_CALLER.clear()
            for a in added: SCAL.pop(a, None)
    grew = True
    while grew:
        grew = False
        for caller, tnames, callee, pat in edges:
            for key in list(INSTS.get(caller, {})):
                def sub1(a):
                    if a in tnames: return key[tnames.index(a)]
                    m = re.fullmatch(r"(\w+) ([-+*]) ([0-9]+)", a)                    # V44: P + k
                    if m and m[1] in tnames and key[tnames.index(m[1])].startswith("(val "):
                        z = int(key[tnames.index(m[1])][5:-1]); k = int(m[3])
                        return f"(val {z + k if m[2] == '+' else z - k if m[2] == '-' else z * k})"
                    return a
                new = tuple(sub1(a) for a in pat)
                if any(not x.startswith("(") for x in new): continue
                if new not in INSTS.setdefault(callee, {}):
                    INSTS[callee][new] = True; grew = True
                    if len(INSTS[callee]) > 256: return          # the checker rejects the calls left without instances

def tmpl_sexp(t, ctx) -> str:
    """V21: (tmpl (tparams (type T) (val int N) ...) FN (insts ARGS...)): the pattern, with a
    type parameter written as its name (a struct name to the reader) and a value parameter
    as a variable."""
    esc_scan(t)                                                              # V49
    params, added = [], []
    TPARAMS.clear(); TMPLS_CALLER[:] = [t]
    try:
        pos = 0
        for k in kids(t):
            if k.kind == K.TEMPLATE_TYPE_PARAMETER:
                if kids(k): raise NotCertifiable("a default template argument")
                params.append(f"(type {k.spelling})"); TPARAMS[f"type-parameter-0-{pos}"] = k.spelling
                if k.spelling not in SCAL: SCAL[k.spelling] = k.spelling; added.append(k.spelling)
                pos += 1
            elif k.kind == K.TEMPLATE_NON_TYPE_PARAMETER:
                tt = plain_ty(ctype(k.type))
                if tt not in SCAL or [x for x in kids(k) if x.kind != K.TYPE_REF]: raise NotCertifiable("a value template parameter of a scalar type")
                params.append(f"(val {SCAL[tt]} {k.spelling})"); pos += 1
        # V23: the structs each type parameter is instantiated with (for x.m() on a T value)
        DEP_ARGS.clear()
        tnames = [k.spelling for k in kids(t) if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)]
        for key in INSTS.get(irname(t), {}):
            for tn, a in zip(tnames, key):
                m = re.fullmatch(r"\(type (\w+)\)", a)
                if m and m[1] in STRUCT_CURSORS: DEP_ARGS.setdefault(tn, []).append(m[1])
        for tn in list(DEP_ARGS):
            if any(re.fullmatch(r"\(type (\w+)\)", key[tnames.index(tn)]) and
                   re.fullmatch(r"\(type (\w+)\)", key[tnames.index(tn)])[1] not in STRUCT_CURSORS
                   for key in INSTS.get(irname(t), {})):
                raise NotCertifiable(f"{tn} stands for both structs and scalar types")
        kind = ret_kind(ctype(t.result_type), True, t.spelling in ctx["preds"])
        if kind == "root": kind = "void"
        ps = [param_sexp(p) for p in kids(t) if p.kind == K.PARM_DECL]
        fn = f"(fn {irname(t)} {kind} (params {' '.join(ps)}) {body_sexp(t, kind, ctx)})"
    finally:
        TPARAMS.clear(); DEP_ARGS.clear(); TMPLS_CALLER.clear()
        for a in added: SCAL.pop(a, None)
    insts = " ".join("(" + " ".join(key) + ")" for key in INSTS.get(irname(t), {}))
    return f"(tmpl (tparams {' '.join(params)}) {fn} (insts {insts}))"

def out_of_line_member(c, tc) -> bool:
    """TRUSTED (V45): c is a definition of a member of the struct template tc outside it, under
    a template header whose parameters are tc's own, in order and by name: `template <class T,
    int N> R S<T, N>::m(...)`. A member specialization (`template <>`) or a partial
    specialization's member is not."""
    if not c.is_definition(): return False
    toks = ts(c)
    own = [k for k in kids(tc) if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)]
    hdr = [k for k in kids(c) if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)]
    if toks[:2] != ["template", "<"] or toks[2:3] == [">"] or len(hdr) != len(own): return False
    if any(h.kind != o.kind or h.spelling != o.spelling for h, o in zip(hdr, own)): return False
    try: i = toks.index("::")
    except ValueError: return False
    want = [tc.spelling, "<"] + sum(([o.spelling, ","] for o in own), [])[:-1] + [">"]
    return toks[i - len(want):i] == want

def stmpl_sexp(t, ctx) -> str:
    """V24: (stmpl (tparams (type T) (val int N) ...) STRUCT (insts ARGS...)): a struct
    template's pattern, a type parameter written as its name and a value one as a variable."""
    esc_scan(t)                                                              # V49
    params, added = [], []
    TPARAMS.clear()
    try:
        pos = 0
        for k in kids(t):
            if k.kind == K.TEMPLATE_TYPE_PARAMETER:
                if kids(k): raise NotCertifiable("a default template argument")
                params.append(f"(type {k.spelling})"); TPARAMS[f"type-parameter-0-{pos}"] = k.spelling
                if k.spelling not in SCAL: SCAL[k.spelling] = k.spelling; added.append(k.spelling)
                pos += 1
            elif k.kind == K.TEMPLATE_NON_TYPE_PARAMETER:
                tt = plain_ty(ctype(k.type))
                if tt not in SCAL or [x for x in kids(k) if x.kind != K.TYPE_REF]: raise NotCertifiable("a value template parameter of a scalar type")
                params.append(f"(val {SCAL[tt]} {k.spelling})"); pos += 1
        body = struct_sexp(t, ctx)
    finally:
        TPARAMS.clear()
        for a in added: SCAL.pop(a, None)
    insts = " ".join("(" + " ".join(key) + ")" for key in SINSTS.get(t.spelling, {}))
    return f"(stmpl (tparams {' '.join(params)}) {body} (insts {insts}))"

def global_sexp(g, written: bool) -> str:
    """V21: (global SPELL const|mut T NAME EXPR)."""
    if is_esc_any(g.type): raise NotCertifiable(ESC_PLACE)                    # V49
    toks = ts(g)
    spell = 1 if toks[:2] == ["static", "const"] else 2 if toks[:1] == ["constexpr"] else 0 if toks[:1] == ["static"] \
        else 3 if toks[:1] == ["const"] else None
    if spell is None: raise NotCertifiable(f"global {g.spelling}: static, static const, const or constexpr")
    t = plain_ty(ctype(g.type))
    if slots_t(t) is not None:                                                # V68
        raise NotCertifiable(f"global {g.spelling}: a SlotArray is a local, a parameter or a field: make it a field of a struct S and declare `static S {g.spelling};`")
    # V23: static topstack::GrowBuf<T> g;  and  static S g;  (default-constructed, no initializer)
    m = re.fullmatch(r"topstack::GrowBuf<(.+)>", t)
    if m or (re.fullmatch(r"[A-Za-z_]\w*", t) and t not in SCAL):
        if spell != 0: raise NotCertifiable(f"global {g.spelling}: a GrowBuf or object global is declared static (not const)")
        name_at = toks.index(g.spelling) if g.spelling in toks else -1
        if name_at < 0 or toks[name_at + 1:] not in ([], [";"]):
            raise NotCertifiable(f"global {g.spelling}: a GrowBuf or object global has no initializer")
        if m: return f"(global 4 mut {elem(m[1])} {g.spelling} (num 0))"
        return f"(global 5 mut {t} {g.spelling} (num 0))"
    if t == STR: raise NotCertifiable(f"global {g.spelling}: a Str is a local, a parameter or a field")      # V69
    if t not in SCAL: raise NotCertifiable(f"global {g.spelling} of a scalar type")
    init = [x for x in kids(g) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
    if len(init) != 1: raise NotCertifiable(f"global {g.spelling} has one initializer")
    e = Parser({}, 'void').expr(init[0])
    # V105: the checker puts the value in place of a constant only when it is a literal integer, bool or char. Any other one (`const double pi = 3.14;`) is
    # said to be changeable, which promises less: nothing is known about its value.
    return f"(global {spell} {'mut' if written or not re.match(r'[(](?:num|numt|true|false|chr)[ )]', e) else 'const'} {SCAL[t]} {g.spelling} {e})"

def global_written(gname: str, owners) -> bool:
    """Does certified code write a global, take its address, or bind a reference to it?
    (Untrusted: a global wrongly called unwritten is replaced by its value, and a write to
    it then names an undeclared variable, which the checker rejects.)"""
    def is_g(x):
        x = strip(x)
        return x.kind == K.DECL_REF_EXPR and x.spelling == gname
    for o in owners:
        for x in o.walk_preorder():
            ks = kids(x)
            if x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and ks and is_g(ks[0]): return True
            if x.kind == K.BINARY_OPERATOR and ks and is_g(ks[0]):
                toks = ts(x); n = len(ts(ks[0]))
                if n < len(toks) and toks[n] == "=": return True
            if x.kind == K.UNARY_OPERATOR and ks and is_g(ks[0]) and ({"++", "--", "&"} & set(ts(x)[:1] + ts(x)[-1:])):
                return True
            if x.kind == K.VAR_DECL and ctype(x.type).endswith("&") and any(is_g(y) for y in kids(x)):
                return True
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD):
                for prm, a in zip(x.referenced.get_arguments(), x.get_arguments()):
                    if ctype(prm.type).endswith("&") and is_g(a): return True
    return False

def inherited_fields(sd) -> list:
    """V26: the field names a struct inherits, its bases' first."""
    out = []
    for b in kids(sd):
        if b.kind == K.CXX_BASE_SPECIFIER and (bd := b.type.get_declaration()) is not None:
            out += inherited_fields(bd) + [f.spelling for f in kids(bd) if f.kind == K.FIELD_DECL]
    return out

def struct_sexp(sd, ctx) -> str:
    esc_scan(sd)                                                             # V49
    fields, ctor, dtor, methods = [], None, None, []
    names = [f.spelling for f in kids(sd) if f.kind == K.FIELD_DECL]
    bases = [b for b in kids(sd) if b.kind == K.CXX_BASE_SPECIFIER]       # V26: single inheritance
    if bases:
        if len(bases) != 1: raise NotCertifiable("one base struct (single inheritance)")
        bt = plain_ty(ctype(bases[0].type)); btoks = ts(bases[0])
        if "virtual" in btoks or "private" in btoks or "protected" in btoks:
            raise NotCertifiable("a public, non-virtual base")
        if bt not in ctx["structs"]: raise NotCertifiable(f"a base struct of the certified code ({bt})")
        fields.append(f"(base {bt})")
        names = inherited_fields(sd) + names
    fdl = []                                                                # V50: each field's literal default, or None
    for f in kids(sd):
        if f.kind == K.FIELD_DECL and len(fdl) != sum(1 for x in fields if not x.startswith("(base ")):
            fdl += [None] * (sum(1 for x in fields if not x.startswith("(base ")) - len(fdl))   # a field that was not a scalar
        if sd.kind == K.CLASS_TEMPLATE and f.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and not f.is_definition():
            d = f.get_definition()                                                   # V45: defined outside
            if d is not None and d != f and out_of_line_member(d, sd): f = d
        if f.kind == K.CXX_BASE_SPECIFIER: continue
        if f.kind in (K.CXX_METHOD, K.DESTRUCTOR) and f.is_virtual_method():
            raise NotCertifiable("a virtual function")
        if f.kind == K.FIELD_DECL:
            t = ctype(f.type)
            init = [x for x in kids(f) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if (am := re.fullmatch(r"(\w+)\[(\d+)\]", t)) and am[1] in SCAL:              # V34: T f[N] = {...};
                il = [x for x in init if x.kind == K.INIT_LIST_EXPR]
                if len(il) != 1: raise NotCertifiable("a fixed array field is initialized with a brace list (`= {}` for zeros)")
                es = [x for x in kids(il[0]) if x.kind != K.UNEXPOSED_EXPR or kids(x)]
                if not 0 < int(am[2]) <= 4096 or len(es) > int(am[2]): raise NotCertifiable("a fixed array field has 1 to 4096 elements")
                p0 = Parser({}, 'void'); st = SCAL[am[1]]
                fields.append(f"(arrfield {st} {f.spelling} {am[2]} {' '.join(p0.cond(e) if st == 'bool' else p0.expr(e) for e in es)})")
                continue
            if init and init[-1].kind == K.INIT_LIST_EXPR and len(kids(init[-1])) == 1: init = [kids(init[-1])[0]]
            if t in TPARAMS.values() and init and init[-1].kind == K.INIT_LIST_EXPR and not kids(init[-1]) \
                    and ts(f)[-2:] == ["{", "}"]:                                   # V44: T f{}; zero or a struct's own
                fields.append(f"(scalar {t} {f.spelling} (var $vinit))")
            elif t in SCAL and t in TPARAMS.values() and not init:                  # V39: T f; holds a struct T
                fields.append(f"(struct {t} {f.spelling})")
            elif t == STR:                                                          # V69
                if any(str_ref(x) != "Str" or list(x.get_arguments()) for x in init if x.kind == K.CALL_EXPR) or "=" in ts(f) or "{" in ts(f):
                    raise NotCertifiable("a Str field has no initializer (it starts empty)")
                fields.append(f"(scalar str {f.spelling} (numt str 0))"); fdl.append("(numt str 0)"); continue
            elif t in SCAL:
                if not init: raise NotCertifiable("a scalar field needs an initializer")
                fields.append(f"(scalar {SCAL[t]} {f.spelling} {Parser({}, 'void').expr(init[-1])})")
                fdl.append(fields[-1][len(f"(scalar {SCAL[t]} {f.spelling} "):-1] if is_literal(init[-1]) else None)
                continue
            elif t.endswith("*"): fields.append(f"(ptr {elem(t[:-1])} {f.spelling})")
            elif (sg := fnptr_sig(t)) is not None:                                  # V23
                g = deep(init[-1]) if init else None
                if g is not None and g.kind == K.UNARY_OPERATOR and ts(g)[:1] == ["&"]: g = deep(kids(g)[0])
                if g is None or g.kind != K.DECL_REF_EXPR or g.referenced is None or g.referenced.kind != K.FUNCTION_DECL \
                        or (ctx["fns"] and g.referenced.spelling not in ctx["fns"]):     # (no fns: the fits() probe)
                    raise NotCertifiable("a function pointer field is initialized to &f, f a function of the file")
                fields.append(f"(fnfield {sg[0]} (pts {' '.join(sg[1])}) {f.spelling} {g.referenced.spelling})")
            elif link_ty(t):
                w, o, tt = link_ty(t)
                slf = ""
                if init:                                                            # V26: Ref<S> f{this};
                    if [x.kind for x in init[-1].walk_preorder()].count(K.CXX_THIS_EXPR) != 1 \
                            or ts(f)[-3:] != ["{", "this", "}"]:
                        raise NotCertifiable("a link field has no initializer, or {this}")
                    slf = " self"
                fields.append(f"(link {w} {o} {elem(tt)} {f.spelling}{slf})")
            elif slots_t(t) is not None: fields.append(f"(slots {elem(slots_t(t))} {f.spelling})")      # V68
            elif t.startswith("topstack::GrowBuf<"): fields.append(f"(buf {elem(t[18:-1])} {f.spelling})")
            elif t.startswith("topstack::Text<"):                                   # V15: a record kind's text
                if init: raise NotCertifiable("a Text field has no initializer")
                fields.append(f"(text {elem(t[15:-1])} {f.spelling})")
            elif t.startswith("topstack::Array<"):                                  # V24: a record kind's array
                if init: raise NotCertifiable("an Array field has no initializer")
                parts = t[16:-1].split(",")
                if len(parts) != 2 or parts[0] not in SCAL or parts[1] not in SCAL:
                    raise NotCertifiable("an Array field is topstack::Array<T, Len> of scalars")
                fields.append(f"(arrf {SCAL[parts[0]]} {SCAL[parts[1]]} {f.spelling})")
            elif t in ctx["structs"]: fields.append(f"(struct {t} {f.spelling})")
            else: raise NotCertifiable(f"field type {t}")
        elif f.kind == K.CONSTRUCTOR:
            if ctor is not None: raise NotCertifiable("one constructor")
            if not f.is_definition(): raise NotCertifiable("constructor without a body")
            params = [param_sexp(p) for p in f.get_arguments()]
            ctor = f"(ctor (fn {sd.spelling} void (params {' '.join(params)}) {body_sexp(f, 'ctor', ctx, sd.spelling, names)}))"
        elif f.kind == K.DESTRUCTOR:
            if not f.is_definition(): raise NotCertifiable("destructor without a body")
            dtor = f"(dtor {body_sexp(f, 'dtor', ctx, sd.spelling, names)})"
        elif f.kind == K.CXX_METHOD:
            if not f.is_definition(): raise NotCertifiable("method without a body")
            kind = ret_kind(ctype(f.result_type) if TPARAMS else f.result_type.get_canonical().spelling, True,
                            fn_key(f) in ctx.get("preds", bool_predicates([], [sd])))
            params = [param_sexp(p) for p in f.get_arguments()]
            methods.append(f"(fn {irname(f)} {kind} (params {' '.join(params)}) {body_sexp(f, kind, ctx, sd.spelling, names)})")
        elif f.kind in (K.CXX_ACCESS_SPEC_DECL, K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER):
            continue
        else:
            raise NotCertifiable(f"struct member {f.kind.name}")
    lv = []                                                                 # V26: the leaves' {this} flags
    for fx in fields:
        k = fx[1:].split(" ", 1)[0]
        if k in ("scalar", "ptr", "fnfield"): lv.append(False)
        elif k == "link": lv.append(fx.endswith(" self)"))
        elif k == "struct": lv += LEAFSELF.get(fx[1:-1].split()[1], [])
    LEAFSELF[sd.spelling] = lv
    nf = sum(1 for x in fields if not x.startswith("(base "))
    if not bases and sd.kind != K.CLASS_TEMPLATE:                          # V50: T{a} leaves out trailing literal defaults
        FIELDDFLT[sd.spelling] = fdl + [None] * (nf - len(fdl))
    parts = [f"(fields {' '.join(fields)})"] + ([ctor] if ctor else []) + ([dtor] if dtor else []) \
            + ([f"(methods {' '.join(methods)})"] if methods else [])
    return f"(struct {sd.spelling} {' '.join(parts)})"

# ---------------------------------------------------------------- pipeline
def outside_types(f, include) -> bool:
    """V70: f's result or a parameter is a pointer to something certified code never holds (a FILE, a
    char, void, a pointer), and f does not use TopStack: it stays ordinary code, which an island may
    call. (Which functions are certified is this parser's choice; glue_rules holds for the others.)"""
    def out(t):
        t = t.get_canonical()
        if t.kind in (cl.TypeKind.LVALUEREFERENCE, cl.TypeKind.RVALUEREFERENCE): t = t.get_pointee().get_canonical()
        if t.kind != cl.TypeKind.POINTER: return False
        p = t.get_pointee().get_canonical()
        if p.kind == cl.TypeKind.RECORD:
            at = p.get_declaration().location.file
            return at is None or at.name.startswith(("/usr/", "/Library/"))
        return p.kind in (cl.TypeKind.POINTER, cl.TypeKind.VOID, cl.TypeKind.CHAR_S)
    return f.kind == K.FUNCTION_DECL and any(out(t) for t in [f.result_type, *(a.type for a in f.get_arguments())]) \
        and not any(topstack_node(x, include) for x in f.walk_preorder())


def certified_sets(fns, structs, include, *, require_named=False, island_spans=()):
    """The certified functions: those that use TopStack, and the file functions they (or
    the certified structs' methods) call. The certified structs: those that use
    TopStack, and the file structs certified code names."""
    fns = [f for f in fns if not string_main(f, include)]                 # V69
    by_usr = {f.get_usr(): f for f in fns}
    sts = {s.spelling: s for s in structs}
    tref = record_name
    # TopStack-bearing structs: they use TopStack, or contain such a struct. Code that
    # uses them is certified code.
    bearing = {s.spelling for s in structs if any(topstack_node(x, include) for x in s.walk_preorder())}
    tcache = {}
    def tbear(x):
        """V24: a use of a struct template that uses TopStack."""
        if x.kind != K.TEMPLATE_REF or x.referenced is None or x.referenced.kind != K.CLASS_TEMPLATE: return False
        u = x.referenced.get_usr()
        if u not in tcache:
            tcache[u] = any(topstack_node(y, include) for y in x.referenced.walk_preorder())
        return tcache[u]
    grew = True
    while grew:
        grew = False
        for s in structs:
            if s.spelling not in bearing and any((x.kind == K.TYPE_REF and tref(x) in bearing) or tbear(x)
                                                 for x in s.walk_preorder()):
                bearing.add(s.spelling); grew = True
    cert = {f.get_usr() for f in fns if any(topstack_node(x, include) or (x.kind == K.TYPE_REF and tref(x) in bearing)
                                            or tbear(x) for x in f.walk_preorder())}
    cert_s = set(bearing)
    named = set()
    changed = True
    while changed:
        changed = False
        for o in [by_usr[u] for u in list(cert)] + [sts[n] for n in list(cert_s)]:
            for x in o.walk_preorder():
                if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) and x.referenced is not None and x.referenced.get_usr() in by_usr \
                        and x.referenced.get_usr() not in cert \
                        and not outside_types(by_usr[x.referenced.get_usr()], include):          # V21: also a function's address
                    cert.add(x.referenced.get_usr()); changed = True
                if x.kind == K.TYPE_REF:
                    if any(begin <= x.location.offset < end for begin, end in island_spans):
                        continue
                    n = re.sub(r"\b(?:struct|class) ", "", x.spelling).replace("(anonymous namespace)::", "")
                    if n in sts and n not in cert_s: cert_s.add(n); named.add(n); changed = True
    # A struct only named by certified code (it may be used by an island) is certified
    # only if it is in the subset; otherwise it stays ordinary.
    class _Names(set):          # V39: in this probe, an instance S<...> of a struct template S is a struct
        def __contains__(self, x):
            return set.__contains__(self, x) or (isinstance(x, str) and bool(re.fullmatch(r"[A-Za-z_]\w*<[\w ,~<>-]*>", x)))
    def fits(s):
        try: struct_sexp(s, {"fns": {}, "structs": _Names(cert_s), "include": include, "islands": [],
                             "island_ids": [0], "objects": set(), "called": set()}); return True
        except (NotCertifiable, IndexError, AttributeError): return False
    if not require_named:
        cert_s -= {n for n in named if n not in bearing and not fits(sts[n])}
    return [f for f in fns if f.get_usr() in cert], [s for s in structs if s.spelling in cert_s]


def verify_island_spans(path, owners, spans, include, functions, objects):
    """Bind the witness to exact sibling statements before the AST comparison."""
    by_start = {begin: (key, end) for key, (begin, end) in spans.items()}
    matched = {}
    for owner in owners:
        for block in owner.walk_preorder():
            if not in_file(block, path):
                continue
            children = kids(block) if block.kind in (K.COMPOUND_STMT, K.IF_STMT, K.FOR_STMT, K.WHILE_STMT) else []
            if block.kind == K.COMPOUND_STMT:
                groups = [children]
            elif block.kind == K.IF_STMT:
                groups = [[body] for body in children[1:] if body.kind != K.COMPOUND_STMT]
            else:
                groups = [children[-1:]] if children and children[-1].kind != K.COMPOUND_STMT else []
            for stmts in groups:
                check_island_group(path, stmts, by_start, matched, include, functions, objects)
    if matched.keys() != spans.keys():
        raise evidence.EvidenceError("island span is outside a certified statement block")
    return matched


def check_island_group(path, stmts, by_start, matched, include, functions, objects):
    for start, first in enumerate(stmts):
        claim = by_start.get(first.extent.start.offset)
        if claim is None:
            continue
        key, end = claim
        run = []
        for st in stmts[start:]:
            if st.extent.start.offset >= end:
                break
            if not in_file(st, path) or st.extent.end.offset > end:
                raise evidence.EvidenceError(f"island {key} cuts through a statement")
            run.append(st)
        if not run or run[-1].extent.end.offset != end or key in matched:
            raise evidence.EvidenceError(f"island {key} lacks a unique complete statement run")
        for st in run:
            for node in st.walk_preorder():
                ref = node.referenced if node.kind in (K.CALL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) else None
                if topstack_node(node, include) or node.kind == K.CXX_THIS_EXPR \
                        or (node.kind == K.TYPE_REF and record_name(node) in objects) \
                        or (ref is not None and ref.get_usr() in functions):
                    raise evidence.EvidenceError(f"island {key} touches certified code or storage")
        matched[key] = tuple(st.extent.start.offset for st in run)


def goose_detail(g) -> str:
    out = (g.stdout + g.stderr).strip().splitlines()
    errs = [i for i, l in enumerate(out) if ": error:" in l]
    return ("\n".join(out[errs[0]:errs[0] + 3]) if errs else "\n".join(out[:3]))[:400]

def mismatch_hint(msg: str) -> str:
    """A readable form of a comparison failure (untrusted, advisory)."""
    m = re.match(r"decl[/\d]*: (.*)", msg, re.S)
    if not m: return msg
    body = m[1]
    if "('global'," in body and "('local'," in body:
        return "this name refers to a different variable than in the checked code (a declaration in ordinary code shadows it): rename one of them"
    if body.startswith("source 'ReturnStmt' vs canonical 'CallExpr'"):                  # V76
        return ("this `return` only leaves this function (or lambda), and its caller goes on as if nothing had failed: "
                "write `std::abort();` where an allocation or a read fails (a root writes `return;`, a bool helper `return false;`)")
    if body.startswith("source 'CallExpr' vs canonical 'ReturnStmt'"):
        return ("here a failure is written `return;` in a root, and `return false;` in a bool helper that others test "
                "with `if (!f(...))`; std::abort() is for the other functions, or for every failure of a bool one")
    if "CXXFunctionalCastExpr" in body and "InitListExpr" in body:
        return ("a struct built as a temporary T{...}: build it in place with the fields as arguments, "
                "push(a, b) or make<T>(a, b) (required for structs with links)")
    m2 = re.search(r"source 'void \((.+)\)' vs canonical 'void \(([\w:]+) &&\)'", body)
    if m2 and not m2[1].startswith(m2[2]):                         # V59
        t = m2[2]
        return (f"heap_new and Escape take a struct as one value: write `{t}{{a, b, ...}}`, as in "
                f"`topstack::Escape<{t}> e({t}{{a, b}});` or `topstack::heap_new<{t}>({t}{{a, b}})`")
    return "your code here differs from the checked (canonical) form: " + body

PLAIN_IO = re.compile(r"(?:std::)?(?:f?printf|f?puts|putchar|fflush|cout|cerr|cin|scanf|getchar|exit|abort)\b")

PLAIN_CALL = {"printf", "fprintf", "puts", "fputs", "putchar", "fflush", "scanf", "getchar", "exit", "abort", "setprecision", "setw", "setfill", "precision",
              "static_cast", "sizeof", "int", "long", "double", "float", "char", "unsigned", "if", "while", "getline", "ignore", "get", "clear", "fail", "eof", "good"}

def only_io(t) -> bool:
    """A statement that reads or prints plain values: no index, no followed pointer, no division, and no call but the reading and printing itself."""
    if not PLAIN_IO.match(t.lstrip("( !")): return False
    t = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', "0", t); t = re.sub(r"\bstatic_cast<[^<>()]*(?:<[^<>()]*>)?>", "static_cast", t)
    if re.search(r"\[|->|/|%|(?:^|[(,<=!&|?:])\s*\*", t): return False
    return all(m[1] in PLAIN_CALL for m in re.finditer(r"([\w~]+|[>\])])\s*\(", t))

def unproved_divisions(owners, spans) -> list:
    """V100, TRUSTED: the integer divisions in the ordinary statements inside certified functions, which the proof skips. `printf("%d", a / n)` stops the
    program when n is 0, so such a file is not certified: the division has to be where it is checked. One by a literal other than 0 and -1 is fine."""
    out = []
    for n in {(n.location.line, n.extent.start.offset, n.extent.end.offset): n for o in owners for n in o.walk_preorder()
              if n.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and any(a <= n.extent.start.offset < b for a, b in spans)}.values():
        l, d = kids(n)
        if d.type.get_canonical().kind not in everyday.INTS or l.type.get_canonical().kind not in everyday.INTS: continue
        src = Path(n.location.file.name).read_bytes(); cut = l.extent.end.offset
        op = re.match(rb"(?:\s|//[^\n]*\n|/\*.*?\*/|\)|\\\n)*([-+*/%<>=!&|^]+)", src[cut:d.extent.start.offset], re.S)
        if op is not None and op[1] not in (b"/", b"%", b"/=", b"%="): continue             # no operator found (a macro): it counts as one
        while d.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(d)) == 1: d = kids(d)[0]
        if d.kind == K.INTEGER_LITERAL and re.match(rb"(?!0+[uUlLzZ]*\b)(?!0[xXbB]0+[uUlLzZ]*\b)[0-9]", src[d.extent.start.offset:]): continue
        out.append(n)
    return out

def ordinary_code(spans, path) -> dict:
    """V89: the statements the proof says nothing about, because they are ordinary C++ that touches no TopStack memory: how many only read or print, and
    the line of each other one. Untrusted report. spans: byte offsets in the file, a run of statements each."""
    src = Path(path).read_bytes(); io, lines = 0, set()
    for a, b in spans:
        at = a
        for part in re.split(rb"(?<=;)", src[a:b]):
            t = re.sub(r"//[^\n]*|/\*.*?\*/", "", part.decode(errors="replace"), flags=re.S).strip(" \t\r\n{};"); here = at + re.match(rb"(?:[ \t\r\n{]|//[^\n]*|/\*.*?\*/)*", part, re.S).end(); at += len(part)
            t = re.sub(r"^(?:if|while)\s*\((?=\s*(?:std::)?(?:scanf|cin|getline))", "", t)
            if not t or re.fullmatch(r"(?:[\w ]+ )?(?:(\w+)_ = \1|(\w+) = \2_|topstack_(?:in|b)\d+ = \w+|\w+ = topstack_(?:in|b)\d+)", t) or re.match(r"(?:typedef|using)\b", t): continue      # the copy a value is read into
            if only_io(t): io += 1
            else: lines.add(src[:here].count(b"\n") + 1)
    return {"io": io, "lines": sorted(lines)}

def mirror_claims(mirror: str) -> dict:
    """V29 (untrusted, a report): what each certified function's Goose mirror shows about it.
    The Goose design note proposes a per-function certificate of the claims the compiler
    checked; this is TopStack's. Every function of a certified file is memory safe (the
    file's proof); beyond that, for each function: `checkfree` when its mirror is declared
    checkfree (Goose proved it needs no bounds check), `stops` the places it can end the
    root early (a failed allocation, push, input read or overflow test: each is the C++
    `if (...) return ...;` the program wrote), `aborts` the TopStack rule checks it keeps
    (each a rule_violation abort in C++), `recursive` when it calls itself, and `bounded`
    when its loops are all counted and nothing it runs recurses (so it always finishes;
    read from the mirror's text, not proved)."""
    out = {}
    heads = list(re.finditer(r"^((?:checkfree )?)((?:recursive )?)fn (\w+)\(", mirror, re.M))
    for i, m in enumerate(heads):
        if not re.match(r"[fh]_", m[3]): continue
        body = mirror[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(mirror)]
        body = body[body.index("{"):] if "{" in body else body
        out[claim_name(m[3][2:])] = {                                                       # V35 (V48)
            "checkfree": bool(m[1]),
            "stops": body.count("nondet_fail()"),
            "aborts": body.count("assert("),
            "recursive": bool(m[2]),
            "calls": sorted(set(re.findall(r"\bh_(\w+)\(", body)) - {m[3][2:]}),
            "loops": len(re.findall(r"^for ", body, re.M)), "whiles": len(re.findall(r"^while ", body, re.M))}
    # bounded: only counted loops (Goose `for x in a..b`), no recursion, and every function
    # it calls is bounded too (a syntactic fact of the mirror, reported, not proved)
    def bounded(f, seen=()):
        c = out.get(f)
        if c is None or f in seen: return False
        return not c["recursive"] and c["whiles"] == 0 and all(bounded(g.replace("__", "::"), seen + (f,)) for g in c["calls"])
    for f in out:
        out[f]["bounded"] = bounded(f)
    for c in out.values():
        del c["calls"], c["loops"], c["whiles"]
    return out

def slot_checks(tu, path) -> list:
    """V68 (untrusted, a report): the lines where a SlotArray operation can end the program with
    a rule_violation (a slot that is empty, full or out of range). The proof covers memory
    safety; it does not show that these never happen."""
    out = set()
    for c in tu.cursor.walk_preorder():
        if c.kind != K.CALL_EXPR or c.location.file is None or c.location.file.name != str(path) or not kids(c): continue
        m = strip(kids(c)[0])
        if m.kind != K.MEMBER_REF_EXPR or not kids(m): continue
        if slots_t(ctype(strip(kids(m)[0]).type).replace("const", "")) is None \
                and not re.fullmatch(r"SlotArray<.*>&?", ctype(strip(kids(m)[0]).type)): continue
        if (c.spelling or ts(m)[-1]) in ("get", "emplace", "erase", "mark", "set_mark"): out.add(c.extent.end.line)
    return sorted(out)

def claim_name(n: str) -> str:
    """A mirror function's name in C++ terms (untrusted, for the report): S__m is S::m,
    f@k is f (overload k), and g<A> (V48: g@k<A>) a template's instance."""
    t = re.fullmatch(r"(\w+?)(?:A__(\d+))?L__(\w*)R__", n)
    if t:
        return f"{t[1]}<{t[3].replace('S__', ' ').replace('__', '::')}>" + (f" (overload {t[2]})" if t[2] else "")
    return re.sub(r"A::(\d+)$", r" (overload \1)", n.replace("__", "::"))

def goose_name(x: str) -> str:
    """A mirror name back in C++ terms: v_a__b is a.b (v_d__x an internal $x)."""
    x = re.sub(r"^v_", "", x)
    return x.replace("d__", "$").replace("__", ".")

# How long the direct proof of a file may take, in seconds. More can only help; it is the time a
# file that does not certify costs.
BOUNDS_TIMEOUT = float(os.environ.get("TOPSTACK_PROOF_SECONDS") or 300)
BOUNDS_MEMORY = 1536 << 20           # bytes

def _emit_limits():
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))

def _bounds_limits():
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (BOUNDS_MEMORY, BOUNDS_MEMORY))

def struct_probe(sd, names, include) -> tuple:
    """V96, for by_function.py (advisory): why the struct sd is outside the certified subset, or None; and where it is
    the types of some methods, (line, reason) for each of those."""
    class Names(set):
        def __contains__(self, x): return set.__contains__(self, x) or isinstance(x, str) and bool(re.fullmatch(r"[A-Za-z_]\w*<[\w ,~<>-]*>", x))
    try:
        struct_sexp(sd, {"fns": {}, "structs": Names(names), "include": include, "islands": [], "island_ids": [0], "objects": set(), "called": set()})
        return None, None
    except NotCertifiable as e: why = str(e)
    except (IndexError, AttributeError): why = "not in the certified subset"
    if re.match(r"line \d+: ", why): return why, None
    at = []
    for m in kids(sd):
        if m.kind not in (K.CXX_METHOD, K.CONSTRUCTOR): continue
        try:
            for q in m.get_arguments(): param_sexp(q)
            if m.kind == K.CXX_METHOD: ret_kind(m.result_type.get_canonical().spelling, True)
        except (NotCertifiable, IndexError, AttributeError) as e: at.append((m.location.line, str(e)))
    return why, at or None

def tscert_lines(mode: str, src: Path) -> list:
    try:
        p = subprocess.run([str(TSCERT), mode, str(src)], capture_output=True, text=True, timeout=BOUNDS_TIMEOUT,
                           preexec_fn=_bounds_limits)
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
        return (out.decode() if isinstance(out, bytes) else out).splitlines()
    return p.stdout.splitlines() if p.returncode == 0 else []

def bounds_proof(src: Path, how="direct") -> dict:
    """V67: {root: proved} by the checks proved in DirectSafety.v and Bounds.v (extracted from
    Coq). Out of time or memory proves nothing."""
    return {l.split("\t")[1]: l.split("\t")[2] == "1" for l in tscert_lines(how, src)
            if re.fullmatch(r"DIRECT\t[^\t]*\t[01]", l)}

def pointer_reports(lines, path: Path, tu) -> list:
    """V68 (untrusted, advisory): the lines the pointer check (Arena.v) cannot follow, each with
    the pointers followed there."""
    at, opens, owner = {}, {}, {}
    for c in tu.cursor.walk_preorder():
        if c.location.file is None or c.location.file.name != str(path): continue
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE) and c.is_definition():
            for i in range(c.extent.start.line, c.extent.end.line + 1): owner[i] = c.spelling
        for ln in {c.extent.start.line, c.location.line}:
            if c.kind == K.MEMBER_REF_EXPR and kids(c) and member_op(c) == "->": at.setdefault(ln, []).append(" ".join(ts(kids(c)[0])).replace(" ", ""))
            elif c.kind == K.UNARY_OPERATOR and ts(c)[:1] == ["*"]: at.setdefault(ln, []).append(" ".join(ts(kids(c)[0])).replace(" ", ""))
            elif c.kind == K.CALL_EXPR and c.spelling == "free" and len(kids(c)) == 2: at.setdefault(ln, []).append(" ".join(ts(kids(c)[1])).replace(" ", ""))
            elif c.kind == K.VAR_DECL and ctype(c.type).startswith("topstack::") or c.kind == K.VAR_DECL and is_sname(ctype(c.type)):
                opens[ln] = c.spelling
    out = []
    for ln in lines:
        ps = list(dict.fromkeys(at.get(ln, [])))
        if ln in opens and not ps:
            msg = (f"`{opens[ln]}` ends before the function does, so pointers to what it holds could outlive it: "
                   "declare it in the function's outermost block")
            test = ""
        elif ps:
            q = " or ".join(f"`{x}`" for x in ps)
            text = path.read_text(errors="replace").split("\n")
            top = min((i for i in owner if owner[i] == owner.get(ln)), default=ln)
            if any(re.search(rf"(if|while) ?\([^()]*(?<![\w.>]){re.escape(ps[-1])}(?![\w.(-])", x) for x in text[top - 1:ln - 1]):   # tested already
                out.append({"line": ln, "function": owner.get(ln, path.name), "kind": "pointer", "expr": ps[-1], "test": "",
                            "detail": f"cannot follow the pointers from here on ({q}): a pointer followed here, or earlier in the "
                                      "same loop, may be null. Test each pointer against nullptr right before it is followed"})
                continue
            test = f"{ps[-1]} != nullptr"
            simple = re.fullmatch(r"[A-Za-z_]\w*", ps[-1])
            if len(ps) > 1: msg = f"cannot show that every pointer followed here is not null ({', '.join(f'`{x}`' for x in ps)}); test it first, as in `if ({test})`"
            else: msg = (f"cannot show that {q} is not null here, or that what it points to still exists; test it first: `if ({test})`" if simple else
                   f"cannot show that {q} is not null here: read it into a pointer variable and test that")
        else: msg, test = "cannot follow the pointers used here", ""
        out.append({"line": ln, "function": owner.get(ln, path.name), "kind": "pointer", "expr": ps[-1] if ps else "", "test": test, "detail": msg})
    return out

def open_accesses(src: Path, path: Path, tu, direct_only=True, how="fails") -> list:
    """V67 (untrusted, advisory): every index and division the bounds prover could not show,
    with its source line and a test that would settle it."""
    found, hints, ptrs = {}, [], []
    said = tscert_lines(how, src)
    if how == "openidx" and any(l.startswith("OPEN\t") for l in said): said += [l for l in tscert_lines("fails", src) if l.startswith("HINT\t")]       # V98
    for l in said:
        f = l.split("\t")
        if len(f) == 3 and f[0] == "PTR": ptrs.append(int(f[2]))
        if len(f) == 7 and f[0] == "HINT": hints.append(f[1:])
        if len(f) == 5 and f[0] == "OPEN": found.setdefault((int(f[2]), f[4]), set()).add(int(f[3]))
    if ptrs and direct_only:                                                          # V68
        r = pointer_reports(ptrs, path, tu)
        if any(x["expr"] for x in r) or not found or any(k & {3, 5, 6} for k in found.values()): return r
    if not found: return []
    if any(k & {3, 5, 6} for k in found.values()):
        return []                          # pointers or recursion it does not follow: Goose's message is the one to read
    text = path.read_bytes()
    def src_of(c): return " ".join(text[c.extent.start.offset:c.extent.end.offset].decode(errors="replace").split())
    subs, divs, owner, counts, counted = {}, {}, {}, {}, {}
    begins = {}                                     # V105: the prover says the line a statement begins on; a part of it may stand further down
    SIGNED = (cl.TypeKind.INT, cl.TypeKind.LONG, cl.TypeKind.LONGLONG, cl.TypeKind.SHORT)
    for c in tu.cursor.walk_preorder():
        if c.location.file is None or c.location.file.name != str(path): continue
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE) and c.is_definition():
            for i in range(c.extent.start.line, c.extent.end.line + 1): owner[i] = c.spelling
        ks = kids(c)
        for s in ks if c.kind == K.COMPOUND_STMT else ks[:-1] if c.kind in (K.IF_STMT, K.WHILE_STMT) else ():
            head = c.extent.start.line if c.kind != K.COMPOUND_STMT else s.extent.start.line
            if s.kind.is_expression() or s.kind in (K.DECL_STMT, K.RETURN_STMT):
                for i in range(head + 1, s.extent.end.line + 1): begins[i] = head
        if c.kind == K.CALL_EXPR and c.spelling == "operator[]" and len(ks) >= 2:
            if c.extent.start.line in begins: subs.setdefault(begins[c.extent.start.line], []).append((src_of(ks[0]), src_of(ks[-1])))
            subs.setdefault(c.location.line, []).append((src_of(ks[0]), src_of(ks[-1])))
            subs.setdefault(c.extent.start.line, []).append((src_of(ks[0]), src_of(ks[-1])))
        elif c.kind == K.ARRAY_SUBSCRIPT_EXPR and len(ks) == 2:
            t = next((x for x in (ks[0].type.get_canonical(), strip(ks[0]).type.get_canonical())
                      if x.kind == cl.TypeKind.CONSTANTARRAY), None)
            n = t.element_count if t is not None else 0
            subs.setdefault(c.extent.start.line, []).append((src_of(ks[0]), src_of(ks[1])))
            if c.extent.start.line in begins: subs.setdefault(begins[c.extent.start.line], []).append((src_of(ks[0]), src_of(ks[1])))
            if n > 0: counts[src_of(ks[0])] = n
        elif c.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and len(ks) == 2:
            gap = text[ks[0].extent.end.offset:ks[1].extent.start.offset].decode(errors="replace").strip()
            if gap.strip("() ") in ("/", "%", "/=", "%="):
                divs.setdefault(c.extent.start.line, []).append(src_of(ks[1])); d = strip(ks[1])
                if c.extent.start.line in begins: divs.setdefault(begins[c.extent.start.line], []).append(src_of(ks[1]))
                while d.kind == K.PAREN_EXPR: d = strip(kids(d)[0])
                if d.kind == K.CXX_STATIC_CAST_EXPR and (v := strip(kids(d)[-1])).kind == K.DECL_REF_EXPR and v.type.get_canonical().kind in SIGNED and v.type.get_size() <= d.type.get_size():
                    counted[src_of(ks[1])] = v.spelling      # V105: of a loop's own variable it knows more than of a copy in another type
    # the prover names a buffer as the root calls it; the function being read may call it otherwise
    def settle(x):
        """An expression that reads an element (or picks one of two values) is another value each
        time it is read, as far as the prover knows: it has to be put in a variable first. V105: so is a product of two variables."""
        lit = r"(?:\d+|\(\s*\d+\s*\))"
        if "*" not in re.sub(rf"(?<![\w)]){lit}\s*\*|\*\s*{lit}", "", x) and not re.search(r"[\[?/%]|[A-Za-z_]\w*\s*\((?!\))", re.sub(r"static_cast<[^<>]*>\(|\.size\(\)", "", x)): return x, ""
        return "k", f"put it in a variable first, `int k = {x};`, and use k: "
    out = []
    for line in sorted({l for l, _ in found}):
        here = {o: k for (l, o), k in found.items() if l == line}
        seen = list(dict.fromkeys(subs.get(line, [])))
        for o, kinds in sorted(here.items()):
            if 2 in kinds:
                d = list(dict.fromkeys(x for x in divs.get(line, []) if not re.fullmatch(r"[0-9]+", x)))
                for x in d or ["the divisor"]:
                    v, how = (counted[x], "") if x in counted else settle(x)
                    out.append({"line": line, "function": owner.get(line, path.name), "kind": "division", "expr": x,
                                "test": f"{v} > 0" if d else "",
                                "detail": f"cannot show that `{x}` is not 0 or -1 here" + (f"; {how or 'test it first: '}`if ({v} > 0)`" if d else "")})
            if 4 in kinds:
                out.append({"line": line, "function": owner.get(line, path.name), "kind": "shift", "expr": "", "test": "",
                            "detail": "cannot show that the shift amount is in range here"})
        idx = {o: k & {0, 1} for o, k in here.items() if k & {0, 1}}
        if not idx: continue
        short = lambda o: re.sub(r"^.*/", "", o)
        amb = [(b, i) for b, i in seen if b not in {short(o) for o in idx}]
        if len(amb) > len([o for o in idx if short(o) not in {x for x, _ in seen}]) > 0:
            # which of them it is, the names do not tell
            where = " or in ".join(f"`{b}[{i}]`" for b, i in amb)
            out.append({"line": line, "function": owner.get(line, path.name), "kind": "index", "expr": "", "test": "",
                        "detail": f"cannot show that the index in {where} is in range here"})
            seen = [x for x in seen if x not in amb]
            if not seen: continue
        for b, i in seen or [("", "")]:
            named = [o for o in idx if short(o) == b]
            kinds = set().union(*(idx[o] for o in named)) if named else set().union(*idx.values())
            if named == [] and any(short(o) in {x for x, _ in seen} for o in idx) and len(idx) == 1: continue
            if not b:
                out.append({"line": line, "function": owner.get(line, path.name), "kind": "index", "expr": "", "test": "",
                            "detail": "cannot show that an index on this line is in range"})
                continue
            if re.fullmatch(r"[0-9]+", i): kinds = {1}
            size = str(counts[b]) if b in counts else f"{b}.size()"
            what = f"is below `{size}`" if kinds == {1} else "is not negative" if kinds == {0} else f"is between 0 and {int(size) - 1}" if b in counts else f"is between 0 and `{size}` - 1"
            v, how = settle(i)
            test = f"{i} < {size}" if re.fullmatch(r"[0-9]+", i) else f"{v} >= 0 && {v} < {size}"
            out.append({"line": line, "function": owner.get(line, path.name), "kind": "index", "expr": f"{b}[{i}]", "test": test,
                        "detail": f"cannot show that `{i}` {what} here; {how or 'test it first: '}`if ({test})`"})
    lines = {c.spelling: c.location.line for c in tu.cursor.get_children() if c.kind == K.FUNCTION_DECL and c.is_definition()}
    for root, lo, hi, before, after, names in hints:
        if after != "0" and int(before) - int(after) < 3: continue
        vs = [re.sub(r"^.*/", "", n) for n in names.split()]
        if any("$" in v for v in vs): continue                 # a name of the desugaring's own
        test = " || ".join(f"{v} < {lo} || {v} > {hi}" for v in vs)
        got = "settles every line above" if after == "0" else f"settles most of the lines above ({before} open accesses become {after})"
        out.append({"line": lines.get(unmangle(root), 0), "function": unmangle(root), "kind": "input", "expr": ", ".join(vs), "test": test,
                    "detail": f"{', '.join(f'`{v}`' for v in vs)} can be any value here: one test where it comes in, "
                              f"`if ({test}) return;`, {got} (use the limits your program needs)"})
    return out

def goose_where(g, mirror: str, path: Path, entries) -> tuple:
    """(function, source line, message) for a Goose rejection (untrusted, advisory): the
    mirror function the error is in, and the first line of that C++ function that indexes
    the same buffer, if any."""
    text = (g.stdout + g.stderr)
    m = re.search(r"mirror\.goose:(\d+): error: (.*)", text)
    if not m: return None, 0, goose_detail(g)
    mline, msg = int(m[1]), m[2]
    head = None
    for l in mirror.splitlines()[:mline][::-1]:
        h = re.match(r"(?:checkfree )?(?:recursive )?fn ([fh])_(\w+)\(", l)
        if h: head = h[2]; break
    fname = None
    if head:
        parts = head.split("__")
        fname = f"{parts[0]}::{parts[1]}" if len(parts) == 2 else head
        if re.fullmatch(r"\w+A__\d+", head): fname = re.sub(r"A__(\d+)$", r"@\1", head)        # V35
    code = mirror.splitlines()[mline - 1] if mline <= len(mirror.splitlines()) else ""
    msg = re.sub(r"checkfree fn \w+ keeps a bounds check: ", "the index may be out of range: ", msg)
    pretty = re.sub(r"\bv_\w+", lambda mm: goose_name(mm[0]), msg)
    # V49: the region of Scope X's Escape objects is X$e in the model
    pretty = re.sub(r"rooted at (\w+)\$e\b", r"rooted at an Escape object, which belongs to Scope \1", pretty)
    # V59: a called helper's Scope, inlined at call site N as $uN_<scope>
    pretty = re.sub(r"rooted at s_\w+?__d__u\d+_(\w+)",
                    r"rooted at the called function's Scope \1 (it ends when that call returns)", pretty)
    pretty = re.sub(r"rooted at s_[A-Za-z0-9]+__([A-Za-z]\w*)", r"rooted at Scope \1", pretty)
    line = 0
    base = fname.split("::")[0] if fname else None
    cur = next((c for k, c, _, _ in entries if irname(c) == base), None)
    if cur is not None:
        line = cur.location.line
        if fname and "::" in fname:
            meth = fname.split("::")[1]
            mc = next((x for x in kids(cur) if x.spelling == meth), None)
            if mc is not None: cur = mc; line = mc.location.line
        src = path.read_text().splitlines()
        arrays = [goose_name(a) for a in re.findall(r"\b(v_\w+)\[", code)]
        for i in range(cur.extent.start.line, min(cur.extent.end.line, len(src)) + 1):
            if any(re.search(r"(^|[^\w.])" + re.escape(a.split(".")[-1]) + r"\s*\[", src[i - 1]) for a in arrays):
                line = i; break
        # a pointer stored into a variable that outlives its owner (`p = q;`): point at that
        # assignment rather than at the function (V28, untrusted)
        # a pointer returned past its owner (`return p;`): the mirror returns a desugared name,
        # so point at the function's one `return name;` line when there is exactly one (V29, untrusted)
        if line == cur.location.line and "returning a reference" in msg:
            rets = [i for i in range(cur.extent.start.line, min(cur.extent.end.line, len(src)) + 1)
                    if (mm := re.search(r"\breturn\s+([A-Za-z_]\w*)\s*;", src[i - 1]))
                    and mm[1] not in ("true", "false", "nullptr")]
            if len(rets) == 1: line = rets[0]
        asg = re.match(r"\s*(v_\w+)\s*\.?=\s*(v_\w+)\s*;", code)
        if line == cur.location.line and asg and "outlive" in msg:
            t, v = (goose_name(x).split(".")[-1].split("$")[-1] for x in asg.groups())
            for i in range(cur.extent.start.line, min(cur.extent.end.line, len(src)) + 1):
                if re.search(r"(^|[^\w.])" + re.escape(t) + r"\s*=\s*" + re.escape(v) + r"\b", src[i - 1]):
                    line = i; break
    hint = ""
    if "may be out of range" in msg:
        hint = (" (Goose cannot prove this index is in range: name the index, and test it against the "
                "buffer's size() in an if or while around this access, with no assignment to it in between)")
    elif "constant" in msg and "does not fit" in msg:
        hint = " (a constant does not fit its type)"
    return fname, line, f"Goose: {pretty}{hint}"

def signature(text: str) -> str:
    """A prototype from a printed function: its text up to the body."""
    return text[:text.index("{")].strip() + ";"

def certify(path: Path, include: Path, goose: str, cxx="g++", flags=(), keep: Path | None = None, *, native=False,
            emit_certificate: Path | None = None, replay=None, summaries: Path | None = None,
            summary_out: Path | None = None, respell=True) -> dict:
    flags = normalize_flags(flags)
    sysinc = system_includes(cxx)
    roots = [Path(d).absolute() for d in dict.fromkeys([*sysinc[1::2], *system_includes(cxx, native=True)[1::2]])]
    # Debian's compiler-owned asm directory points into the separately packaged UAPI tree.
    asm_links = [header for d in roots for header in (d / "asm").glob("*.h") if header.is_symlink()]
    SYSTEM_DIRS[:] = list(dict.fromkeys(roots + [d.resolve() for d in roots + asm_links]))
    # The build's own -I/-D/-std come first, in order, so the headers found here are the
    # ones the real compile finds; --include is only a fallback search directory.
    user = [f for f in flags if f.startswith(("-D", "-U", "-I", "-iquote", "-isystem", "-std="))]
    args = ["-std=c++20", *user, "-I" + str(include), *sysinc]
    clang_args = ["-std=c++20", *user, "-I" + str(include), "-iquote", str(path.parent)]
    tu = cl.Index.create().parse(str(path), args=args, options=cl.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    rep = {"file": str(path), "result": None, "roots": [], "glue": [], "problems": []}
    errors = [str(d) for d in tu.diagnostics if d.severity >= cl.Diagnostic.Error]
    if errors and gcc_own(tu) and (own := clang_own(sysinc)) != sysinc:                     # V106: <emmintrin.h> of gcc is written in gcc's builtins
        use_clang_own(); return certify(path, include, goose, cxx, flags, keep, native=native, emit_certificate=emit_certificate, replay=replay, summaries=summaries,
                                        summary_out=summary_out, respell=respell)
    if errors:
        rep.update(result="NOT_CERTIFIED", problems=["C++ parse failure: " + "; ".join(errors[:3])]); return rep
    compare = lambda: same_everywhere(path, cxx, flags, include, sysinc)
    headers, header_problems = check_headers(tu, include, compare)
    rep["problems"] += header_problems + file_level_ok(path, tu, flags, compare)
    def certified_code():
        ds = list(source_declarations(path, tu))
        fs, ss = certified_sets([c for c in ds if c.kind == K.FUNCTION_DECL and c.is_definition()], [c for c in ds if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition()], include)
        return [*fs, *ss]
    if respell and emit_certificate is None and replay is None and not header_problems and (found := everyday.respelled(tu, path, include, certified_code, args, [c for c, name in tu_index(tu)["own"] if name == str(path)])):      # V98, TRUSTED: everyday.py
        more = dict(native=native, summaries=summaries, summary_out=summary_out)
        r = everyday.certify_respelled(certify, path, include, goose, cxx, flags, keep, found, **more)
        if r["result"] == "CERTIFIED" and not rep["problems"]: return r
        as_written = certify(path, include, goose, cxx, flags, keep, respell=False, **more)
        if rep["problems"]: return as_written
        # V100: a line that the copy shows to be open must not count as ordinary C++ beside the proof
        out = set((as_written.get("ordinary") or {}).get("lines", ()))
        if as_written["result"] == "CERTIFIED": return r if any(o["line"] in out for o in r.get("open") or ()) else as_written
        # where the copy stopped at a form, a division in the file as written is the clearer reason
        return as_written if not r.get("open") and as_written["problems"] and all("this division is in ordinary C++" in x for x in as_written["problems"]) else r
    if (virt := virtual_calls.calls(tu, path, include, certified_code)):      # V91, TRUSTED: virtual_calls.py. Before the parallel calls: a task's rules don't know them
        if emit_certificate is not None or replay is not None: rep["problems"].append("translation certificates don't cover virtual functions")
        if parallel.calls(tu, path): rep["problems"].append("virtual functions and parallel calls in one file aren't supported yet")
        return virtual_calls.certify_virtual(certify, path, include, goose, cxx, flags, keep, tu, virt, rep["problems"], native=native,
                                             summaries=summaries, summary_out=summary_out)
    if (par := parallel.calls(tu, path)):                                      # V80, TRUSTED: parallel.py
        if emit_certificate is not None or replay is not None: rep["problems"].append("translation certificates don't cover parallel calls")
        return parallel.certify_parallel(certify, path, include, goose, cxx, flags, keep, tu, par, rep["problems"], native=native,
                                         summaries=summaries, summary_out=summary_out)
    native_main = None
    if native and not rep["problems"]:
        active, issue = native_headers(path, cxx, flags, include, main_output=native_main)
        verifier = {p: kind for p, kind in headers.items() if kind != "system"}
        if issue:
            rep["problems"].append(issue)
        elif active != verifier:
            detail = sorted(map(str, set(active) ^ set(verifier)))
            rep["problems"].append("native and verifier project-header dependencies differ: " + ", ".join(detail))
    if header_problems or (native and rep["problems"]):
        rep["result"] = "NOT_CERTIFIED"; return rep
    inputs = None
    if emit_certificate is not None or replay is not None:
        if not native:
            rep.update(result="NOT_CERTIFIED", problems=["translation certificates require native preprocessing"])
            return rep
        inputs = evidence.runtime_inputs(path, flags, headers)
        if replay is not None and replay["inputs"] != inputs:
            rep.update(result="NOT_CERTIFIED", problems=["source, compile flags, or header digest changed"])
            return rep
    if not any(topstack_node(x, include) for x, name in tu_index(tu)["own"] if name == str(path)):   # V47
        if emit_certificate is not None or replay is not None:
            rep["problems"].append("translation certificates require a certified TopStack root")
        rep["result"] = "NOT_CERTIFIED" if rep["problems"] else "ORDINARY"
        return rep
    declarations = list(source_declarations(path, tu))
    fns = [c for c in declarations if c.kind == K.FUNCTION_DECL and c.is_definition()]
    structs = [c for c in declarations if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition()]
    claims = evidence.island_spans(replay) if replay is not None else {}
    cert, cert_structs = certified_sets(fns, structs, include, require_named=replay is not None,
                                        island_spans=claims.values())
    # V35: the overloads of a certified free function f get the IR names f@1, f@2, ... in the
    # order they are written. Every function of that name in the file must be certified (see
    # name_rules), each defined on its own line, none a closure factory or a template, none a
    # root, and none named by a function pointer (the parser refuses &f for them).
    FN_NAMES.clear()
    groups = {}
    for f in cert:
        if f.kind == K.FUNCTION_DECL: groups.setdefault(f.spelling, []).append(f)
    for n, fs in groups.items():
        if len(fs) < 2: continue
        fs = sorted(fs, key=lambda f: (f.location.line, f.location.column))
        if len({f.location.line for f in fs}) < len(fs):
            rep["problems"].append(f"line {fs[0].location.line}: the overloads of {n}() must each be defined on a line of their own")
        if any(is_lambda_type(f.result_type) for f in fs):
            rep["problems"].append(f"line {fs[0].location.line}: {n}() returns a lambda, so it cannot be overloaded")
        if any(c.kind == K.FUNCTION_TEMPLATE and c.spelling == n for c in declarations):
            rep["problems"].append(f"line {fs[0].location.line}: {n}() is both overloaded and a function template")
        for k, f in enumerate(fs, 1):
            FN_NAMES[f.get_usr()] = f"{n}@{k}"
    # V37: the overloads of a method m of a certified struct get the IR names m@1, m@2, ... in
    # the order they are written, by the same rules: each on a line of its own, and no two
    # with the same parameter types (overloads that differ only in const or & qualifiers).
    for sd in cert_structs:
        mg = {}
        for m in kids(sd):
            if m.kind == K.CXX_METHOD: mg.setdefault(m.spelling, []).append(m)
        for n, ms in mg.items():
            if len(ms) < 2: continue
            ms = sorted(ms, key=lambda f: (f.location.line, f.location.column))
            if len({f.location.line for f in ms}) < len(ms):
                rep["problems"].append(f"line {ms[0].location.line}: the overloads of {sd.spelling}::{n}() must each be defined on a line of their own")
            if len({tuple(a.type.get_canonical().spelling for a in f.get_arguments()) for f in ms}) < len(ms):
                rep["problems"].append(f"line {ms[0].location.line}: two overloads of {sd.spelling}::{n}() take the same parameter types")
            for k, f in enumerate(ms, 1):
                FN_NAMES[f.get_usr()] = f"{n}@{k}"
    # V48: the overloads of a function template g get the IR names g@1, g@2, ... in the
    # order they are written: each on a line of its own, each taking a different number of
    # parameters, none with a default argument or a parameter pack, and no plain function
    # named g. So a call with n arguments can only mean the overload taking n (tres), which
    # the comparison checks (TRUSTED, astcmp E14 and E23).
    TOVL.clear()
    tg = {}
    for c in declarations:
        if c.kind == K.FUNCTION_TEMPLATE and any(x.kind == K.COMPOUND_STMT for x in kids(c)):
            tg.setdefault(c.spelling, []).append(c)
    for n, ts_ in tg.items():
        if len(ts_) < 2: continue
        ts_ = sorted(ts_, key=lambda f: (f.location.line, f.location.column))
        ar = [len([k for k in kids(f) if k.kind == K.PARM_DECL]) for f in ts_]
        if len({f.location.line for f in ts_}) < len(ts_):
            rep["problems"].append(f"line {ts_[0].location.line}: the overloads of template {n} must each be defined on a line of their own")
        if len(set(ar)) < len(ar):
            dup = next(f for i, f in enumerate(ts_) if ar[i] in ar[:i])
            rep["problems"].append(f"line {dup.location.line}: template {n}: its overloads must each take a different "
                                   f"number of parameters (give versions with the same count their own names)")
        bad = [f for f in ts_ if any("=" in ts(k) or "..." in ts(k) for k in kids(f)
               if k.kind in (K.PARM_DECL, K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER))]
        if bad:
            rep["problems"].append(f"line {bad[0].location.line}: template {n}: an overloaded template has no default "
                                   f"arguments and no parameter packs")
        plain = [c for c in declarations if c.kind == K.FUNCTION_DECL and c.spelling == n]
        if plain:
            rep["problems"].append(f"line {plain[0].location.line}: {n}() is both a function template and a plain "
                                   f"function (give one of them another name)")
        TOVL[n] = {}
        for k, (f, a) in enumerate(zip(ts_, ar), 1):
            FN_NAMES[f.get_usr()] = f"{n}@{k}"; TOVL[n][a] = f"{n}@{k}"
    # V21: the function templates certified code calls (and the functions they call), the
    # closure factories, and the globals certified code names.
    all_tmpls = {irname(c): c for c in declarations if c.kind == K.FUNCTION_TEMPLATE
                 and any(x.kind == K.COMPOUND_STMT for x in kids(c))}
    by_usr_fns = {f.get_usr(): f for f in fns}
    used_t = {}
    grew = True
    while grew:
        grew = False
        for o in list(cert) + list(cert_structs) + list(used_t.values()):
            for x in o.walk_preorder():
                if x.kind == K.OVERLOADED_DECL_REF and o in used_t.values() and x.spelling in all_tmpls \
                        and x.spelling not in used_t:                       # V39: called from a template
                    used_t[x.spelling] = all_tmpls[x.spelling]; grew = True
                if x.kind == K.CALL_EXPR and x.referenced is None and o in used_t.values() and kids(x):   # V48
                    f0 = deep(kids(x)[0])
                    g0 = f0.spelling or (f0.referenced.spelling if f0.referenced is not None else "")
                    if g0 in TOVL:
                        key = TOVL[g0].get(len(list(x.get_arguments())))
                        if key is not None and key not in used_t:
                            used_t[key] = all_tmpls[key]; grew = True
                r = x.referenced if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) else None
                if r is None or r.kind != K.FUNCTION_DECL: continue
                if r.get_num_template_arguments() > 0 and r.spelling in TOVL:          # V48
                    key = TOVL[r.spelling].get(len(list(r.get_arguments())))
                    if key is not None and key not in used_t:
                        used_t[key] = all_tmpls[key]; grew = True
                elif r.get_num_template_arguments() > 0 and r.spelling in all_tmpls and r.spelling not in used_t:
                    used_t[r.spelling] = all_tmpls[r.spelling]; grew = True
                elif r.get_usr() in by_usr_fns and by_usr_fns[r.get_usr()] not in cert and not outside_types(by_usr_fns[r.get_usr()], include):
                    cert.append(by_usr_fns[r.get_usr()]); grew = True
    # V46: calls of certified roots of other files. A call in certified code of a function
    # this file only declares is an import when a summary written by certifying the
    # defining file exports that function (same USR). Its whole checked program joins this
    # file's program, so the Coq checker and Goose see the callee's body; the comparison
    # still covers only this file's own code (the callee's was compared when its file was
    # certified), and the link check (topstack_launcher.py) makes sure the linked
    # definition is that certified one.
    imports, unresolved = {}, set()
    exported = load_summaries(summaries) if summaries is not None and replay is None else {}
    for o in list(cert) + list(cert_structs) + list(used_t.values()):
        for x in o.walk_preorder():
            r = x.referenced if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) else None
            if r is None or r.kind != K.FUNCTION_DECL or r.get_usr() in by_usr_fns or r.get_num_template_arguments() > 0:
                continue
            if r.get_definition() is not None and in_file(r.get_definition(), path): continue
            u = r.mangled_name
            if u in exported:
                imports[u] = (r, exported[u])
            elif r.location.file is not None and not system_header(Path(r.location.file.name)) \
                    and not Path(r.location.file.name).resolve().is_relative_to(include):
                unresolved.add(u)
    rep["unresolved"] = sorted(unresolved)
    for o in list(cert) + list(cert_structs) + list(used_t.values()):
        for x in o.walk_preorder():
            r = x.referenced if x.kind == K.CALL_EXPR else None
            if r is not None and r.kind == K.FUNCTION_DECL and r.mangled_name in unresolved and r.location.file is not None \
                    and str(Path(r.location.file.name).resolve()) in {str(Path(h).resolve()) for h, k in headers.items() if k == "project"}:
                rep["problems"].append(f"line {x.location.line}: {r.spelling}() is declared in {Path(r.location.file.name).name} but "
                                       f"not certified here: certify the file that defines it first, and pass its summary "
                                       f"(--summaries, or TOPSTACK_SUMMARY_DIR with the launcher)")
    # V46: an export is a certified free function of this file that a project header
    # declares (that declaration is how other files call it). It keeps external linkage;
    # the link check makes sure only certified code that imports it refers to it.
    project_hdrs = {str(Path(h).resolve()) for h, k in headers.items() if k == "project"}
    hdecl = set()
    def hscan(c):
        for d in c.get_children():
            if d.kind == K.NAMESPACE: hscan(d)
            elif d.kind == K.FUNCTION_DECL and not d.is_definition() and d.location.file is not None \
                    and str(Path(d.location.file.name).resolve()) in project_hdrs:
                hdecl.add(d.mangled_name)
    if project_hdrs: hscan(tu.cursor)
    exports = {f.mangled_name: f for f in cert if f.kind == K.FUNCTION_DECL and f.mangled_name in hdecl}
    for f in exports.values():
        if irname(f) != f.spelling:
            rep["problems"].append(f"line {f.location.line}: {f.spelling}() is declared in a header for other files, so it cannot be overloaded")
        elif f.semantic_parent is None or f.semantic_parent.kind != K.TRANSLATION_UNIT:
            rep["problems"].append(f"line {f.location.line}: {f.spelling}() is declared in a header for other files, so it must be in the global namespace")
        elif is_lambda_type(f.result_type):
            rep["problems"].append(f"line {f.location.line}: {f.spelling}() is declared in a header for other files, so it cannot return a lambda")
        elif f.linkage != cl.LinkageKind.EXTERNAL:
            rep["problems"].append(f"line {f.location.line}: {f.spelling}() is declared in a header for other files, so it must not be static")
    # TRUSTED (V21): a call of g<args> runs the pattern certified here: no explicit
    # specialization of g, no second template and no function named g
    tnames = [c.spelling for c in declarations if c.kind == K.FUNCTION_TEMPLATE]
    for tk in used_t:
        tn = tk.split("@")[0]                                                               # V48
        spec = [c for c in declarations if c.kind == K.FUNCTION_DECL and c.spelling == tn and ts(c)[:3] == ["template", "<", ">"]]
        if spec:                                                                            # V45: clearer messages
            rep["problems"].append(f"line {spec[0].location.line}: template {tn}: no explicit specializations "
                                   f"(`template <>`) of a certified template (write the special case as its own function)")
        elif tn in TOVL: pass                                                               # V48: checked above
        elif any(c.kind == K.FUNCTION_DECL and c.spelling == tn for c in declarations):         # V48
            plain = next(c for c in declarations if c.kind == K.FUNCTION_DECL and c.spelling == tn)
            rep["problems"].append(f"line {plain.location.line}: {tn}() is both a function template and a plain "
                                   f"function (give one of them another name)")
        elif tnames.count(tn) > 1:
            rep["problems"].append(f"line {used_t[tk].location.line}: template {tn}: no overloads of a certified "
                                   f"template (give each version its own name)")
    used_t = dict(sorted(used_t.items(), key=lambda kv: kv[1].extent.start.offset))   # V39: in the file's order
    TMPLS.clear(); TMPLS.update(used_t); INSTS.clear(); LAM_AT.clear()
    # V25: default arguments: each argument a call leaves out is its parameter's default
    # (the comparison checks, TRUSTED, that it is a literal and the one the definition gives)
    DFLT.clear(); LEAFSELF.clear(); FIELDDFLT.clear()
    for o in list(cert) + list(cert_structs):
        for x in o.walk_preorder():
            r = x.referenced if x.kind == K.CALL_EXPR else None
            if r is None or r.kind not in (K.FUNCTION_DECL, K.CXX_METHOD): continue
            for prm, a in zip(r.get_arguments(), x.get_arguments()):
                if a.kind == K.UNEXPOSED_EXPR and not list(a.get_tokens()) and not list(a.get_children()):
                    d = [y for y in prm.get_children() if y.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
                    if len(d) == 1: DFLT[a] = d[0]
    # V24: the struct templates certified code names, and their instances
    all_st = {c.spelling: c for c in declarations if c.kind == K.CLASS_TEMPLATE and c.is_definition()}
    used_st = {}
    grew = True
    while grew:
        grew = False
        for o in list(cert) + list(cert_structs) + list(used_t.values()) + list(used_st.values()):
            for x in o.walk_preorder():
                r = x.referenced if x.kind == K.TEMPLATE_REF else None
                if r is not None and r.spelling in all_st and r == all_st[r.spelling] and r.spelling not in used_st:
                    used_st[r.spelling] = r; grew = True
    STMPLS.clear(); SINSTS.clear(); LAM_SINSTS.clear()
    STRUCT_CURSORS.clear(); STRUCT_CURSORS.update({c.spelling: c for c in cert_structs})   # V39: struct arguments
    for tn, tc in used_st.items():
        ks = []
        for k in kids(tc):
            if k.kind == K.TEMPLATE_TYPE_PARAMETER: ks.append("type")
            elif k.kind == K.TEMPLATE_NON_TYPE_PARAMETER: ks.append(SCAL.get(plain_ty(ctype(k.type)), "?"))
        STMPLS[tn] = ks
    for o in list(cert) + list(cert_structs) + list(used_t.values()) + list(used_st.values()):
        for x in o.walk_preorder():
            try: ctype(x.type)
            except Exception: pass
    # TRUSTED (V24): an instance S<args> is the pattern certified here: no explicit or partial
    # specialization of S, no other declaration named S, and no member defined outside S
    for tn, tc in used_st.items():
        for c in tu_index(tu)["structs"]:          # V47: only these kinds are looked at below
            if c.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE, K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION, K.UNION_DECL) \
                    and c.spelling == tn and c != tc:
                rep["problems"].append(f"line {c.location.line}: struct template {tn}: no specializations or other "
                                       f"declarations of a certified struct template")
            if c.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and c.semantic_parent is not None \
                    and c.semantic_parent.spelling == tn and c.lexical_parent != tc:
                # V45: a member of the pattern defined outside it, `template <class T> R S<T>::m(...) {...}`,
                # with the struct's own parameter names (not a member specialization `template <>`)
                if ts(c)[:3] == ["template", "<", ">"]:
                    rep["problems"].append(f"line {c.location.line}: struct template {tn}: no member specializations "
                                           f"(`template <>`) of a certified struct template")
                elif not out_of_line_member(c, tc):
                    rep["problems"].append(f"line {c.location.line}: struct template {tn}: a member defined outside it "
                                           f"is written `template <...> R {tn}<...>::m(...)` with the template's own parameter names")
        if not anonymous_member(tc) and any(k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for k in kids(tc)):
            rep["problems"].append(f"line {tc.location.line}: certified object {tn} must be in an unnamed namespace")
    STRUCT_CURSORS.clear(); STRUCT_CURSORS.update({c.spelling: c for c in cert_structs})   # V23
    FACTORIES.clear(); FACTORIES.update({f.spelling: f for f in cert if is_lambda_type(f.result_type)})
    gl_cands = {c.spelling: c for c in declarations if c.kind == K.VAR_DECL}
    used_g = {}
    for o in list(cert) + list(cert_structs) + list(used_t.values()):
        for x in o.walk_preorder():
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL \
                    and x.referenced.spelling in gl_cands and x.referenced == gl_cands[x.referenced.spelling]:
                used_g[x.referenced.spelling] = gl_cands[x.referenced.spelling]
    for g in used_g.values():
        if g.linkage not in (cl.LinkageKind.INTERNAL, cl.LinkageKind.UNIQUE_EXTERNAL):
            rep["problems"].append(f"line {g.location.line}: certified global {g.spelling} must have internal linkage (declare it static)")
    GLOBAL_NAMES.clear(); GLOBAL_NAMES.update(used_g)
    cert_names = {irname(f) for f in cert}                                     # V35
    rep["problems"] += name_rules(path, tu, {f.spelling for f in cert},
                                  frozenset(f.mangled_name for f in cert if f.kind == K.FUNCTION_DECL))
    rep["problems"] += typedef_rules(tu)
    snames = [s.spelling for s in cert_structs]
    objects = {s.spelling for s in cert_structs
               if any(m.kind in (K.CONSTRUCTOR, K.DESTRUCTOR, K.CXX_METHOD) for m in kids(s))}
    for s in cert_structs:
        if s.spelling in objects and not anonymous_member(s):
            rep["problems"].append(f"line {s.location.line}: certified object {s.spelling} must be in an unnamed namespace")
    named = [irname(c) for c in fns] + [c.spelling for c in structs]          # V35
    if any(named.count(n) > 1 for n in cert_names | set(snames)):
        rep["problems"].append("certified declaration names must be unique within the source")
    # A void function some certified code calls is a void helper; any other is a root.
    called = {irname(x.referenced) for owner in list(cert) + cert_structs + list(used_t.values()) for x in owner.walk_preorder()
              if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL
              and irname(x.referenced) != irname(owner)}        # a call of itself does not count (V21: an address does)
    entries = []          # (kind, cursor, sexp or None, error)
    ctx = {"islands": []}
    if replay is not None:
        # The complete C++ declaration set is independently discovered. Evidence
        # supplies only claimed model terms. Coq and fresh ASTs check the claims.
        record_witnesses, witnesses = evidence.witness_symbols(replay["program"], claims)
        if set(witnesses) != cert_names:
            rep.update(result="NOT_CERTIFIED", problems=["translation witness covers a different function set"])
            return rep
        if record_witnesses != set(snames):
            rep.update(result="NOT_CERTIFIED", problems=["translation witness covers a different structure set"])
            return rep
        entries = [("struct", s, None, None) for s in cert_structs]
        entries.extend(("fn", f, None, None) for f in cert)
        root_names = {n for n, root in witnesses.items() if root}
    else:
        global PREDS
        PREDS = bool_predicates(cert, cert_structs)
        inst_names = {n for d in SINSTS.values() for n in d.values()}                            # V24
        ctx = {"fns": {**{r.spelling: r for r, _ in imports.values()}, **{irname(f): f for f in cert}}, "structs": set(snames) | inst_names | set(used_st), "include": include,
               "islands": [], "island_ids": [0], "objects": objects | {n for n in inst_names if any(
                   k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for k in kids(used_st[n.split("<")[0]]))},
               "called": called | {irname(f) for f in exports.values()}, "preds": PREDS}
        for struct in cert_structs:
            try: entries.append(("struct", struct, struct_sexp(struct, ctx), None))
            except (NotCertifiable, IndexError, AttributeError) as exc:
                entries.append(("struct", struct, None, str(exc)))
        for fn in cert:
            try: entries.append(("fn", fn, fn_sexp(fn, ctx), None))
            except (NotCertifiable, IndexError, AttributeError) as exc:
                entries.append(("fn", fn, None, str(exc)))
        nested_insts(used_t)                                                   # V39
        for t in used_t.values():                                              # V21
            try: entries.append(("tmpl", t, tmpl_sexp(t, ctx), None))
            except (NotCertifiable, IndexError, AttributeError) as exc:
                entries.append(("tmpl", t, None, str(exc)))
        for t in used_st.values():                                             # V24
            try: entries.append(("stmpl", t, stmpl_sexp(t, ctx), None))
            except (NotCertifiable, IndexError, AttributeError) as exc:
                entries.append(("stmpl", t, None, str(exc)))
        owners_g = list(cert) + list(cert_structs) + list(used_t.values())
        for g in used_g.values():
            try: entries.append(("global", g, global_sexp(g, global_written(g.spelling, owners_g)), None))
            except (NotCertifiable, IndexError, AttributeError) as exc:
                entries.append(("global", g, None, str(exc)))
        for _, cursor, _, error in entries:
            if error:
                line = re.match(r"line (\d+): (.*)", error, re.S)
                rep["roots"].append({"function": cursor.spelling,
                                     "line": int(line[1]) if line else cursor.location.line,
                                     "status": "UNSUPPORTED",
                                     "detail": unmangle(f"outside the certified subset: {line[2] if line else error}")})
        root_names = {irname(entry[1]) for entry in entries if entry[0] == "fn" and entry[2] is not None
                      and re.match(r"\(fn \S+ root ", entry[2])}
    spans = {k: (b, e) for k, b, e in ctx["islands"]} if replay is None else claims
    if spans:
        for d in unproved_divisions(cert + cert_structs, list(spans.values())):
            rep["problems"].append(f"line {d.location.line}: this division is in ordinary C++, which the proof skips, and dividing by 0 stops the program: "
                                   "put it in a variable of its own first, like `int q = a / b;`, so that it is checked")
    verified_runs = None
    if inputs is not None:
        if replay is None:
            checked_fns, checked_structs = certified_sets(fns, structs, include, require_named=True,
                                                          island_spans=spans.values())
            if checked_fns != cert or checked_structs != cert_structs:
                rep.update(result="NOT_CERTIFIED", problems=["certificate declaration coverage differs from the source"])
                return rep
        if spans:
            verified_runs = verify_island_spans(path, cert + cert_structs, spans, include,
                                                {f.get_usr() for f in cert}, objects)
    if all(entry[3] is None for entry in entries):
        for fn in cert:
            if irname(fn) != fn.spelling and any(irname(g) != irname(fn) and g.spelling == fn.spelling
                                                 and (irname(g) in root_names) != (irname(fn) in root_names) for g in cert):
                rep["problems"].append(f"line {fn.location.line}: {fn.spelling}() is overloaded, so its overloads "      # V37
                                       f"must be all roots or all helpers")
            if irname(fn) not in root_names and fn.mangled_name not in exports \
                    and fn.linkage not in (cl.LinkageKind.INTERNAL, cl.LinkageKind.UNIQUE_EXTERNAL):
                rep["problems"].append(
                    f"line {fn.location.line}: certified helper {fn.spelling} must have internal linkage (declare it static)")
        if not root_names and not exports:
            rep["problems"].append("TopStack use requires a certified root")
    helpers = (cert_names - root_names) | {n.split("@")[0] for n in cert_names - root_names} | {m.spelling for s in list(cert_structs) + list(used_st.values())
                                           for m in kids(s) if m.kind == K.CXX_METHOD} \
        | set(used_t) | {n.split("@")[0] for n in used_t} | set(used_g)
    if all(e[3] is None for e in entries):
        with tempfile.TemporaryDirectory() as d:
            wd = keep or Path(d); wd.mkdir(parents=True, exist_ok=True)
            src = wd / "file.sexp"
            # V46: this file's items, then the imported ones (each callee's whole checked
            # program); a name used twice must be the same item
            rep["ordinary"] = ordinary_code(spans.values(), path)          # V89
            program_items = [[k, irname(c), e] for k, c, e, _ in entries]
            have = {(k, n): no_lines(e) for k, n, e in program_items}
            clashed = set()
            # a replay checks the certificate's program, which already holds the imports
            for u, (r, summ) in ([] if replay is not None else sorted(imports.items())):
                for k, n, e in summ["program"]:
                    if (k, n) in have:
                        if have[(k, n)] != e and (k, n) not in clashed:
                            clashed.add((k, n))
                            rep["problems"].append(f"{r.spelling}() comes from {summ['source']}, whose certified code has a "
                                                   f"{ {'fn': 'function', 'struct': 'struct'}.get(k, k) } {unmangle(n)} that differs "
                                                   f"from one of the same name here (rename one of them)")
                        continue
                    have[(k, n)] = e; program_items.append([k, n, e])
            rep["imports"] = [{"name": r.spelling, "mangled": u, "digest": summ["digest"],
                               "from": summ["source"], "summary": summ["file"]} for u, (r, summ) in sorted(imports.items())]
            def items(k): return [e for kk, _, e in program_items if kk == k]
            program = replay["program"] if replay is not None else (
                "(file (structs " + " ".join(items("struct")) + ")\n (fns "
                + "\n  ".join(items("fn")) + ")"
                # V21 sections only when used, so a V15-shaped file keeps its V15 shape
                # (the V18 evidence tools read three-part files)
                + "".join(f"\n ({sec} " + "\n  ".join(items(k)) + ")"
                          for sec, k in (("tmpls", "tmpl"), ("globals", "global"), ("stmpls", "stmpl")) if items(k))
                + ")\n")
            src.write_text(program)
            p = subprocess.run([str(TSCERT), "emit", str(src), str(wd)], capture_output=True, text=True, preexec_fn=_emit_limits)
            lines = p.stdout.splitlines()
            decision = lines[0] if lines else None
            if p.returncode != 0 or decision not in ("CHECK_OK", "CHECK_DIRECT", "CHECK_FAIL"):
                detail = p.stderr[-500:] if p.returncode else "native checker did not return a decision"
                if "out of memory" in detail or p.returncode < 0:      # V93
                    detail = "the checker needs more than 4 GB for this file. It goes through a function again at each call of it, so functions that call each other in many ways (such as several virtual functions that recurse through each other) take too much: split the file, or call fewer of them from each other"
                rep["roots"].append({"function": path.name, "line": 0, "status": "TOOL_ERROR", "detail": detail})
            elif decision == "CHECK_FAIL":
                # The Coq checker said no. tscert then explains (untrusted, advisory): the first
                # statement or rule that fails in each function, with its line.
                owner_line = {irname(c): c.location.line for _, c, _, _ in entries}
                for _, c, _, _ in entries:
                    for m in kids(c):
                        if m.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR):
                            owner_line[f"{c.spelling}::{irname(m)}"] = m.location.line
                diags = [l.split("\t", 3)[1:] for l in p.stdout.splitlines() if l.startswith("DIAG\t")]
                for owner, ln, msg in diags:
                    msg = re.sub(r"\ba (?=[aeiou])", "an ", msg)            # "a int" -> "an int"
                    rep["roots"].append({"function": unmangle(owner) or path.name, "line": int(ln) or owner_line.get(owner, 0),
                                         "status": "CHECK_FAIL", "detail": unmangle(msg)})
                if not diags:
                    rep["roots"].append({"function": path.name, "line": 0, "status": "CHECK_FAIL",
                                         "detail": "the Coq checker rejected the file (types, scoping, calls, loop rules, or TopStack stack rules)"})
            else:
                # TRUSTED: every certified struct and function means its canonical text.
                printed = {(k, irname(c)): (wd / f"{k}_{irname(c)}.cpp").read_text() for k, c, _, _ in entries}
                if inputs is not None and not spans and any("__ts_island" in text for text in printed.values()):
                    rep.update(result="NOT_CERTIFIED", problems=["translation certificate contains an ordinary C++ island"])
                    return rep
                includes = [l for l in path.read_text().splitlines() if directive(l) == "include"]
                def scoped(c, text):
                    if anonymous_member(c):
                        return "namespace {\n" + text + "\n}\n"
                    return text + "\n"

                canon = "\n".join(includes) + "\nvoid __ts_island(int);\nint __ts_island_v();\n" \
                    + "".join(scoped(c, printed[(k, irname(c))]) for k, c, e, _ in entries if k == "global"
                              and not e.startswith(("(global 4 ", "(global 5 "))) \
                    + "".join(scoped(c, f"struct {c.spelling};") for k, c, _, _ in entries if k == "struct") \
                    + "".join(scoped(c, printed[(k, irname(c))].split("\n")[0] + f"\nstruct {c.spelling};")
                              for k, c, _, _ in entries if k == "stmpl") \
                    + "".join(scoped(c, signature(printed[(k, irname(c))])) for k, c, _, _ in entries if k == "fn"
                              and not is_lambda_type(c.result_type)) \
                    + "".join(scoped(c, printed[(k, irname(c))]) for k, c, _, _ in entries if k == "stmpl") \
                    + "".join(scoped(c, printed[(k, irname(c))]) for k, c, _, _ in entries if k == "struct") \
                    + "".join(scoped(c, printed[(k, irname(c))]) for k, c, e, _ in entries if k == "global"
                              and e.startswith(("(global 4 ", "(global 5 "))) \
                    + "".join(scoped(c, printed[(k, irname(c))]) for k, c, _, _ in entries if k == "fn"
                              and is_lambda_type(c.result_type)) \
                    + "".join(scoped(c, printed[(k, irname(c))]) for k, c, _, _ in entries if k == "tmpl") \
                    + "".join(scoped(c, printed[(k, irname(c))]) for k, c, _, _ in entries if k == "fn"
                              and not is_lambda_type(c.result_type))
                cpath = wd / "canonical.cpp"; cpath.write_text(canon)
                if inputs is not None:
                    canonical_bytes = cpath.read_bytes()
                    goose_bytes = (wd / "mirror.goose").read_bytes()
                    if replay is not None and (evidence.digest(canonical_bytes) != replay["canonical"]
                                               or evidence.digest(goose_bytes) != replay["goose"]):
                        rep.update(result="NOT_CERTIFIED", problems=["regenerated translation digest differs"])
                        return rep
                kinds = {"struct": ("CXXRecordDecl",), "fn": ("FunctionDecl",), "tmpl": ("FunctionTemplateDecl",),
                         "global": ("VarDecl",), "stmpl": ("ClassTemplateDecl",)}
                jobs = []
                for k, c, _, _ in entries:
                    jobs.append((path, clang_args, c.spelling, kinds[k], c.location.line))
                    # V35: an overload's canonical definition is the one on the line its name is
                    # written with its mark (V48: a template's is the line after `template <...>`)
                    if irname(c) != c.spelling:
                        p0 = canon.rfind(printed[(k, irname(c))])
                        mk = c.spelling + "/*@" + irname(c).split("@")[1] + "*/"
                        cline = canon[:p0 + max(0, printed[(k, irname(c))].find(mk))].count("\n") + 1
                    else: cline = None
                    jobs.append((cpath, clang_args, c.spelling, kinds[k], cline))
                src_bytes = path.read_bytes()
                try:
                    asts = astcmp.decl_asts(jobs, includes, wd)
                    failure = None
                except astcmp.Mismatch as e:
                    asts, failure = None, str(e)
                astcmp.set_defaults([asts[2 * j] for j in range(len(entries))] if asts else [])   # E19 (V25)
                if asts and failure is None:                                                     # E21 (V35)
                    try:
                        astcmp.set_overloads(canon.encode(), [asts[2 * j + 1] for j, e in enumerate(entries) if e[0] == "fn"])
                        astcmp.set_method_overloads([asts[2 * j + 1] for j, e in enumerate(entries) if e[0] == "struct"])  # E22
                    except astcmp.Mismatch as e: failure = str(e)
                for j, (k, c, _, _) in enumerate(entries):
                    st = {"function": c.spelling, "line": c.location.line, "status": "CERTIFIED"}
                    try:
                        if failure: raise astcmp.Mismatch(failure)
                        astcmp.compare(asts[2 * j], asts[2 * j + 1], spans, helpers, objects,
                                       verified_runs=verified_runs)
                    except astcmp.Mismatch as e:
                        msg = str(e); m = re.match(r"@(\d+) (.*)", msg, re.S)
                        if m:
                            st["line"] = src_bytes[:int(m[1])].count(b"\n") + 1; msg = m[2]
                        msg = mismatch_hint(msg)
                        st.update(status="MISMATCH", detail=msg[:400], canonical_cpp=printed[(k, irname(c))])
                    rep["roots"].append(st)
                if verified_runs:
                    rep["problems"].append("some verified island runs were not matched in the canonical comparison")
                # E14 (V21, TRUSTED): calls of template specializations name the same
                # specializations on both sides (the AST dump does not show the arguments)
                if TMPLS and all(r["status"] == "CERTIFIED" for r in rep["roots"]):
                    names = [astcmp.tkey(c) for k, c, _, _ in entries if k in ("fn", "tmpl", "struct", "stmpl")]
                    try:
                        a = astcmp.template_args(path, args, names)
                        b = astcmp.template_args(cpath, args, names, canonical=True)
                    except Exception as ex:                 # fail closed, whatever libclang does
                        a, b = None, str(ex)
                        rep["problems"].append(f"template arguments could not be compared: {ex}")
                    for k, c, _, _ in entries:
                        if a is not None and k in ("fn", "tmpl", "struct", "stmpl") and (a.get(astcmp.tkey(c)) is None
                                                                                       or a.get(astcmp.tkey(c)) != b.get(astcmp.tkey(c))):
                            rep["problems"].append(f"line {c.location.line}: {c.spelling}: a template call names "
                                                   f"another specialization than the canonical text")
                # E23 (V39, TRUSTED): a call of a template inside a template names the same
                # instance on both sides (clang leaves it unresolved in the pattern)
                if TMPLS and all(r["status"] == "CERTIFIED" for r in rep["roots"]):
                    tn = [astcmp.tkey(c) for k, c, _, _ in entries if k == "tmpl"]
                    try:
                        a = astcmp.dep_template_calls(path, args, tn)
                        b = astcmp.dep_template_calls(cpath, args, tn, canonical=True)
                    except Exception as ex:                 # fail closed
                        a, b = None, str(ex)
                        rep["problems"].append(f"template calls inside templates could not be compared: {ex}")
                    for k, c, _, _ in entries:
                        if a is not None and k == "tmpl" and (a.get(astcmp.tkey(c)) is None
                                                              or a.get(astcmp.tkey(c)) != b.get(astcmp.tkey(c))):
                            rep["problems"].append(f"line {c.location.line}: {c.spelling}: a call of a template inside it "
                                                   f"names another instance than the canonical text")
                # TRUSTED: plain arithmetic means wrapping arithmetic, so the build must say so.
                # V94: a pointer used after its heap_delete: safe, but it may lead to a newer object
                rep["stale"] = [dict(zip(("function", "line", "pointer", "deleted"), (x[1], int(x[2]), x[3], int(x[4]))))
                                   for x in (y.split("\t") for y in lines if y.startswith("STALE\t"))]
                if "USES_WRAP" in lines and not wrapv_effective(flags):
                    rep["problems"].append("the file uses + - * on int: compile it with -fwrapv")
                # TRUSTED: each float operation rounds on its own (the model gives every operation
                # its own meaning, whatever it is); no contraction into fused multiply-adds.
                if re.search(r"\b(float|double)\b|[0-9]\.[0-9]", "".join(printed.values())) and not fp_contract_off(flags):
                    rep["problems"].append("the file uses float or double: compile it with -ffp-contract=off "
                                           "(every float operation must round on its own)")
                if re.search(r"\b(float|double)\b|[0-9]\.[0-9]", "".join(printed.values())) and not rounding_math_effective(flags):
                    rep["problems"].append("the file uses float or double: compile it with -frounding-math "
                                           "(the compiler must not rewrite 0.0 - x as -x, which changes the sign of zero)")
                # TRUSTED: deep recursion must stop at the stack's guard page, never step over it.
                if "USES_REC" in lines and not stack_clash_effective(flags):
                    rep["problems"].append("the file uses recursion: compile it with -fstack-clash-protection "
                                           "(running out of native stack must stop the program at the guard page)")
                rep["mirror"] = (wd / "mirror.goose").read_text()
                # V23, one certified mode: each root is proved one of two ways. Goose accepts the
                # mirror (certified_sound), or the root's rewritten program passes the reflected
                # check proved in DirectSafety.v (certified_sound_direct), which needs no Goose
                # assumption. Goose always runs; a Goose rejection is overridden only when every
                # root has the second proof.
                direct = {l.split("\t")[1]: l.split("\t")[2] == "1" for l in lines if l.startswith("DIRECT\t")}
                # TRUSTED (V67): CHECK_DIRECT: the file divides by something the static rule does not
                # cover, so a Goose proof does not count: every root needs the direct one.
                only_direct = decision == "CHECK_DIRECT"
                g = subprocess.run([goose, "check", str(wd / "mirror.goose"), "--color", "never"],
                                   capture_output=True, text=True, timeout=120)
                goose_ok = g.returncode == 0 and not only_direct
                rep["proof"] = {unmangle(r): ("goose+direct" if d and goose_ok else "direct" if d else "goose")
                                for r, d in direct.items()}
                if not goose_ok and direct and not all(direct.values()):
                    # V67: the bounds prover (Bounds.v), only when Goose says no: it is slower than
                    # the check above, and a Goose proof is enough.
                    direct.update(bounds_proof(src))
                    rep["proof"] = {unmangle(r): "direct" if d else "goose" for r, d in direct.items()}
                # TRUSTED (V74, certified_sound_split): Goose accepts the mirror without `checkfree`, in
                # which an index out of range only stops the program: that covers the pointers. The
                # bounds prover then has to show every index, in every root.
                gi = None
                if not goose_ok and direct and not all(direct.values()) and (wd / "mirror_idx.goose").is_file():
                    gi = subprocess.run([goose, "check", str(wd / "mirror_idx.goose"), "--color", "never"],
                                        capture_output=True, text=True, timeout=120)
                    if gi.returncode == 0:
                        both = bounds_proof(src, "split")
                        if both and set(both) == set(direct) and all(both.values()):
                            direct = both
                            rep["proof"] = {unmangle(r): "split" for r in direct}
                if goose_ok or (direct and all(direct.values())):
                    rep["claims"] = mirror_claims(rep["mirror"])     # V29: untrusted report
                    rep["slot_checks"] = slot_checks(tu, path)
                if not goose_ok and not (direct and all(direct.values())):
                    rep["proof"] = {}
                    # V74: with the pointers settled, only the indexes are open; and where Goose refuses the
                    # pointers, its words are better than "cannot follow"
                    opened = open_accesses(src, path, tu, False, "openidx") if gi is not None and gi.returncode == 0 else []
                    opened = opened or open_accesses(src, path, tu, only_direct)
                    fn_name, line, detail = goose_where(g, rep["mirror"], path, entries)
                    if gi is not None and gi.returncode != 0 and opened and all("cannot follow" in o["detail"] for o in opened):
                        fi, li, di = goose_where(gi, (wd / "mirror_idx.goose").read_text(), path, entries)
                        if li and not re.search(r"index may be out of range|bounds", di):
                            opened = [{"function": unmangle(fi) or path.name, "line": li, "detail": unmangle(di)}]
                    if g.returncode == 0 or only_direct:                              # V68: Goose was not asked about it
                        if not opened: detail = "the direct proof could not follow this file (its pointers, indexes or divisions)"
                    if not opened or (not only_direct and g.returncode != 0 and not re.search(r"index may be out of range|divi|bounds", detail)):
                        rep["roots"].append({"function": unmangle(fn_name) or path.name, "line": line, "status": "GOOSE_REJECT", "detail": unmangle(detail)})
                    rep["open"] = opened
                    for o in opened:
                        rep["roots"].append({"function": o["function"], "line": o["line"], "status": "NOT_PROVED", "detail": o["detail"]})
    # TRUSTED: ordinary code stays out of the way. Roots are what the checked S-expression
    # marks `root`.
    extents = [(c.extent.start.offset, c.extent.end.offset) for c in list(cert) + cert_structs]
    extents += [(c.extent.start.offset, c.extent.end.offset) for c in list(used_t.values()) + list(used_g.values())
                + list(used_st.values())]
    # TRUSTED (V14): a declaration without a body of a certified function (needed when
    # functions call each other) is part of the certified code: it has no code, and C++
    # makes it declare the same function only with the same signature.
    cert_usrs = {c.get_usr() for c in cert}
    extents += [(c.extent.start.offset, c.extent.end.offset) for c in declarations
                if c.kind == K.FUNCTION_DECL and not c.is_definition() and in_file(c, path)
                and (c.get_usr() in cert_usrs or c.mangled_name in imports)]       # V46: or an import
    glue = glue_rules(path, tu, include, extents, helpers, objects,
                      {p for p, k in headers.items() if k == "project"})
    if any(r["status"] != "CERTIFIED" for r in rep["roots"]):
        # a refused function counts as ordinary code: that it calls certified ones is not the news
        glue = [x for x in glue if "ordinary code calls or references the certified helper" not in x]
    rep["problems"] += glue
    rep["glue"] = [f.spelling for f in fns if f not in cert]
    for r in rep["roots"]:
        if r["status"] != "CERTIFIED":
            rep["problems"].append(f"line {r['line']}: {r['function']}: {r['status']}: {r.get('detail', '')}")
    rep["result"] = "CERTIFIED" if not rep["problems"] else "NOT_CERTIFIED"
    # V46: what other files may call: the functions a project header declares
    if rep["result"] == "CERTIFIED" and replay is None:
        rep["exports"] = [{"name": irname(c), "mangled": c.mangled_name}
                          for k, c, _, _ in entries if k == "fn" and c.mangled_name in exports]
        plain = [[k, n, no_lines(e)] for k, n, e in program_items]
        summ = {"version": 1, "source": str(path), "program": plain, "exports": rep["exports"]}
        summ["digest"] = summary_digest(plain, rep["exports"])
        rep["summary_digest"] = summ["digest"]
        if summary_out is not None:
            write_if_changed(summary_out, json.dumps(summ, indent=0) + "\n")
    if emit_certificate is not None and rep["result"] == "CERTIFIED":
        evidence.write_certificate(emit_certificate, inputs, program, canonical_bytes, goose_bytes, ctx["islands"])
    if replay is not None and rep["result"] == "CERTIFIED":
        rep["translation_replayed"] = True
    return rep


_TOOL_DIGEST = {}

def tool_digest(goose: str, cxx: str) -> str:
    """V46: what the verdict depends on besides the file: the verifier itself (its Python
    files and the extracted checker), Goose, and the compiler."""
    import shutil
    k = (goose, cxx)
    if k not in _TOOL_DIGEST:
        h = hashlib.sha256()
        for f in sorted(HERE.glob("*.py")) + [TSCERT]:
            h.update(f.name.encode() + b"\0" + f.read_bytes() + b"\0")
        for exe in (goose, cxx):
            w = shutil.which(exe)
            h.update((w or exe).encode() + b"\0" + (Path(w).read_bytes() if w else b"missing") + b"\0")
        h.update(subprocess.run([cxx, "--version"], capture_output=True).stdout)
        _TOOL_DIGEST[k] = h.hexdigest()
    return _TOOL_DIGEST[k]

def certify_cached(path: Path, include: Path, goose: str, cxx="g++", flags=(), *, cache: Path | None,
                   summaries: Path | None = None, summary_out: Path | None = None, native=False) -> dict:
    """V46: certify(), or the stored verdict of an identical earlier run. The key covers the
    tools, the flags, and the preprocessed file (every header's text and name, through the
    compiler's -E with the same search flags). A stored verdict is used only if every summary
    it imported still has the digest it had, and every call it could not resolve still has
    no summary (so a summary that appears later is seen)."""
    def run():
        return certify(path, include, goose, cxx, flags, native=native, summaries=summaries, summary_out=summary_out)
    if cache is None:
        return run()
    nflags = normalize_flags(flags)
    user = [f for f in nflags if f.startswith(("-D", "-U", "-I", "-iquote", "-isystem", "-std="))]
    pre = subprocess.run([cxx, "-E", "-std=c++20", *user, "-I" + str(include), "-iquote", str(path.parent), str(path)],
                         capture_output=True)
    if pre.returncode != 0:
        return run()
    h = hashlib.sha256()
    for part in (tool_digest(goose, cxx), str(path), str(include), json.dumps(nflags), str(native),
                 "summaries" if summaries is not None else "no summaries"):
        h.update(part.encode() + b"\0")
    h.update(pre.stdout)
    entry = Path(cache) / (h.hexdigest() + ".json")
    exported = load_summaries(summaries) if summaries is not None else {}
    try:
        d = json.loads(entry.read_text())
        ok = all(exported.get(i["mangled"], {}).get("digest") == i["digest"] for i in d["rep"].get("imports", ())) \
            and not any(u in exported for u in d["rep"].get("unresolved", ()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        ok = False
    if ok:
        rep = dict(d["rep"], cached=True)
        if summary_out is not None and d.get("summary") is not None:
            write_if_changed(summary_out, d["summary"])
        return rep
    rep = run()
    summary = summary_out.read_text() if summary_out is not None and rep.get("result") == "CERTIFIED" \
        and summary_out.is_file() else None
    Path(cache).mkdir(parents=True, exist_ok=True)
    tmp = entry.with_suffix(".tmp%d" % os.getpid())
    tmp.write_text(json.dumps({"rep": rep, "summary": summary})); os.replace(tmp, entry)
    return rep

def report_text(source, r) -> str:
    """The report people read, in one shape whatever the verdict (V97): the verdict, what is not proved and why, what the
    proof leaves out, warnings, and what is proved. --json has all of it, and how each root was proved."""
    fr = r.get("functions") or {}
    ok, no, res = fr.get("proved", []), fr.get("open", []), r["result"]
    n = len(ok) + len(no)
    out = [f"{source}: {res}" + (f" ({len(ok)} of {n} functions proved)" if n else "") + (" (stored verdict)" if r.get("cached") else "")]
    if res == "ORDINARY": return out[0] + "\n  it uses no TopStack, so there is nothing to certify"
    def row(line, name, why): return f"    line {line}" + (f", {name}" if name else "") + ": " + why.replace("outside the certified subset: ", "not supported: ")
    rows, seen = [], set()
    for x in no:
        rows.append(row(x["at"], x["function"], x["why"])); seen |= {(x["at"], x["function"]), x["at"]}
    if res != "CERTIFIED":
        for x in r["roots"]:
            if x["status"] != "CERTIFIED" and (x["line"], x["function"]) not in seen and x["line"] not in seen:
                rows.append(row(x["line"], x["function"], x.get("detail") or x["status"])); seen |= {(x["line"], x["function"]), x["line"]}
        for p in r["problems"]:
            m = re.match(r"(?:\S+ )?line (\d+): (?:((?:[^:\s]|::)+): [A-Z_]+: )?(.*)", p, re.S)
            if m and int(m[1]) in seen: continue
            rows.append(row(m[1], m[2], m[3]) if m else "    " + p)
            if m: seen.add(int(m[1]))
    if rows: out += ["  not proved:"] + rows
    if (ts := r.get("tests")):                                        # V98, suggest.py
        k = len(ts); out.append(f"  with {'this test' if k == 1 else f'these {k} tests'} it certifies (tried on a copy; your file is as it was, and what to do when a test fails is up to you):")
        out += [f"    line {x['line']}{', ' * bool(x['function'])}{x['function']}: " + (f"`if ({x['test']}) return;` where {x['value']} comes in" if x["kind"] == "input" else f"`x = {x['value']}`, then the conversion inside `if ({x['test']})`" if x["kind"] == "cast" else f"`{x['test']}` in a variable of its own, before the statement" if x["kind"] == "own" else
                (f"`k = {re.sub(r'^[^[]*[[](.*)[]]$', chr(92) + '1', x['value'])}`, then " if "variable" in x["place"] else "") + f"`{x['test']}`" + (" in the condition" if "condition" in x["place"] else " before it")) for x in ts]
    if (oc := r.get("ordinary")) and oc["lines"] and res == "CERTIFIED":
        out.append(f"  not part of the proof: ordinary C++ at line{'s' if len(oc['lines']) > 1 else ''} " + ", ".join(map(str, oc["lines"][:20])) + (", ..." if len(oc["lines"]) > 20 else "") + ", which can still go wrong")
    if (un := r.get("virtual", {}).get("uncalled")) and res == "CERTIFIED":
        out.append("  not checked, because nothing calls it: " + ", ".join(f"{u['method']} (line {u['line']})" for u in un))
    for u in r.get("stale", ()): out.append(f"  warning: line {u['line']}: `{u['pointer']}` is used after it was deleted at line {u['deleted']}: safe, but it may be a newer object by then")
    if (sl := r.get("slot_checks")): out.append(f"  SlotArray stops the program at an empty, full or missing slot: line{'s' if len(sl) > 1 else ''} " + ", ".join(map(str, sl)))
    if ok: out.append("  proved" + ("" if res == "CERTIFIED" else ", as long as the rest of the program is right") + ": " + ", ".join(x["function"] for x in ok))
    if fr.get("note"): out.append("  " + fr["note"])
    if res != "CERTIFIED" and not n: out.append("  (--functions also tells which functions are proved; it can take a few minutes)")
    return "\n".join(out)

def function_report(path: Path, include: Path, goose: str, cxx, flags, rep: dict, quick=False) -> dict | None:
    """V96 (untrusted, advisory): by_function.py. It never changes the verdict. quick: only where it takes no further runs."""
    import by_function
    user = [f for f in normalize_flags(flags) if f.startswith(("-D", "-U", "-I", "-iquote", "-isystem", "-std="))]
    args = ["-std=c++20", *user, "-I" + str(include), *system_includes(cxx), "-iquote", str(path.parent)]
    def parse(f): return cl.Index.create().parse(str(f), args=args, options=cl.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    try:
        fr = by_function.report(certify, path, include, goose, cxx, flags, rep, parse, lambda sd, names: struct_probe(sd, names, include), quick=quick)
        own = {(x["function"], x["line"]): x.get("detail") or x["status"] for x in rep["roots"] if x["status"] == "NOT_PROVED"}
        for x in list((fr or {}).get("proved", ())):       # V98: a function with an open line of its own (a virtual method's has another name in the copy)
            if (x["function"], x["line"]) in own:
                fr["proved"].remove(x); fr["open"].append({**x, "at": x["line"], "why": own[(x["function"], x["line"])]})
        return fr
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as e:
        return {"proved": [], "open": [], "note": f"no report by function: {e}"} if not os.environ.get("TOPSTACK_DEBUG") else (_ for _ in ()).throw(e)

def enough_tests(path: Path, include: Path, goose: str, cxx, flags, rep: dict):
    """V98 (untrusted, advisory): suggest.py. It never changes the verdict."""
    import suggest
    user = [f for f in normalize_flags(flags) if f.startswith(("-D", "-U", "-I", "-iquote", "-isystem", "-std="))]
    args = ["-std=c++20", *user, "-I" + str(include), *system_includes(cxx), "-iquote", str(path.parent)]
    try: return suggest.enough(certify, path, include, goose, cxx, flags, rep, lambda f: cl.Index.create().parse(str(f), args=args))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, subprocess.TimeoutExpired) as e:
        if os.environ.get("TOPSTACK_DEBUG"): raise
        return None

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path)
    repo_include = HERE.parent / "include"          # the TopStack checkout this verifier is in
    p.add_argument("--include", type=Path, required=not (repo_include / "topstack").is_dir(),
                   default=repo_include if (repo_include / "topstack").is_dir() else None,
                   help="TopStack's include directory (default: ../include)")
    p.add_argument("--goose", default="goose")
    p.add_argument("--cxx", default="g++")
    p.add_argument("--keep", type=Path, help="keep the S-expression, printed C++ and Goose mirror here")
    proof = p.add_mutually_exclusive_group()
    proof.add_argument("--emit-certificate", type=Path, help="write a V18 translation certificate")
    proof.add_argument("--replay-certificate", type=Path, help="recheck a V18 certificate without lowering C++")
    p.add_argument("--summaries", type=Path, help="V46: read the summaries of other certified files here, so certified "
                   "code may call their roots")
    p.add_argument("--summary-out", type=Path, help="V46: write this file's summary (its checked program and exported roots)")
    p.add_argument("--cache", type=Path, help="V46: reuse the verdict of an identical earlier run stored here")
    p.add_argument("--functions", action="store_true", help="where a file is refused for code outside the subset, also find out which "
                   "functions are proved: it certifies copies of the file, which can take a few minutes (V96)")
    p.add_argument("--json", action="store_true")
    p.add_argument("flags", nargs="*", help="the compile command's flags (after --)")
    # Everything after `--` is the compiler's. Python before 3.13 refuses it when an option stands between the file and `--`.
    args = sys.argv[1:]
    cut = args.index("--") if "--" in args else len(args)
    a = p.parse_args(args[:cut])
    a.flags += args[cut + 1:]
    wants_certificate = a.emit_certificate is not None or a.replay_certificate is not None
    try:
        if wants_certificate:
            from topstack_launcher import DRIVER_ENV
            overrides = [key for key in DRIVER_ENV if os.environ.get(key)]
            if overrides:
                raise evidence.EvidenceError("compiler environment overrides: " + ", ".join(overrides))
        replay = evidence.read_certificate(a.replay_certificate) if a.replay_certificate else None
        if a.cache is not None and not wants_certificate and a.keep is None:
            r = certify_cached(a.source.resolve(), a.include.resolve(), a.goose, a.cxx, a.flags, cache=a.cache.resolve(),
                               summaries=a.summaries.resolve() if a.summaries else None,
                               summary_out=a.summary_out.resolve() if a.summary_out else None)
        else:
            r = certify(a.source.resolve(), a.include.resolve(), a.goose, a.cxx, a.flags, a.keep,
                        native=wants_certificate, replay=replay, emit_certificate=a.emit_certificate,
                        summaries=a.summaries.resolve() if a.summaries else None,
                        summary_out=a.summary_out.resolve() if a.summary_out else None)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        r = {"result": "NOT_CERTIFIED", "roots": [], "problems": [str(exc)]}
    if r["result"] in ("CERTIFIED", "NOT_CERTIFIED") and not r.get("cached"):
        r["functions"] = function_report(a.source.resolve(), a.include.resolve(), a.goose, a.cxx, a.flags, r, quick=not a.functions)
        if (tests := enough_tests(a.source.resolve(), a.include.resolve(), a.goose, a.cxx, a.flags, r)): r["tests"] = tests
    print(json.dumps(r, indent=1) if a.json else report_text(a.source, r))
    return 0 if r["result"] in ("CERTIFIED", "ORDINARY") else 1

if __name__ == "__main__":
    sys.exit(main())

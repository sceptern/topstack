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
import argparse, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
from clang import cindex as cl
from clangutil import K, kids as _kids, system_includes, walk, topstack_node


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
import translation_evidence as evidence

HERE = Path(__file__).resolve().parent
TSCERT = HERE / "certified" / "ocaml" / "tscert"
# Library configuration macros that only switch on extra checks or change paging behaviour.
CONFIG_MACROS = r"(NDEBUG|TOPSTACK_NO_HUGE_PAGES|TOPSTACK_PREFAULT|TOPSTACK_PREFAULT_WINDOW=\d+|TOPSTACK_NO_FAIL|TOPSTACK_CHECKED_REFS|TOPSTACK_POOL_CHECKS(=[01])?)"
ALLOWED_FLAGS = re.compile(r"-D" + CONFIG_MACROS + r"|-U" + CONFIG_MACROS + r"|-I.+|-isystem.+|-std=(c|gnu)\+\+(20|23|2a|2b)|-O[0-3sz]?|-g\d?|-W[\w=-]*|-f(no-)?(exceptions|rtti|PIC|pic|PIE|pie|wrapv|trapv|stack-clash-protection|fp-contract=(off|on|fast)|rounding-math|sanitize=[\w,-]+|sanitize-trap=[\w,-]+|diagnostics[\w=-]*|stack-protector[\w-]*)|-pthread|-m64|-c|-o.+|-MD|-MMD|-MF.+|-MT.+")
PINS = json.loads((HERE / "certified" / "topstack_pins.json").read_text())["sha256"]

def normalize_flags(flags):
    """Join split options (`-I dir`, `-o file`, ...) so each flag is one string."""
    out, it = [], iter(flags)
    for f in it:
        if f in ("-I", "-isystem", "-D", "-U", "-o", "-MF", "-MT", "-include", "-imacros"):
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


def check_headers(tu, include):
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
        for node in tu.cursor.walk_preorder():
            loc = node.location.file
            if loc is None:
                continue
            if loc.name not in locations:
                locations[loc.name] = Path(loc.name).resolve()
            path = locations[loc.name]
            if path in project:
                nodes[path].append(node)
    for path in sorted(project):
        problems.extend(header_rules(path, nodes[path], include))
    return headers, problems


def directive_rules(path, *, header):
    raw = path.read_text()
    problems = []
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
        else:
            where = " in a project header of a certified file" if header else " (conditional compilation could differ between compilers)"
            problems.append(f"{path.name} line {i}: #{d} is not allowed{where}")
    return problems


def file_level_ok(path: Path, tu, flags) -> list[str]:
    problems = directive_rules(path, header=False)
    for f in flags:
        if not ALLOWED_FLAGS.fullmatch(f):
            problems.append(f"compile flag {f!r} is not allowed on the certified path")
    for t in tu.get_tokens(extent=tu.cursor.extent):
        if t.location.file and t.location.file.name == str(path) and t.kind == cl.TokenKind.IDENTIFIER and reserved(t.spelling):
            problems.append(f"line {t.location.line}: {t.spelling!r} is a reserved name"); break
    for c in tu.cursor.walk_preorder():
        if not in_file(c, path): continue
        if c.kind == K.NAMESPACE and c.spelling == "topstack":
            problems.append(f"line {c.location.line}: declarations in namespace topstack")
        if c.kind in (K.USING_DIRECTIVE, K.USING_DECLARATION) and c.semantic_parent is not None \
                and c.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE):
            problems.append(f"line {c.location.line}: using-directives and using-declarations at namespace scope could change which function a call means")
    return problems


def header_rules(path, nodes, include):
    """Check ordinary header code and decline TopStack bodies outside the certified source."""
    problems = directive_rules(path, header=True)
    for node in nodes:
        line = node.location.line
        if topstack_node(node, include):
            problems.append(f"{path}:{line}: TopStack use in a project header is not certified")
            break
        if node.kind == K.NAMESPACE and node.spelling in ("topstack", "std"):
            problems.append(f"{path}:{line}: declarations in namespace {node.spelling}")
        if reserved(node.spelling) or node.spelling == "_Pragma":
            problems.append(f"{path}:{line}: reserved name {node.spelling!r}")
        if node.kind in (K.USING_DIRECTIVE, K.USING_DECLARATION) and node.semantic_parent is not None \
                and node.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE):
            problems.append(f"{path}:{line}: namespace-scope using")
    return problems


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


def record_name(node):
    ref = node.referenced
    return ref.spelling if ref is not None else node.spelling


def name_rules(path: Path, tu, certified_names: set[str]) -> list[str]:
    """A call `f(...)` in a certified function means the file's own `f`: no overloads, no
    default arguments on certified functions, and no function of the same name in the
    global namespace or namespace topstack (argument-dependent lookup)."""
    problems = []
    seen: dict[str, str] = {}
    for c in source_declarations(path, tu):
        if c.kind != K.FUNCTION_DECL:
            continue
        ty = c.type.get_canonical().spelling
        if seen.setdefault(c.spelling, ty) != ty and c.spelling in certified_names:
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
    others = {c.spelling for c in tu.cursor.walk_preorder()
              if c.kind in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE) and not in_file(c, path) and reachable(c)}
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
    for c in tu.cursor.walk_preorder():
        if c.spelling not in astcmp.STD_TYPEDEFS or not c.kind.is_declaration(): continue
        if not in_system(c):
            problems.append(f"line {c.location.line}: {c.spelling} is a standard integer type name; declare nothing with it")
        elif c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) and scope_ok(c):
            got = c.underlying_typedef_type.get_canonical().spelling
            if got != astcmp.STD_TYPEDEFS[c.spelling]:
                problems.append(f"{c.spelling} is {got} here, not {astcmp.STD_TYPEDEFS[c.spelling]} (not an LP64 target?)")
    return problems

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
    for c in tu.cursor.walk_preorder():
        loc = c.location.file
        if loc is None:
            continue
        if loc.name not in location_paths:
            location_paths[loc.name] = str(Path(loc.name).resolve())
        file = location_paths[loc.name]
        if file not in ordinary_files or (file == str(path) and inside(c)):
            continue
        if topstack_node(c, include):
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
    while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(c)) == 1:
        c = kids(c)[0]
    return c

def deep(c):
    """Strip implicit wrappers, including the ones around a temporary."""
    c = strip(c)
    while c.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR) and len(kids(c)) == 1 and c.spelling in ("", c.type.spelling):
        c = strip(kids(c)[0])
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
    for t in c.get_tokens():
        if t.extent.start.offset >= end and t.spelling in ("->", "."):
            return t.spelling
    raise NotCertifiable("member access")

TPARAMS: dict = {}     # V21: inside a template, "type-parameter-0-i" -> the parameter's name
DEP_ARGS: dict = {}    # V23: inside a template, a type parameter -> the structs it is instantiated with
LAM_AT: dict = {}      # V24: a lambda's type -> (the free function it is in, its variable)
STMPLS: dict = {}      # V24: certified struct templates, by name -> their parameter kinds ("type"/scalar atom)
SINSTS: dict = {}      # V24: struct template name -> {instantiation key tuple: instance name}
STRUCT_CURSORS: dict = {}   # V23: the certified structs, by name

def ctype(t) -> str:
    s = t.get_canonical().spelling.replace("(anonymous namespace)::", "").replace(" ", "").replace("struct", "")
    for k, v in TPARAMS.items():
        s = s.replace(k, v)
    if TPARAMS:                            # a dependent TopStack type is spelled without its namespace
        s = re.sub(r"(?<![\w:])(GrowBuf|SlotPool|RecordBuf)<", r"topstack::\1<", s)
    if STMPLS:                             # V24: an instance of a struct template, as Coq names it
        s = re.sub(r"(?<![\w:])(\w+)<([^<>]*)>", sinst_norm, s)
    return s

def sinst_norm(m) -> str:
    """V24: `S<a,b>` for a struct template S: its arguments spelled as Coq prints them
    (spaces as ~), and the instantiation recorded."""
    base, args = m[1], m[2].split(",")
    if base not in STMPLS: return m[0]
    kinds = STMPLS[base]
    if len(args) != len(kinds): return m[0]
    out, key = [], []
    for k, a in zip(kinds, args):
        if k == "type" and a in SCAL:
            out.append(CTY[SCAL[a]].replace(" ", "~")); key.append(f"(type {SCAL[a]})")
        elif k != "type" and re.fullmatch(r"-?\d+[uUlL]*", a):
            v = lit_value(a.lstrip("-")) * (-1 if a.startswith("-") else 1)
            out.append(str(v)); key.append(f"(val {v})")
        else:
            return m[0]
    name = f"{base}<{','.join(out)}>"
    SINSTS.setdefault(base, {})[tuple(key)] = name
    return name

def is_sname(t: str) -> bool:
    """A struct's name: an identifier, or (V24) an instance of a struct template."""
    return bool(re.fullmatch(r"[A-Za-z_]\w*", t)) or (bool(re.fullmatch(r"(\w+)<[^<>]*>", t)) and t.split("<")[0] in STMPLS)

def struct_of(c) -> str:
    """V24: the struct a method belongs to: its name, or its instance's name."""
    if c.kind == K.CLASS_TEMPLATE: return c.spelling
    n = ctype(c.type)
    return n if "<" in n else c.spelling

# V21: the C++ spelling of a scalar atom, as Coq's cty prints it (template instance names)
CTY = {"int": "int", "char": "char", "u32": "unsigned", "i64": "long long", "u64": "unsigned long long",
       "bool": "bool", "f32": "float", "f64": "double", "i8": "signed char", "u8": "unsigned char",
       "i16": "short", "u16": "unsigned short"}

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
        "short": "i16", "unsignedshort": "u16", "signedchar": "i8", "unsignedchar": "u8"}   # V15

def elem(s: str) -> str:
    if s in SCAL: return SCAL[s]
    if is_sname(s): return s
    raise NotCertifiable(f"element type {s}")

def lit_value(tok: str) -> int:
    t = tok.rstrip("uUlL").replace("'", "")
    if re.fullmatch(r"0[0-7]+", t): return int(t, 8)
    return int(t, 0)

RET = r"return(false)?;?"

def is_ret(c):
    """`return;` or `return false;`, with or without braces."""
    if c.kind == K.COMPOUND_STMT and len(kids(c)) == 1: c = kids(c)[0]
    return c.kind == K.RETURN_STMT and re.fullmatch(RET, "".join(ts(c))) is not None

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

    def is_null(self, c): return deep(c).kind == K.CXX_NULL_PTR_LITERAL_EXPR

    def is_ptr(self, c):
        c = strip(c)
        return c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and ctype(c.type).endswith("*")

    def cond(self, c):
        """A condition: a pointer means `p != nullptr`."""
        c = strip(c)
        if self.is_ptr(c): return f"(notnull {self.name(c)})"
        return self.expr(c)

    def expr(self, c):
        if DFLT and isinstance(c, cl.Cursor) and c in DFLT: c = DFLT[c]           # V25: a default argument
        c = strip(c); k = c.kind; ks = kids(c)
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
            return f"(cast {SCAL[t]} {self.expr(sub[0])})"
        if k == K.CONDITIONAL_OPERATOR:                                             # V25: c ? a : b
            t = plain_ty(ctype(c.type))
            if t not in SCAL: raise NotCertifiable(f"a conditional of type {t}")
            cc, a, b = ks
            return f"(cond {SCAL[t]} {self.cond(cc)} {self.expr(a)} {self.expr(b)})"
        sa = self.safe_access(c)                                                    # V22
        if sa is not None:
            return f"(sderef {sa[1]})" if sa[0] == "sderef" else f"(pat {sa[1]} {sa[2]} {sa[3]})"
        if k == K.CALL_EXPR and c.spelling == "empty" and not list(c.get_arguments()):      # V22: RecordBuf
            mref = strip(kids(c)[0])
            if mref.kind == K.MEMBER_REF_EXPR and kids(mref) and deep(kids(mref)[0]).spelling in self.recbufs:
                return f"(empty {deep(kids(mref)[0]).spelling})"
        if k == K.CALL_EXPR and c.spelling == "alive" and not list(c.get_arguments()):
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
        if k == K.CALL_EXPR and c.spelling == "bytes" and not list(c.get_arguments()):   # V26: an offset
            mref = strip(kids(c)[0])
            if mref.kind != K.MEMBER_REF_EXPR or not kids(mref) or strip(kids(mref)[0]).kind != K.DECL_REF_EXPR \
                    or strip(kids(mref)[0]).spelling not in self.recbufs:
                raise NotCertifiable("bytes() of a RecordBuf, for read_at")
            self.site += 1
            return f"(xcall {self.site} $recat (var {strip(kids(mref)[0]).spelling}))"
        if k == K.CALL_EXPR and c.spelling == "size" and not list(c.get_arguments()):
            mref = strip(kids(c)[0])
            if mref.kind != K.MEMBER_REF_EXPR or not kids(mref): raise NotCertifiable("size form")
            return f"(size {self.name(kids(mref)[0])})"
        if k == K.CHARACTER_LITERAL:
            lit = ts(c)[0]
            if not re.fullmatch(r"'[^'\\]'", lit): raise NotCertifiable(f"character literal {lit}")
            return f"(chr {ord(lit[1])})"
        if k == K.UNARY_OPERATOR:
            op = ts(c)[0]
            if op == "-" and strip(ks[0]).kind == K.INTEGER_LITERAL:
                return self.num(strip(ks[0]), "-")
            if op == "-" and strip(ks[0]).kind == K.FLOATING_LITERAL:
                return self.flt(strip(ks[0]), "-")
            if op == "!": return f"(not {self.cond(ks[0])})"
            if op == "*": return f"(deref {self.name(ks[0])})"
            if op == "-": return f"(neg {self.expr(ks[0])})"                # V13
            if op == "~": return f"(compl {self.expr(ks[0])})"
            raise NotCertifiable(f"unary {op}")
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
                return f"(notnull {self.name(p)})" if op == "!=" else f"(not (notnull {self.name(p)}))"
            rhs = strip(b)
            def size_of(x):
                x = strip(x)
                if x.kind == K.CALL_EXPR and x.spelling == "size" and not list(x.get_arguments()) and kids(x):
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
                and c.referenced.spelling in self.fns:            # a nested (pure) call
            s = self.site; self.site += 1
            return f"(xcall {s} {c.referenced.spelling} {' '.join(self.xarg(p, a) for p, a in zip(c.referenced.get_arguments(), c.get_arguments()))})"
        if k == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.FUNCTION_DECL \
                and c.referenced.spelling in self.tmpls and c.referenced.get_num_template_arguments() > 0:   # V21
            g = self.tmpl_name(c.referenced)
            s = self.site; self.site += 1
            return f"(xcall {s} {g} {' '.join(self.lam_arg(a) or self.expr(a) for a in c.get_arguments())})"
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
        return f"(ptrof {self.name(deep(c))})"

    def flat_values(self, init_list):
        out = []
        for y in kids(init_list):
            sub = next((x for x in y.walk_preorder() if x.kind == K.INIT_LIST_EXPR), None)
            yt = ctype(y.type)
            if sub is not None and yt in self.structs: out += self.flat_values(sub)
            elif yt.endswith("*") or self.is_null(y): out.append(self.ptrval(y))
            else: out.append(self.expr(y))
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
            if not self.scopes: raise NotCertifiable("topstack::make without an open Scope")
            return self.scopes[-1], self.arg_values(init.get_arguments())
        if init.kind == K.CALL_EXPR and init.spelling in ("make", "push"):
            mref = strip(kids(init)[0])
            obj = strip(kids(mref)[0]) if kids(mref) else None
            if obj is None or obj.kind == K.CXX_THIS_EXPR:
                if self.this is None: raise NotCertifiable("allocation form")
                return "this." + mref.spelling, self.arg_values(init.get_arguments())
            return self.name(obj), self.arg_values(init.get_arguments())
        raise NotCertifiable("allocation form")

    def args(self, params, args):
        out = []
        params = list(params); args = list(args)
        if len(params) != len(args): raise NotCertifiable("argument count")
        for p, a in zip(params, args):
            pt = plain_ty(ctype(p.type))
            if pt in SCAL: out.append(f"(exp {self.expr(a)})")
            elif FNPTR.fullmatch(pt): out.append(f"(exp {self.fp_value(a)})")              # V23
            elif pt in self.structs: out.append(f"(name {self.name(obj_src(a))})")   # V14: a struct by value
            elif pt.endswith("*") and self.is_null(a): out.append("(null)")
            else: out.append(f"(name {self.name(a)})")
        return out

    def tmpl_name(self, ref):
        """V21: a call of a template's specialization: its instance name, recorded."""
        n = ref.get_num_template_arguments()
        args, keys = [], []
        for i in range(n):
            kd = ref.get_template_argument_kind(i)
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
        INSTS.setdefault(ref.spelling, {})[tuple(keys)] = True
        return (ref.spelling + "<" + ", ".join(args) + ">").replace(" ", "~")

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
            if x.referenced.spelling not in self.fns: raise NotCertifiable("a function pointer to a function of the file")
            return f"(var &{x.referenced.spelling})"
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
        if c.kind != K.CALL_EXPR or c.referenced is None: return False
        ref = c.referenced
        if ref.kind == K.FUNCTION_DECL:
            return ref.spelling in self.fns or (ref.spelling in self.tmpls and ref.get_num_template_arguments() > 0)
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
        if ref.kind == K.FUNCTION_DECL and ref.spelling in self.tmpls and ref.get_num_template_arguments() > 0:
            callee = f"(free {self.tmpl_name(ref)})"
            params = list(ref.get_arguments()); cargs = list(call.get_arguments())
            if len(params) != len(cargs): raise NotCertifiable("argument count")
            out = [f"(name {la[5:-1]})" if (la := self.lam_arg(a)) else self.args([p], [a])[0] for p, a in zip(params, cargs)]   # V24
            s = self.site; self.site += 1
            return f"(call {s} {callee} {dst} {' '.join(out)})"
        if ref.kind == K.FUNCTION_DECL and ref.spelling in self.fns:
            callee = f"(free {ref.spelling})"
            params = self.fns[ref.spelling].get_arguments()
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
            callee = f"(meth {struct_of(ref.semantic_parent)} {obj} {ref.spelling})"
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

    def lvalue(self, lhs_s):
        """(read, write) for an assignment target: its current value, and a function
        from a new value to the item."""
        if lhs_s.kind == K.UNARY_OPERATOR and ts(lhs_s)[0] == "*":
            p = self.name(kids(lhs_s)[0])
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
                return ["(fail)"], 0
            if k == "helper":                            # false: failure; true: an early success (V14)
                if t.rstrip(";") == "returnfalse": return ["(fail)"], 0
                if t.rstrip(";") == "returntrue": return ["(ret (null))"], 0
                raise NotCertifiable("a bool success helper returns true or false")
            if k in ("void", "ctor", "dtor"):
                if ex: raise NotCertifiable("return value")
                return ["(ret (null))"], 0
            if not ex: raise NotCertifiable("a value function returns a value")
            if k.startswith("(ptr"):
                return ["(ret (null))" if self.is_null(ex[0]) else f"(ret (name {self.name(deep(ex[0]))}))"], 0
            if k.startswith("(obj"):
                return [f"(ret (name {self.name(obj_src(ex[0]))}))"], 0
            return [f"(ret (exp {self.expr(ex[0])}))"], 0
        if c.kind in (K.BREAK_STMT, K.CONTINUE_STMT):
            return ["(break)" if c.kind == K.BREAK_STMT else "(continue)"], 0
        if c.kind == K.NULL_STMT:
            return [], 0
        if c.kind == K.COMPOUND_STMT:
            raise NotCertifiable("a nested block")
        if c.kind == K.DECL_STMT:
            ds = kids(c)
            if len(ds) != 1 or ds[0].kind != K.VAR_DECL: raise NotCertifiable("one declaration per statement")
            d = ds[0]; ty = plain_ty(ctype(d.type)); n = d.spelling
            init = self.init_of(d); out = []; extra = 0
            mk = deep(init[-1]) if init else None
            if mk is not None and mk.kind == K.CALL_EXPR and mk.spelling == "mark" and kids(mk) \
                    and kids(strip(kids(mk)[0])) and strip(kids(strip(kids(mk)[0]))[0]).spelling in self.recbufs:   # V21
                o = strip(kids(strip(kids(mk)[0]))[0]).spelling                                         # V22
                return [f"(recmark {o} {n} ({' '.join(self.recbufs[o])}))"], 0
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
            elif ty.endswith("&") and init:                                                                   # V21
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
            elif ty in SCAL:
                st = SCAL[ty]
                if not init:                                        # V25: T x; assigned before any read
                    self.names.add(n)
                    return [f"(var {st} {n} (var $uninit))"], 0
                if self.is_call(init[-1]): out.append(self.call(init[-1], f"(var {st} {n})"))
                else: out.append(f"(var {st} {n} {self.cond(init[-1]) if st == 'bool' else self.expr(init[-1])})")
            elif ty.endswith("*"):
                extra = self.ptr_decl(elem(ty[:-1]), n, init, i, stmts, out)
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
                if inner is not None and inner.kind == K.CALL_EXPR and inner.spelling == "push":
                    o, vs = self.alloc(inner); return [f"(push {o} {' '.join(vs)})"], 0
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
            if len(ini) == 1 and strip(ini[0]).kind == K.INTEGER_LITERAL:
                s0 = int(self.num(strip(ini[0]), "")[len("(num "):-1]) if self.num(strip(ini[0]), "").startswith("(num ") else 0
            skip = f"(if (lt (var {k}) (num {s0})) ((continue) (continue)) ()) " if s0 >= 1 else ""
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
                if r.kind == K.CXX_NULL_PTR_LITERAL_EXPR: return [f"(ptrsetnull {et} {b})"], 0
                if r.kind == K.UNARY_OPERATOR and "".join(ts(r)).startswith("&"):          # V23
                    raise NotCertifiable("a pointer to a local is set once, where it is declared "
                                         "(`T* p = &x;`), and never re-pointed")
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
            read, write = self.lvalue(strip(lhs))
            return [write(f"({OPS[op]} {read} {self.expr(rhs)})")], 0
        if cc.kind == K.UNARY_OPERATOR and ("++" in ts(cc)[:1] + ts(cc)[-1:] or "--" in ts(cc)[:1] + ts(cc)[-1:]):
            op = "add" if "++" in ts(cc)[:1] + ts(cc)[-1:] else "sub"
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
        if cc.kind == K.CALL_EXPR and cc.spelling in ("free", "free_index"):        # V15: SlotPool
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
        if cc.kind == K.CALL_EXPR and cc.spelling in ("truncate", "clear"):
            mref = strip(kids(cc)[0])
            if not kids(mref): raise NotCertifiable("truncate/clear form")
            obj = self.name(kids(mref)[0])
            return [f"(trunc {obj} {self.expr(list(cc.get_arguments())[-1])})" if cc.spelling == "truncate" else f"(clear {obj})"], 0
        if self.is_call(cc):
            return [self.call(cc, "none")], 0
        if TPARAMS and cc.kind == K.CALL_EXPR and cc.referenced is None:
            raise NotCertifiable("a template's body calls something that depends on its type parameters "
                                 "(a member of a T-typed value, or an overloaded function): outside the subset")
        if cc.kind == K.CALL_EXPR and cc.spelling in ("push", "make"):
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
                                                                         or plain_ty(ctype(x.type)).rstrip("&") in DEP_ARGS):
                return False
            if x.kind == K.MEMBER_REF_EXPR and self.this is not None and (not kids(x) or strip(kids(x)[0]).kind == K.CXX_THIS_EXPR):
                return False
            if x.kind == K.TYPE_REF and record_name(x) in self.objects:
                return False
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling in self.fns:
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
    if t.endswith("&") and t[:-1] in SCAL: return f"(ref {SCAL[t[:-1]]} {n})"
    if t.startswith("topstack::GrowBuf<") and t.endswith(">&"): return f"(buf {elem(t[18:-2])} {n})"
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
FACTORIES: dict = {}    # V21: certified closure factories, by name
INSTS: dict = {}        # V21: template name -> {instantiation key tuple: True}
GLOBAL_NAMES: set = set()   # V21: certified globals

def fn_key(f) -> str:
    """A free function's name, or S::m for a method."""
    return f"{f.semantic_parent.spelling}::{f.spelling}" if f.kind == K.CXX_METHOD else f.spelling

def bool_predicates(cert, cert_structs) -> set:
    fns = list(cert) + [m for sd in cert_structs for m in kids(sd) if m.kind == K.CXX_METHOD]
    bools = {fn_key(f) for f in fns if f.result_type.get_canonical().spelling == "bool"}
    tested = set()                     # calls in `if (!f(...)) return ...;`
    for owner in list(cert) + list(cert_structs):
        for x in owner.walk_preorder():
            if x.kind == K.IF_STMT:
                ks = kids(x); cond = strip(ks[0]) if ks else None
                if cond is not None and cond.kind == K.UNARY_OPERATOR and ts(cond)[:1] == ["!"]:
                    inner = deep(kids(cond)[0])
                    body = body_of(ks[1]) if len(ks) > 1 else []
                    if inner.kind == K.CALL_EXPR and len(body) == 1 and body[0].kind == K.RETURN_STMT and len(ks) == 2:
                        tested.add((inner.extent.start.line, inner.extent.start.column))
    preds = set()
    for owner in fns:
        for x in owner.walk_preorder():
            if x.kind == K.CALL_EXPR and x.referenced is not None \
                    and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and fn_key(x.referenced) in bools \
                    and (x.extent.start.line, x.extent.start.column) not in tested:
                preds.add(fn_key(x.referenced))
            if x.kind == K.RETURN_STMT and fn_key(owner) in bools \
                    and "".join(ts(x)).rstrip(";") not in ("returntrue", "returnfalse"):
                preds.add(fn_key(owner))
    return preds

def ret_kind(rt: str, called_void: bool, pred: bool = False) -> str:
    rt = rt.replace(" ", "").replace("struct", "")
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
    if fn.kind == K.FUNCTION_DECL and not TPARAMS: p.owner = fn.spelling         # V24
    p.names |= {a.spelling for a in kids(fn) if a.kind == K.TEMPLATE_NON_TYPE_PARAMETER}
    if fn.semantic_parent is not None and fn.semantic_parent.kind == K.CLASS_TEMPLATE:          # V24
        p.names |= {a.spelling for a in kids(fn.semantic_parent) if a.kind == K.TEMPLATE_NON_TYPE_PARAMETER}
    for a in kids(fn):                                                     # V23: function pointer parameters
        if a.kind == K.PARM_DECL and (sg := fnptr_sig(plain_ty(ctype(a.type)))) is not None:
            p.fps[a.spelling] = sg
    # V21: the functions each function pointer of this body is ever set to
    def fnames(x):
        return [y.referenced.spelling for y in x.walk_preorder() if y.kind == K.DECL_REF_EXPR and y.referenced is not None
                and y.referenced.kind == K.FUNCTION_DECL]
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
        stmts = stmts[:-1]
    items = p.block(stmts, top=True)
    r = ""
    if ret is not None:
        if kind.startswith("(ptr"):
            r = " (ret (null))" if p.is_null(ret) else f" (ret (name {p.name(deep(ret))}))"
        elif kind.startswith("(obj"):
            r = f" (ret (name {p.name(obj_src(ret))}))"
        else:
            r = f" (ret (exp {p.expr(ret)}))"
    return f"({' '.join(items)})" + r

def fn_sexp(fn, ctx) -> str:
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
    kind = ret_kind(fn.result_type.get_canonical().spelling, fn.spelling in ctx["called"], fn.spelling in ctx["preds"])
    params = [param_sexp(p) for p in fn.get_arguments()]
    return f"(fn {fn.spelling} {kind} (params {' '.join(params)}) {body_sexp(fn, kind, ctx)})"

def tmpl_sexp(t, ctx) -> str:
    """V21: (tmpl (tparams (type T) (val int N) ...) FN (insts ARGS...)): the pattern, with a
    type parameter written as its name (a struct name to the reader) and a value parameter
    as a variable."""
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
        # V23: the structs each type parameter is instantiated with (for x.m() on a T value)
        DEP_ARGS.clear()
        tnames = [k.spelling for k in kids(t) if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)]
        for key in INSTS.get(t.spelling, {}):
            for tn, a in zip(tnames, key):
                m = re.fullmatch(r"\(type (\w+)\)", a)
                if m and m[1] in STRUCT_CURSORS: DEP_ARGS.setdefault(tn, []).append(m[1])
        for tn in list(DEP_ARGS):
            if any(re.fullmatch(r"\(type (\w+)\)", key[tnames.index(tn)]) and
                   re.fullmatch(r"\(type (\w+)\)", key[tnames.index(tn)])[1] not in STRUCT_CURSORS
                   for key in INSTS.get(t.spelling, {})):
                raise NotCertifiable(f"{tn} stands for both structs and scalar types")
        kind = ret_kind(ctype(t.result_type), True, t.spelling in ctx["preds"])
        if kind == "root": kind = "void"
        ps = [param_sexp(p) for p in kids(t) if p.kind == K.PARM_DECL]
        fn = f"(fn {t.spelling} {kind} (params {' '.join(ps)}) {body_sexp(t, kind, ctx)})"
    finally:
        TPARAMS.clear(); DEP_ARGS.clear()
        for a in added: SCAL.pop(a, None)
    insts = " ".join("(" + " ".join(key) + ")" for key in INSTS.get(t.spelling, {}))
    return f"(tmpl (tparams {' '.join(params)}) {fn} (insts {insts}))"

def stmpl_sexp(t, ctx) -> str:
    """V24: (stmpl (tparams (type T) (val int N) ...) STRUCT (insts ARGS...)): a struct
    template's pattern, a type parameter written as its name and a value one as a variable."""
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
    toks = ts(g)
    spell = 1 if toks[:2] == ["static", "const"] else 2 if toks[:1] == ["constexpr"] else 0 if toks[:1] == ["static"] \
        else 3 if toks[:1] == ["const"] else None
    if spell is None: raise NotCertifiable(f"global {g.spelling}: static, static const, const or constexpr")
    t = plain_ty(ctype(g.type))
    # V23: static topstack::GrowBuf<T> g;  and  static S g;  (default-constructed, no initializer)
    m = re.fullmatch(r"topstack::GrowBuf<(.+)>", t)
    if m or (re.fullmatch(r"[A-Za-z_]\w*", t) and t not in SCAL):
        if spell != 0: raise NotCertifiable(f"global {g.spelling}: a GrowBuf or object global is declared static (not const)")
        name_at = toks.index(g.spelling) if g.spelling in toks else -1
        if name_at < 0 or toks[name_at + 1:] not in ([], [";"]):
            raise NotCertifiable(f"global {g.spelling}: a GrowBuf or object global has no initializer")
        if m: return f"(global 4 mut {elem(m[1])} {g.spelling} (num 0))"
        return f"(global 5 mut {t} {g.spelling} (num 0))"
    if t not in SCAL: raise NotCertifiable(f"global {g.spelling} of a scalar type")
    init = [x for x in kids(g) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
    if len(init) != 1: raise NotCertifiable(f"global {g.spelling} has one initializer")
    return f"(global {spell} {'mut' if written else 'const'} {SCAL[t]} {g.spelling} {Parser({}, 'void').expr(init[0])})"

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
    for f in kids(sd):
        if f.kind == K.CXX_BASE_SPECIFIER: continue
        if f.kind in (K.CXX_METHOD, K.DESTRUCTOR) and f.is_virtual_method():
            raise NotCertifiable("a virtual function")
        if f.kind == K.FIELD_DECL:
            t = ctype(f.type)
            init = [x for x in kids(f) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if init and init[-1].kind == K.INIT_LIST_EXPR and len(kids(init[-1])) == 1: init = [kids(init[-1])[0]]
            if t in SCAL:
                if not init: raise NotCertifiable("a scalar field needs an initializer")
                fields.append(f"(scalar {SCAL[t]} {f.spelling} {Parser({}, 'void').expr(init[-1])})")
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
            methods.append(f"(fn {f.spelling} {kind} (params {' '.join(params)}) {body_sexp(f, kind, ctx, sd.spelling, names)})")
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
    parts = [f"(fields {' '.join(fields)})"] + ([ctor] if ctor else []) + ([dtor] if dtor else []) \
            + ([f"(methods {' '.join(methods)})"] if methods else [])
    return f"(struct {sd.spelling} {' '.join(parts)})"

# ---------------------------------------------------------------- pipeline
def certified_sets(fns, structs, include, *, require_named=False, island_spans=()):
    """The certified functions: those that use TopStack, and the file functions they (or
    the certified structs' methods) call. The certified structs: those that use
    TopStack, and the file structs certified code names."""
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
                        and x.referenced.get_usr() not in cert:          # V21: also a function's address
                    cert.add(x.referenced.get_usr()); changed = True
                if x.kind == K.TYPE_REF:
                    if any(begin <= x.location.offset < end for begin, end in island_spans):
                        continue
                    n = x.spelling.replace("struct ", "").replace("class ", "").replace("(anonymous namespace)::", "")
                    if n in sts and n not in cert_s: cert_s.add(n); named.add(n); changed = True
    # A struct only named by certified code (it may be used by an island) is certified
    # only if it is in the subset; otherwise it stays ordinary.
    def fits(s):
        try: struct_sexp(s, {"fns": {}, "structs": cert_s, "include": include, "islands": [],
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
    if "CXXFunctionalCastExpr" in body and "InitListExpr" in body:
        return ("a struct built as a temporary T{...}: build it in place with the fields as arguments, "
                "push(a, b) or make<T>(a, b) (required for structs with links)")
    return "your code here differs from the checked (canonical) form: " + body

def goose_name(x: str) -> str:
    """A mirror name back in C++ terms: v_a__b is a.b (v_d__x an internal $x)."""
    x = re.sub(r"^v_", "", x)
    return x.replace("d__", "$").replace("__", ".")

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
        h = re.match(r"(?:checkfree )?fn ([fh])_(\w+)\(", l)
        if h: head = h[2]; break
    fname = None
    if head:
        parts = head.split("__")
        fname = f"{parts[0]}::{parts[1]}" if len(parts) == 2 else head
    code = mirror.splitlines()[mline - 1] if mline <= len(mirror.splitlines()) else ""
    msg = re.sub(r"checkfree fn \w+ keeps a bounds check: ", "the index may be out of range: ", msg)
    pretty = re.sub(r"\bv_\w+", lambda mm: goose_name(mm[0]), msg)
    line = 0
    base = fname.split("::")[0] if fname else None
    cur = next((c for k, c, _, _ in entries if c.spelling == base), None)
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
            emit_certificate: Path | None = None, replay=None) -> dict:
    flags = normalize_flags(flags)
    sysinc = system_includes(cxx)
    roots = [Path(d).absolute() for d in sysinc[1::2]]
    # Debian's compiler-owned asm directory points into the separately packaged UAPI tree.
    asm_links = [header for d in roots for header in (d / "asm").glob("*.h") if header.is_symlink()]
    SYSTEM_DIRS[:] = list(dict.fromkeys(roots + [d.resolve() for d in roots + asm_links]))
    # The build's own -I/-D/-std come first, in order, so the headers found here are the
    # ones the real compile finds; --include is only a fallback search directory.
    user = [f for f in flags if f.startswith(("-D", "-U", "-I", "-isystem", "-std="))]
    args = ["-std=c++20", *user, "-I" + str(include), *sysinc]
    clang_args = ["-std=c++20", *user, "-I" + str(include), "-iquote", str(path.parent)]
    tu = cl.Index.create().parse(str(path), args=args, options=cl.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    rep = {"file": str(path), "result": None, "roots": [], "glue": [], "problems": []}
    errors = [str(d) for d in tu.diagnostics if d.severity >= cl.Diagnostic.Error]
    if errors:
        rep.update(result="NOT_CERTIFIED", problems=["C++ parse failure: " + "; ".join(errors[:3])]); return rep
    headers, header_problems = check_headers(tu, include)
    rep["problems"] += header_problems + file_level_ok(path, tu, flags)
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
    if not any(topstack_node(x, include) for x in tu.cursor.walk_preorder() if in_file(x, path)):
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
    # V21: the function templates certified code calls (and the functions they call), the
    # closure factories, and the globals certified code names.
    all_tmpls = {c.spelling: c for c in declarations if c.kind == K.FUNCTION_TEMPLATE
                 and any(x.kind == K.COMPOUND_STMT for x in kids(c))}
    by_usr_fns = {f.get_usr(): f for f in fns}
    used_t = {}
    grew = True
    while grew:
        grew = False
        for o in list(cert) + list(cert_structs) + list(used_t.values()):
            for x in o.walk_preorder():
                r = x.referenced if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) else None
                if r is None or r.kind != K.FUNCTION_DECL: continue
                if r.get_num_template_arguments() > 0 and r.spelling in all_tmpls and r.spelling not in used_t:
                    used_t[r.spelling] = all_tmpls[r.spelling]; grew = True
                elif r.get_usr() in by_usr_fns and by_usr_fns[r.get_usr()] not in cert:
                    cert.append(by_usr_fns[r.get_usr()]); grew = True
    # TRUSTED (V21): a call of g<args> runs the pattern certified here: no explicit
    # specialization of g, no second template and no function named g
    tnames = [c.spelling for c in declarations if c.kind == K.FUNCTION_TEMPLATE]
    for tn in used_t:
        if tnames.count(tn) > 1 or any(c.kind == K.FUNCTION_DECL and c.spelling == tn for c in declarations):
            rep["problems"].append(f"line {used_t[tn].location.line}: template {tn}: no overloads or explicit "
                                   f"specializations of a certified template")
    TMPLS.clear(); TMPLS.update(used_t); INSTS.clear(); LAM_AT.clear()
    # V25: default arguments: each argument a call leaves out is its parameter's default
    # (the comparison checks, TRUSTED, that it is a literal and the one the definition gives)
    DFLT.clear(); LEAFSELF.clear()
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
    STMPLS.clear(); SINSTS.clear()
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
        for c in tu.cursor.walk_preorder():
            if c.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE, K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION, K.UNION_DECL) \
                    and c.spelling == tn and c != tc:
                rep["problems"].append(f"line {c.location.line}: struct template {tn}: no specializations or other "
                                       f"declarations of a certified struct template")
            if c.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and c.semantic_parent is not None \
                    and c.semantic_parent.spelling == tn and c.lexical_parent != tc:
                rep["problems"].append(f"line {c.location.line}: struct template {tn}: members are defined inside it")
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
    cert_names = {f.spelling for f in cert}
    rep["problems"] += name_rules(path, tu, cert_names)
    rep["problems"] += typedef_rules(tu)
    snames = [s.spelling for s in cert_structs]
    objects = {s.spelling for s in cert_structs
               if any(m.kind in (K.CONSTRUCTOR, K.DESTRUCTOR, K.CXX_METHOD) for m in kids(s))}
    for s in cert_structs:
        if s.spelling in objects and not anonymous_member(s):
            rep["problems"].append(f"line {s.location.line}: certified object {s.spelling} must be in an unnamed namespace")
    named = [c.spelling for c in fns + structs]
    if any(named.count(n) > 1 for n in cert_names | set(snames)):
        rep["problems"].append("certified declaration names must be unique within the source")
    # A void function some certified code calls is a void helper; any other is a root.
    called = {x.referenced.spelling for owner in list(cert) + cert_structs + list(used_t.values()) for x in owner.walk_preorder()
              if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL
              and x.referenced.spelling != owner.spelling}        # a call of itself does not count (V21: an address does)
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
        ctx = {"fns": {f.spelling: f for f in cert}, "structs": set(snames) | inst_names | set(used_st), "include": include,
               "islands": [], "island_ids": [0], "objects": objects | {n for n in inst_names if any(
                   k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for k in kids(used_st[n.split("<")[0]]))},
               "called": called, "preds": PREDS}
        for struct in cert_structs:
            try: entries.append(("struct", struct, struct_sexp(struct, ctx), None))
            except (NotCertifiable, IndexError, AttributeError) as exc:
                entries.append(("struct", struct, None, str(exc)))
        for fn in cert:
            try: entries.append(("fn", fn, fn_sexp(fn, ctx), None))
            except (NotCertifiable, IndexError, AttributeError) as exc:
                entries.append(("fn", fn, None, str(exc)))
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
                                     "detail": f"outside the certified subset: {line[2] if line else error}"})
        root_names = {entry[1].spelling for entry in entries if entry[0] == "fn" and entry[2] is not None
                      and re.match(r"\(fn \S+ root ", entry[2])}
    spans = {k: (b, e) for k, b, e in ctx["islands"]} if replay is None else claims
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
            if fn.spelling not in root_names and fn.linkage not in (cl.LinkageKind.INTERNAL, cl.LinkageKind.UNIQUE_EXTERNAL):
                rep["problems"].append(
                    f"line {fn.location.line}: certified helper {fn.spelling} must have internal linkage (declare it static)")
        if not root_names:
            rep["problems"].append("TopStack use requires a certified root")
    helpers = (cert_names - root_names) | {m.spelling for s in list(cert_structs) + list(used_st.values())
                                           for m in kids(s) if m.kind == K.CXX_METHOD} \
        | set(used_t) | set(used_g)
    if all(e[3] is None for e in entries):
        with tempfile.TemporaryDirectory() as d:
            wd = keep or Path(d); wd.mkdir(parents=True, exist_ok=True)
            src = wd / "file.sexp"
            program = replay["program"] if replay is not None else (
                "(file (structs " + " ".join(e[2] for e in entries if e[0] == "struct") + ")\n (fns "
                + "\n  ".join(e[2] for e in entries if e[0] == "fn") + ")"
                # V21 sections only when used, so a V15-shaped file keeps its V15 shape
                # (the V18 evidence tools read three-part files)
                + "".join(f"\n ({sec} " + "\n  ".join(e[2] for e in entries if e[0] == k) + ")"
                          for sec, k in (("tmpls", "tmpl"), ("globals", "global"), ("stmpls", "stmpl")) if any(e[0] == k for e in entries))
                + ")\n")
            src.write_text(program)
            p = subprocess.run([str(TSCERT), "emit", str(src), str(wd)], capture_output=True, text=True)
            lines = p.stdout.splitlines()
            decision = lines[0] if lines else None
            if p.returncode != 0 or decision not in ("CHECK_OK", "CHECK_FAIL"):
                detail = p.stderr[-500:] if p.returncode else "native checker did not return a decision"
                rep["roots"].append({"function": path.name, "line": 0, "status": "TOOL_ERROR", "detail": detail})
            elif decision == "CHECK_FAIL":
                # The Coq checker said no. tscert then explains (untrusted, advisory): the first
                # statement or rule that fails in each function, with its line.
                owner_line = {c.spelling: c.location.line for _, c, _, _ in entries}
                for _, c, _, _ in entries:
                    for m in kids(c):
                        if m.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR):
                            owner_line[f"{c.spelling}::{m.spelling}"] = m.location.line
                diags = [l.split("\t", 3)[1:] for l in p.stdout.splitlines() if l.startswith("DIAG\t")]
                for owner, ln, msg in diags:
                    msg = re.sub(r"\ba (?=[aeiou])", "an ", msg)            # "a int" -> "an int"
                    rep["roots"].append({"function": owner or path.name, "line": int(ln) or owner_line.get(owner, 0),
                                         "status": "CHECK_FAIL", "detail": msg})
                if not diags:
                    rep["roots"].append({"function": path.name, "line": 0, "status": "CHECK_FAIL",
                                         "detail": "the Coq checker rejected the file (types, scoping, calls, loop rules, or TopStack stack rules)"})
            else:
                # TRUSTED: every certified struct and function means its canonical text.
                printed = {(k, c.spelling): (wd / f"{k}_{c.spelling}.cpp").read_text() for k, c, _, _ in entries}
                if inputs is not None and not spans and any("__ts_island" in text for text in printed.values()):
                    rep.update(result="NOT_CERTIFIED", problems=["translation certificate contains an ordinary C++ island"])
                    return rep
                includes = [l for l in path.read_text().splitlines() if directive(l) == "include"]
                def scoped(c, text):
                    if anonymous_member(c):
                        return "namespace {\n" + text + "\n}\n"
                    return text + "\n"

                canon = "\n".join(includes) + "\nvoid __ts_island(int);\nint __ts_island_v();\n" \
                    + "".join(scoped(c, printed[(k, c.spelling)]) for k, c, e, _ in entries if k == "global"
                              and not e.startswith(("(global 4 ", "(global 5 "))) \
                    + "".join(scoped(c, f"struct {c.spelling};") for k, c, _, _ in entries if k == "struct") \
                    + "".join(scoped(c, printed[(k, c.spelling)].split("\n")[0] + f"\nstruct {c.spelling};")
                              for k, c, _, _ in entries if k == "stmpl") \
                    + "".join(scoped(c, signature(printed[(k, c.spelling)])) for k, c, _, _ in entries if k == "fn"
                              and not is_lambda_type(c.result_type)) \
                    + "".join(scoped(c, printed[(k, c.spelling)]) for k, c, _, _ in entries if k == "stmpl") \
                    + "".join(scoped(c, printed[(k, c.spelling)]) for k, c, _, _ in entries if k == "struct") \
                    + "".join(scoped(c, printed[(k, c.spelling)]) for k, c, e, _ in entries if k == "global"
                              and e.startswith(("(global 4 ", "(global 5 "))) \
                    + "".join(scoped(c, printed[(k, c.spelling)]) for k, c, _, _ in entries if k == "fn"
                              and is_lambda_type(c.result_type)) \
                    + "".join(scoped(c, printed[(k, c.spelling)]) for k, c, _, _ in entries if k == "tmpl") \
                    + "".join(scoped(c, printed[(k, c.spelling)]) for k, c, _, _ in entries if k == "fn"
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
                    jobs.append((cpath, clang_args, c.spelling, kinds[k], None))
                src_bytes = path.read_bytes()
                try:
                    asts = astcmp.decl_asts(jobs, includes, wd)
                    failure = None
                except astcmp.Mismatch as e:
                    asts, failure = None, str(e)
                astcmp.set_defaults([asts[2 * j] for j in range(len(entries))] if asts else [])   # E19 (V25)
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
                        st.update(status="MISMATCH", detail=msg[:400], canonical_cpp=printed[(k, c.spelling)])
                    rep["roots"].append(st)
                if verified_runs:
                    rep["problems"].append("some verified island runs were not matched in the canonical comparison")
                # E14 (V21, TRUSTED): calls of template specializations name the same
                # specializations on both sides (the AST dump does not show the arguments)
                if TMPLS and all(r["status"] == "CERTIFIED" for r in rep["roots"]):
                    names = [c.spelling for k, c, _, _ in entries if k in ("fn", "tmpl", "struct", "stmpl")]
                    try:
                        a = astcmp.template_args(path, args, names)
                        b = astcmp.template_args(cpath, args, names)
                    except Exception as ex:                 # fail closed, whatever libclang does
                        a, b = None, str(ex)
                        rep["problems"].append(f"template arguments could not be compared: {ex}")
                    for k, c, _, _ in entries:
                        if a is not None and k in ("fn", "tmpl", "struct", "stmpl") and a.get(c.spelling) != b.get(c.spelling):
                            rep["problems"].append(f"line {c.location.line}: {c.spelling}: a template call names "
                                                   f"another specialization than the canonical text")
                # TRUSTED: plain arithmetic means wrapping arithmetic, so the build must say so.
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
                g = subprocess.run([goose, "check", str(wd / "mirror.goose"), "--color", "never"],
                                   capture_output=True, text=True, timeout=120)
                rep["proof"] = {r: ("goose+direct" if d and g.returncode == 0 else "direct" if d else "goose")
                                for r, d in direct.items()}
                if g.returncode != 0 and not (direct and all(direct.values())):
                    rep["proof"] = {}
                    fn_name, line, detail = goose_where(g, rep["mirror"], path, entries)
                    rep["roots"].append({"function": fn_name or path.name, "line": line, "status": "GOOSE_REJECT", "detail": detail})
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
                if c.kind == K.FUNCTION_DECL and not c.is_definition() and in_file(c, path) and c.get_usr() in cert_usrs]
    rep["problems"] += glue_rules(path, tu, include, extents, helpers, objects,
                                  {p for p, k in headers.items() if k == "project"})
    rep["glue"] = [f.spelling for f in fns if f not in cert]
    for r in rep["roots"]:
        if r["status"] != "CERTIFIED":
            rep["problems"].append(f"line {r['line']}: {r['function']}: {r['status']}: {r.get('detail', '')}")
    rep["result"] = "CERTIFIED" if not rep["problems"] else "NOT_CERTIFIED"
    if emit_certificate is not None and rep["result"] == "CERTIFIED":
        evidence.write_certificate(emit_certificate, inputs, program, canonical_bytes, goose_bytes, ctx["islands"])
    if replay is not None and rep["result"] == "CERTIFIED":
        rep["translation_replayed"] = True
    return rep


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
    p.add_argument("--json", action="store_true")
    p.add_argument("flags", nargs="*", help="the compile command's flags (after --)")
    a = p.parse_args()
    wants_certificate = a.emit_certificate is not None or a.replay_certificate is not None
    try:
        if wants_certificate:
            from topstack_launcher import DRIVER_ENV
            overrides = [key for key in DRIVER_ENV if os.environ.get(key)]
            if overrides:
                raise evidence.EvidenceError("compiler environment overrides: " + ", ".join(overrides))
        replay = evidence.read_certificate(a.replay_certificate) if a.replay_certificate else None
        r = certify(a.source.resolve(), a.include.resolve(), a.goose, a.cxx, a.flags, a.keep,
                    native=wants_certificate, replay=replay, emit_certificate=a.emit_certificate)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        r = {"result": "NOT_CERTIFIED", "roots": [], "problems": [str(exc)]}
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        print(f"{a.source}: {r['result']}")
        for root, how in sorted(r.get("proof", {}).items()):
            print(f"  {root}: proved by " + {"goose+direct": "Goose and the direct Coq check",
                                              "direct": "the direct Coq check (no Goose assumption)",
                                              "goose": "Goose"}[how])
        for x in r["roots"]:
            print(f"  {x['function']} line {x['line']}: {x['status']}" + (f" - {x['detail']}" if x.get("detail") else ""))
        for x in r["problems"]:
            print("  problem: " + x)
    return 0 if r["result"] in ("CERTIFIED", "ORDINARY") else 1

if __name__ == "__main__":
    sys.exit(main())

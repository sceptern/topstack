"""Rewrites for ordinary arrays and vectors (V67), used by certify_rewrites.py.

The plan is to go through plain C++ first and TopStack second, so each step can be read (and
tested) on its own:

  loops_to_while    a `for` the checked code has no form for (a counter that is not an int, a step
                    other than 1, a start or bound that is an expression) becomes a `while`
  swaps             `std::swap(x, y);` of numbers becomes three assignments
  arrays_to_vectors `T* a = new T[n]` / `malloc(n * sizeof(T))` / `calloc`, freed with `delete[]` or
                    `free`, with every variable, parameter, class field and function result the
                    pointer flows through, becomes `std::vector<T>`; a local `T a[N]` handed to such
                    a parameter does too
  vectors_to_bufs   `std::vector<T>` of numbers, as a local, parameter, class field or global,
                    becomes `topstack::GrowBuf<T>`, with every use rewritten

No run-time checks are added. An access the verifier cannot show to be in range is reported with
its line, and the program is not certified until its author has tested the index there.

Containers are converted as groups: everything a container's storage flows into (an argument and
its parameter, a result and the variable it lands in) changes together or not at all. One use the
pass has no form for leaves the whole group as written."""
from __future__ import annotations
import os, re, subprocess, sys, tempfile
from pathlib import Path
from clang import cindex as cl

import certify_rewrites as cr
import public_names
from certify_rewrites import (K, ROOT, _apply, _body, _indent_at, _kids, _mine, _parse, _scalar, _semi_end, _strip,
                              _in_lambda, _txt, _walk)

FUNC = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)
LOOPS = (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT)
TK = cl.TypeKind


DEBUG = bool(os.environ.get("TOPSTACK_MIG_DEBUG"))     # say why a container was left as written


def refused(path, src, flags, who):
    """After a pass: when its text does not compile, put the old text back. True if it did."""
    errs = _parse(path, flags)[1]
    if not errs: return False
    if DEBUG:
        for e in errs[:3]:
            L = e.location.line; ls = path.read_text(errors="replace").splitlines()
            print(f"    [{who}] does not compile: line {L}: {e.spelling}: {ls[L - 1].strip() if 0 < L <= len(ls) else ''}", file=sys.stderr)
    path.write_bytes(src)
    return True


def nid(c):
    """A node's identity. A cursor's hash alone is 32 bits made from addresses: two nodes of a file
    can share one, on some runs only."""
    e = c.extent
    return c.hash, c.kind.value, e.start.offset, e.end.offset


class Unit:
    """One parse of the file: its text, its functions with a body, and each node's parent."""
    def __init__(self, path, flags, tu=None):
        self.path = path
        self.tu, self.errs = _parse(path, flags) if tu is None else (tu, [])
        self.src = path.read_bytes()
        self.fns, self.parent, self.fn_of = [], {}, {}
        if self.errs: return
        for c, p in _walk(self.tu.cursor):
            if p is not None: self.parent[nid(c)] = p
            if c.kind in FUNC and c.is_definition() and _mine(c, path): self.fns.append(c)
        self.defs = {f.canonical.hash: f for f in self.fns}
        self.templates = [c for c, _ in _walk(self.tu.cursor)
                          if c.kind in (K.FUNCTION_TEMPLATE, K.CLASS_TEMPLATE, K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION) and _mine(c, path)]

    def up(self, c):
        """The parent, through implicit conversions and parentheses."""
        p = self.parent.get(nid(c))
        while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): p = self.parent.get(nid(p))
        return p

    def text(self, c): return _txt(self.src, c)

    def fn(self, c):
        while c is not None:
            if c.kind in FUNC: return c
            c = self.parent.get(nid(c))
        return None

    def is_stmt(self, c):
        """c (with the conversions around it) is a whole statement of a block."""
        p = self.up(c)
        return p is not None and p.kind == K.COMPOUND_STMT

    def stmt(self, c):
        """The statement of a block that c is part of; None when c sits in a loop's head, in an
        if's branch without braces, or in a lambda (code cannot be put in front of it)."""
        x = c
        while True:
            p = self.parent.get(nid(x))
            if p is None or p.kind == K.LAMBDA_EXPR: return None
            if p.kind == K.COMPOUND_STMT: return x
            if p.kind in LOOPS or self.folded(p): return None
            if p.kind == K.IF_STMT and x.hash != _kids(p)[0].hash: return None
            if p.kind in (K.CASE_STMT, K.DEFAULT_STMT): return None
            x = p

    def folded(self, p):
        """V105: `(f(x, ++n), ...)`: what stands in it is worked out once for each argument of a pack."""
        return p.kind.is_expression() and b"..." in self.src[p.extent.start.offset:p.extent.end.offset] and "..." in re.sub(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/', "", self.text(p), flags=re.S)

    def maybe(self, c, top):
        """c is evaluated only sometimes within top (right of && or ||, a branch of ?:)."""
        x = c
        while x is not None and x.hash != top.hash:
            p = self.parent.get(nid(x))
            if p is None: return False
            ks = _kids(p)
            if p.kind == K.CONDITIONAL_OPERATOR and x.hash != ks[0].hash: return True
            if p.kind == K.BINARY_OPERATOR and len(ks) == 2 and x.hash == ks[1].hash and self.op(p) in ("&&", "||"): return True
            x = p
        return False

    def op(self, c):
        """The operator of a binary (or assignment) expression."""
        ks = _kids(c)
        if len(ks) != 2: return ""
        gap = self.src[ks[0].extent.end.offset:ks[1].extent.start.offset].decode(errors="replace")
        gap = re.sub(r"/\*.*?\*/|//[^\n]*", "", gap, flags=re.S)
        m = re.search(r"<<=|>>=|&&|\|\||[-+*/%&|^=!<>]=|<<|>>|[-+*/%&|^<>=]", gap)
        return m.group(0) if m else ""


def ref(c):
    """The declaration a (stripped) name or member expression refers to, else None."""
    c = _strip(c)
    if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): return c.referenced
    return None


def key(d):
    """One key for a variable, field or parameter in all its declarations."""
    if d is None: return None
    if d.kind == K.PARM_DECL:
        f = d.semantic_parent
        if f is None: return None
        for i, a in enumerate(f.get_arguments()):
            if a.hash == d.hash: return ("p", f.canonical.hash, i)
        return None
    if d.kind in (K.VAR_DECL, K.FIELD_DECL): return ("v", d.canonical.hash)
    return None


_COUNT = cr._tmp_n                # V85: one counter for both, so that two rules never give the same name
def fresh(src, base):
    """A name not used in the file."""
    s = src if isinstance(src, bytes) else src.encode()
    while True:
        _COUNT[0] += 1
        n = f"topstack_{base}{_COUNT[0]}"
        if n.encode() not in s: return n


def simple(t): return re.fullmatch(r"\w+|\d+", t.strip()) is not None


def no_effects(c):
    """Evaluating c twice, or a little earlier, gives the same value and changes nothing."""
    for x, _ in _walk(c):
        if x.kind in (K.CALL_EXPR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.CXX_NEW_EXPR, K.LAMBDA_EXPR):
            if x.kind == K.CALL_EXPR and x.spelling in ("size", "operator[]", "length"): continue
            return False
        if x.kind == K.UNARY_OPERATOR and any(t.spelling in ("++", "--") for t in list(x.get_tokens())[:1] + list(x.get_tokens())[-1:]): return False
        if x.kind == K.BINARY_OPERATOR and any(t.spelling == "=" for t in x.get_tokens()): return False
    return True


def fail_of(f):
    """What a function does when an allocation fails."""
    r = cr._return_for(f)
    return r


def in_order(edits):
    """V101: the edits, each once, in the order they are applied. At the same place, what opens keeps the order it was
    found in, and what closes (`)`, `.val`) goes the other way round: found from the outside in, the innermost closes first."""
    e = [(x[0], x[1], 1, -i, x) if x[0] == x[1] and x[2][:1] in (")", "]", ".") else (x[0], x[1], 0, i, x) for i, x in enumerate(dict.fromkeys(edits))]
    return [x[-1] for x in sorted(e, key=lambda x: x[:4])]


def overlaps(edits):
    e = in_order(edits)
    return any(a[1] > b[0] and not (a[0] == a[1]) for a, b in zip(e, e[1:]))


# ---------------------------------------------------------------- own_macros
_DIRECTIVE = re.compile(r"^[ \t]*#[ \t]*(define|undef|if|ifdef|ifndef|elif|else|endif)\b", re.M)


def _has(line, flags):
    """This #include finds its header (one inside an #if that is off may not)."""
    r = subprocess.run(["clang++", "-E", "-w", *flags, "-x", "c++", "-"], input=line.encode() + b"\n", capture_output=True)
    return r.returncode == 0


def own_macros(path, flags):
    """The file's own macros are expanded and its `#if` parts resolved for these flags: the checked
    code has neither. Macros from headers (assert, NULL, INT_MAX) stay as written: the
    preprocessor runs on the file with its #include lines held back."""
    text = path.read_text(errors="surrogateescape")
    if not _DIRECTIVE.search(text): return 0
    own = set(re.findall(r"^[ \t]*#[ \t]*define[ \t]+(\w+)", text, re.M))
    asked = set()
    for m in re.finditer(r"^[ \t]*#[ \t]*(?:if|elif|ifdef|ifndef)\b(.*)$", text, re.M):
        asked |= set(re.findall(r"[A-Za-z_]\w*", re.sub(r"/\*.*?\*/|//.*", "", m.group(1)))) - own - {"defined"}
    held = re.sub(r"^([ \t]*)#[ \t]*(include|pragma)\b(.*)$", r"topstack_held_\2 \3 topstack_held_end", text, flags=re.M)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "x.cpp"
        f.write_text(held, errors="surrogateescape")
        args = [x for x in flags if x.startswith(("-D", "-U", "-std="))]
        run = subprocess.run(["clang++", "-E", "-C", *args, str(f)], capture_output=True)
        # V70: an #if that asks about a name a header defines would be answered wrongly here
        def macros(t):
            f.write_text(t, errors="surrogateescape")
            r = subprocess.run(["clang++", "-E", "-dM", "-w", *flags, str(f)], capture_output=True)
            return None if r.returncode else set(re.findall(r"^#define (\w+)", r.stdout.decode(errors="replace"), re.M))
        if asked:
            incs = "\n".join(re.findall(r"^[ \t]*#[ \t]*include[ \t]*<.*$", text, re.M))
            with_, without = macros("\n".join(l for l in incs.split("\n") if _has(l, flags)) + "\n"), macros("\n")
            if with_ is None or without is None or asked & (with_ - without): return 0
    if run.returncode: return 0
    out, mine = [], False
    for line in run.stdout.decode(errors="surrogateescape").splitlines():
        m = re.match(r'# (\d+) "(.*?)"', line)
        if m: mine = m.group(2) == str(f); continue
        if mine: out.append(line)
    new = re.sub(r"^[ \t]*topstack_held_(\w+?) (.*?) topstack_held_end", r"#\1 \2", "\n".join(out) + "\n", flags=re.M)
    if "topstack_held" in new: return 0
    old = path.read_bytes()
    path.write_text(new, errors="surrogateescape")
    if _parse(path, flags)[1]: path.write_bytes(old); return 0
    return 1


# ---------------------------------------------------------------- split_arrays
def split_arrays(path, flags):
    """`int a[3] = {1, 2, 3}, n = 3;` (names of different shapes, arrays among them) becomes one
    declaration per name; split_decls does this for pointers and plain numbers."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.DECL_STMT or not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT: continue
        vs = _kids(c)
        if len(vs) < 2 or any(v.kind != K.VAR_DECL for v in vs): continue
        if all(v.type.kind == TK.POINTER for v in vs): continue                 # split_decls'
        first = u.src[vs[0].extent.start.offset:vs[0].location.offset].decode()
        base = re.sub(r"[*&\s]+$", "", first)
        if not re.fullmatch(r"[\w:\s<>]+", base): continue
        out, prev = [], vs[0].extent.start.offset + len(base.encode())
        for v in vs:
            piece = u.src[prev:v.extent.end.offset].decode()
            piece = re.sub(r"//[^\n]*|/\*.*?\*/", "", piece[:piece.index(v.spelling)], flags=re.S).strip().removeprefix(",").strip() + piece[piece.index(v.spelling):]
            out.append(f"{base} {piece};"); prev = v.extent.end.offset
        edits.append((*_whole(u, c), f"\n{_indent_at(u.src, c.extent.start.offset)}".join(out)))
    if edits: _apply(path, u.src, edits)
    return len(edits)


# ---------------------------------------------------------------- brace_all
def brace_all(path, flags):
    """Every branch and loop body gets braces (an `else if` stays one), so a statement can be put in
    front of any other."""
    n = 0
    for _ in range(12):
        u = Unit(path, flags)
        if u.errs: return n
        edits, busy = [], []
        for c, _p in _walk(u.tu.cursor):
            if c.kind not in (K.IF_STMT, *LOOPS) or not _mine(c, path): continue
            ks = _kids(c)
            bs = [ks[0]] if c.kind == K.DO_STMT else [ks[-1]] if c.kind != K.IF_STMT else [b for i, b in enumerate(ks[1:]) if not (i == 1 and b.kind == K.IF_STMT)]
            for b in bs:
                if b.kind in (K.COMPOUND_STMT, K.NULL_STMT): continue
                a, e = b.extent.start.offset, b.extent.end.offset
                if u.src[e - 1:e] not in (b"}", b";"): e = _semi_end(u.src, e)
                if any(x < e and a < y for x, y in busy): continue       # inside one braced this round
                busy.append((a, e)); edits += [(a, a, "{ "), (e, e, " }")]
        if not edits: return n
        _apply(path, u.src, edits); n += len(edits) // 2
        if refused(path, u.src, flags, "brace_all"): return 0
    return n


# ---------------------------------------------------------------- inline_members
def inline_members(path, flags):
    """A member function defined outside its class (`void H::add(int x) {...}`) is defined where the
    class declares it: the checked code has whole classes."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits, src = [], u.src
    for f in u.fns:
        if f.kind == K.FUNCTION_DECL or f.lexical_parent is None or f.semantic_parent.hash == f.lexical_parent.hash: continue
        d = next((k for k in _kids(f.semantic_parent) if k.canonical.hash == f.canonical.hash), None)
        if d is None or d.kind == K.CONSTRUCTOR and f.kind != K.CONSTRUCTOR or not _mine(d, path): continue            # V105: (a class of a header stays as it is)
        t = u.text(f); m = re.search(rf"(?:\w+\s*::\s*)+(?=~?{re.escape(f.spelling.lstrip('~'))}\s*\()", t[:t.index("(") + 1] + "(")
        if not m: continue
        head = t[:m.start()] + t[m.end():]
        ds = src[d.extent.start.offset:d.extent.end.offset].decode()
        pre = re.match(r"(?:(?:explicit|static|virtual|inline)\s+)*", ds).group(0)
        if "=" in ds: continue                          # default arguments stay in the declaration
        ind = _indent_at(src, d.extent.start.offset)
        head = "\n".join([head.split("\n")[0]] + [ind + l if l.strip() else l for l in head.split("\n")[1:]])
        edits.append((*_whole(u, d), pre + head))
        e = f.extent.end.offset
        while src[e:e + 1] in (b"\n", b" "): e += 1
        edits.append((_line_start(src, f.extent.start.offset), e, ""))
    if not edits: return 0
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "inline_members") else len(edits) // 2


# ---------------------------------------------------------------- object_fields
def object_fields(path, flags):
    """In a class that holds a GrowBuf: number fields without a starting value get 0 (reading one
    unset would be undefined), and names the checked code has no form for (`explicit`, a destructor
    that does nothing, `const` on a method) go."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not c.is_definition() or not _mine(c, path): continue
        ks = _kids(c)
        if not any(k.kind == K.FIELD_DECL and "topstack::GrowBuf" in k.type.spelling for k in ks): continue
        for k in ks:
            if k.kind == K.FIELD_DECL and _scalar(k.type) and not [x for x in _kids(k) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]:
                ty = k.type.get_canonical().spelling.replace("const ", "")
                if not _shares_line(u, k):
                    edits.append((k.extent.end.offset, k.extent.end.offset, f" = {_zero(ty)}"))
                    if k.type.is_const_qualified(): edits.append((k.extent.start.offset, k.location.offset, ty + " "))
            if k.kind == K.CONSTRUCTOR and u.text(k).startswith("explicit"):
                t = u.text(k); n = len(re.match(r"explicit\s*", t).group(0)); edits.append((k.extent.start.offset, k.extent.start.offset + n, ""))
            if k.kind == K.CXX_METHOD and k.is_const_method() and k.is_definition():      # the checked code's methods carry no const
                b0 = _body(k).extent.start.offset; m = re.search(rb"\bconst\s*(?:noexcept\s*)?\Z", u.src[k.extent.start.offset:b0])
                if m: edits.append((k.extent.start.offset + m.start(), b0, ""))
            if k.kind == K.DESTRUCTOR and k.is_definition() and not _kids(_body(k)): edits.append((*_whole(u, k), ""))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "object_fields") else len(edits)


# ---------------------------------------------------------------- limit_macros
_LIMITS = {"INT_MAX": "2147483647", "INT_MIN": "(-2147483647 - 1)", "UINT_MAX": "4294967295u", "CHAR_BIT": "8", "RAND_MAX": "2147483647",
           "LONG_MAX": "9223372036854775807L", "LLONG_MAX": "9223372036854775807LL", "INT32_MAX": "2147483647", "INT64_MAX": "9223372036854775807L",
           "LONG_MIN": "(-9223372036854775807L - 1)", "LLONG_MIN": "(-9223372036854775807LL - 1)", "INT32_MIN": "(-2147483647 - 1)",
           "M_PI": "3.14159265358979323846", "M_E": "2.7182818284590452354", "SHRT_MAX": "32767", "UCHAR_MAX": "255"}
_LIMIT_CALLS = {"int": ("(-2147483647 - 1)", "2147483647"), "unsigned int": ("0u", "4294967295u"), "long": ("(-9223372036854775807L - 1)", "9223372036854775807L"), "unsigned long": ("0ul", "18446744073709551615ul"),
                "long long": ("(-9223372036854775807LL - 1)", "9223372036854775807LL"), "unsigned long long": ("0ull", "18446744073709551615ull"),
                "short": ("static_cast<short>(-32768)", "static_cast<short>(32767)"), "unsigned short": ("static_cast<unsigned short>(0)", "static_cast<unsigned short>(65535)"),
                "signed char": ("static_cast<signed char>(-128)", "static_cast<signed char>(127)"), "unsigned char": ("static_cast<unsigned char>(0)", "static_cast<unsigned char>(255)"),
                "char": ("static_cast<char>(-128)", "static_cast<char>(127)")}                       # V105: (min or lowest, max) by type, also behind a name of its own
_LIMIT_REALS = {"double": {"min": "2.2250738585072014e-308", "max": "1.7976931348623157e+308", "lowest": "(-1.7976931348623157e+308)", "epsilon": "2.220446049250313e-16"},
                "float": {"min": "1.17549435e-38f", "max": "3.40282347e+38f", "lowest": "(-3.40282347e+38f)", "epsilon": "1.1920929e-07f"}}


def limit_macros(path, flags):
    """INT_MAX, M_PI and the like, and std::numeric_limits<int>::max(), are written as the numbers
    they are on this target (LP64, which the verifier checks for)."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits, toks = [], list(u.tu.get_tokens(extent=u.tu.cursor.extent))
    for i, k in enumerate(toks):
        if k.location.file is None or k.location.file.name != str(path) or k.kind != cl.TokenKind.IDENTIFIER: continue
        if k.spelling in _LIMITS and (i == 0 or toks[i - 1].spelling not in ("define", "undef", "ifdef", "ifndef", ".", "->", "::")):
            edits.append((k.extent.start.offset, k.extent.end.offset, _LIMITS[k.spelling]))
    for c, _ in _walk(u.tu.cursor):
        r = c.referenced if c.kind == K.CALL_EXPR and _mine(c, path) and c.spelling in ("min", "max", "lowest", "epsilon") else None
        if r is None or r.kind != K.CXX_METHOD or not re.match(r"(?:::)?(?:std\s*::\s*)?numeric_limits\s*<[\w:\s]+>\s*::\s*\w+\s*\(\s*\)$", u.text(c)): continue
        T = r.result_type.get_canonical().spelling; v = _LIMIT_REALS.get(T, {}).get(c.spelling) or (_LIMIT_CALLS[T][c.spelling == "max"] if T in _LIMIT_CALLS and c.spelling != "epsilon" else None)
        if v and not any(x[0] == c.extent.start.offset for x in edits): edits.append((c.extent.start.offset, c.extent.end.offset, v))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "limit_macros") else len(edits)


# ---------------------------------------------------------------- static_locals
def paren_texts(path, flags):
    """V105: `Str name( t.substr(0, 2) );` is `Str name = t.substr(0, 2);`: the checked code has one way to start a text."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or v.type.get_canonical().spelling != "topstack::Str": continue
        a, b = v.location.offset + len(v.spelling.encode()), v.extent.end.offset; m = re.fullmatch(rb"(\s*)\((.*)\)", u.src[a:b], re.S)
        i = [k for k in _kids(v) if k.kind.is_expression()]
        if m is None or len(i) != 1 or i[0].kind == K.CALL_EXPR and i[0].spelling == "Str" and len(list(i[0].get_arguments())) != 1 or not m[2].strip(): continue
        if _strip(i[0]).type.get_canonical().spelling.replace("const ", "") not in ("topstack::Str", "char *") and not re.fullmatch(rb"\s*\"(?:\\\\.|[^\"\\\\])*\"\s*", m[2]): continue
        edits.append((a, b, " = " + m[2].decode().strip()))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "paren_texts") else len(edits)


def whole_args(path, flags):
    """V105: `make(std::round(x), 1)` where make takes an integer: `make(static_cast<long>(std::round(x)), 1)`, what C++ does there and the form that can be tested."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, p in _walk(u.tu.cursor):
        if c.kind not in (K.CALL_EXPR, K.RETURN_STMT) or not _mine(c, path): continue
        if c.kind == K.CALL_EXPR and (c.referenced is None or not _mine(c.referenced, path)): continue
        for a in (list(c.get_arguments()) if c.kind == K.CALL_EXPR else _kids(c)):
            t = a.type.get_canonical()
            if a.kind != K.UNEXPOSED_EXPR or not _kids(a) or t.kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG): continue
            f = _kids(a)[0].type.get_canonical().kind; W = {TK.INT: (31, 1), TK.UINT: (32, 0), TK.LONG: (63, 1), TK.ULONG: (64, 0), TK.LONGLONG: (63, 1), TK.ULONGLONG: (64, 0)}
            narrow = f in W and (W[f][0] > W[t.kind][0] or W[f][1] > W[t.kind][1]) and _strip(a).kind != K.INTEGER_LITERAL and not re.fullmatch(r"[-~+(]*\d+[uUlL]*\)*", u.text(a).strip())
            if f not in (TK.FLOAT, TK.DOUBLE) and not narrow or b"#" in u.src[a.extent.start.offset:a.extent.end.offset]: continue
            edits += [(a.extent.start.offset, a.extent.start.offset, f"static_cast<{t.spelling.replace('const ', '')}>("), (a.extent.end.offset, a.extent.end.offset, ")")]
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "whole_args") else len(edits) // 2


def octal_letters(path, flags):
    """V105: `"\\u001B[0m"` is `"\\033[0m"`: letters named by their number, as the bytes they are in UTF-8: the spelling the checked code is compared in."""
    u = Unit(path, flags); edits = []
    if u.errs or not re.search(rb"\\[uU][0-9a-fA-F]{4}", u.src): return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.STRING_LITERAL, K.CHARACTER_LITERAL) or not _mine(c, path) or not u.text(c).startswith(('"', "'")): continue
        t = u.text(c); new = re.sub(r"(?<!\\)((?:\\\\)*)\\(?:u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8}))", lambda m: m[1] + "".join("\\%03o" % b for b in chr(int(m[2] or m[3], 16)).encode()), t)
        if new != t: edits.append((c.extent.start.offset, c.extent.end.offset, new))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "octal_letters") else len(edits)


def bool_numbers(path, flags):
    """V105: `v[i] = false;` of a vector of numbers: `v[i] = 0;`, what C++ stores there."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, p in _walk(u.tu.cursor):
        if c.kind == K.CXX_BOOL_LITERAL_EXPR and _mine(c, path) and p is not None and p.kind == K.UNEXPOSED_EXPR and u.text(c) in ("true", "false") and \
           p.type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG):
            edits.append((c.extent.start.offset, c.extent.end.offset, "1" if u.text(c) == "true" else "0"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "bool_numbers") else len(edits)


def static_constants(path, flags):
    """V105: `static const int limit = 24;` in a function is `const int limit = 24;`: a number that never changes is the same each time. The checked code has no static locals."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or not _scalar(v.type): continue
        m = re.match(r"(?=(?:const\s+|constexpr\s+)?static\b)((?:static\s+|const\s+|constexpr\s+)+)(?=[\w:])", u.text(p)); f = u.fn(v)
        init = [k for k in _kids(v) if k.kind != K.TYPE_REF]
        if m is None or not re.search("const", m[1]) or len(init) != 1 or f is None or f.result_type.get_canonical().kind in (TK.POINTER, TK.LVALUEREFERENCE): continue
        if any(x.kind in (K.DECL_REF_EXPR, K.CALL_EXPR) for x, _ in _walk(init[0])) or re.search(rf"&\s*{re.escape(v.spelling)}\b", u.text(f)): continue
        edits.append((p.extent.start.offset, p.extent.start.offset + len(m[0].encode()), "const "))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "static_constants") else len(edits)


def static_locals(path, flags):
    """`static long last = 42;` in a function (a number with a constant start) becomes a file-scope
    static of its own name: it is made once and only that function names it, either way."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
        if not re.match(r"static\b(?!.*\bconst)", u.text(p).split("=")[0]) or not _scalar(v.type): continue
        init = [k for k in _kids(v) if k.kind != K.TYPE_REF]
        if init and any(x.kind in (K.DECL_REF_EXPR, K.CALL_EXPR) for x, _ in _walk(init[-1])): continue
        f = u.fn(v)
        if f is None or f.kind != K.FUNCTION_DECL or f.spelling.startswith("topstack_"): continue
        nm = fresh(u.src, v.spelling + "_")
        at = _line_start(u.src, f.extent.start.offset)
        edits.append((at, at, f"static {v.type.get_canonical().spelling} {nm} = {u.text(init[-1]) if init else '0'};\n\n"))
        edits.append((*_whole(u, p), ""))
        edits += [(x.location.offset, x.location.offset + len(v.spelling), nm) for x, _ in _walk(f)
                  if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "static_locals") else 1


# ---------------------------------------------------------------- const_refs
def const_refs(path, flags):
    """A `const int& n` parameter (a number) becomes `int n`: the function only reads it. Not when
    it could see the argument change under it: every argument is a value, or a local of the caller
    whose address is not taken and that is passed to no other reference parameter."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for f in u.fns:
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
        for i, a in enumerate(f.get_arguments()):
            if a.type.kind != TK.LVALUEREFERENCE or not a.type.get_pointee().is_const_qualified() or not _scalar(a.type.get_pointee()): continue
            if any(k.kind not in (K.TYPE_REF, K.NAMESPACE_REF) for k in _kids(a)): continue
            others = [b for j, b in enumerate(f.get_arguments()) if j != i and b.type.kind == TK.LVALUEREFERENCE and not b.type.get_pointee().is_const_qualified()]
            if seen_changing(u, f, i): continue
            if others or f.kind == K.CXX_METHOD and not f.is_const_method():
                # V75: fine when every call hands it a value, or a local that no reference beside it is to
                def apart(c):
                    z = list(c.get_arguments())
                    if i >= len(z): return False
                    e = _strip(z[i])
                    while e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
                    if e.kind in (K.INTEGER_LITERAL, K.FLOATING_LITERAL, K.CHARACTER_LITERAL, K.CXX_BOOL_LITERAL_EXPR, K.BINARY_OPERATOR): return True
                    r = e.referenced if e.kind == K.DECL_REF_EXPR else None
                    return r is not None and r.kind in (K.VAR_DECL, K.PARM_DECL) and r.type.kind != TK.LVALUEREFERENCE and u.fn(r) is not None and \
                        not any(re.search(rf"\b{e.spelling}\b", u.text(q)) for j, q in enumerate(z) if j != i)
                cs = [c for c, _ in _walk(u.tu.cursor) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash]
                if not cs or not all(apart(c) for c in cs): continue
            ty = re.sub(r"^const ", "", a.type.get_pointee().spelling)
            for d, _ in _walk(u.tu.cursor):
                if d.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and d.canonical.hash == f.canonical.hash and _mine(d, path):
                    b = list(d.get_arguments())[i]
                    edits.append((b.extent.start.offset, b.location.offset if b.spelling else b.extent.end.offset, ty + " "))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "const_refs") else len(edits)


def seen_changing(u, f, i):
    """V104: some call hands the function f, as its i-th argument, a global (or a field, or an element of one) that f changes while it runs."""
    import aliases
    memo = {}
    return any(c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash and _mine(c, u.path) and aliases.meanwhile(u, c, i, f, memo) for c, _ in _walk(u.tu.cursor))


# ---------------------------------------------------------------- inner_effects
def inner_effects(path, flags):
    """An assignment, `++x` or `x--` inside a larger expression becomes a statement of its own: in
    front (`x = --l;` -> `l = l - 1; x = l;`) or, for `x++` and `x--`, behind it. Only when it always
    runs and the variable is named nowhere else in the statement, so the order cannot show."""
    done = 0
    while done < 200:
        u = Unit(path, flags)
        if u.errs: return done
        src, edit = u.src, None
        for c, _ in _walk(u.tu.cursor):
            if not _mine(c, path) or c.kind not in (K.UNARY_OPERATOR, K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR): continue
            t = u.text(c); post = False; ks = _kids(c)
            if c.kind == K.UNARY_OPERATOR:
                if re.match(r"\+\+|--", t): op = t[0]
                elif re.search(r"(\+\+|--)$", t): op, post = t[-1], True
                else: continue
            elif c.kind == K.BINARY_OPERATOR and u.op(c) != "=": continue
            x = _strip(ks[0])
            if not _scalar(x.type) or not no_effects(x) or x.type.get_canonical().kind == TK.BOOL and c.kind == K.UNARY_OPERATOR: continue
            if x.kind != K.DECL_REF_EXPR and not (x.kind in (K.MEMBER_REF_EXPR, K.ARRAY_SUBSCRIPT_EXPR) or x.kind == K.CALL_EXPR and x.spelling == "operator[]"): continue
            if u.is_stmt(c) or u.up(c) is None or u.up(c).kind in (K.CASE_STMT, K.DEFAULT_STMT, K.FOR_STMT, K.LABEL_STMT): continue
            st = u.stmt(c)
            if st is None:
                y = c                       # in a while's test: the test moves into the body
                while y is not None and y.kind != K.COMPOUND_STMT:
                    p = u.parent.get(nid(y))
                    if p is not None and p.kind == K.WHILE_STMT and nid(y) == nid(_kids(p)[0]) and _kids(p)[1].kind == K.COMPOUND_STMT:
                        b0 = _kids(p)[1].extent.start.offset; ind = _indent_at(src, p.extent.start.offset)
                        edit = [(p.extent.start.offset, b0 + 1, f"while (true) {{\n{ind}    if (!({u.text(_kids(p)[0])})) {{ break; }}")]; break
                    y = p
                if edit: break
                continue
            if u.maybe(c, st) or st.kind == K.DECL_STMT and len(_kids(st)) != 1: continue
            if cr._has_block(st) and st.kind != K.IF_STMT: continue
            scope = _kids(st)[0] if st.kind == K.IF_STMT else st
            if not (scope.extent.start.offset <= c.extent.start.offset < scope.extent.end.offset): continue
            if x.kind == K.DECL_REF_EXPR: same = lambda y: y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == x.referenced.hash
            else: same = lambda y: y.kind == x.kind and u.text(y) == u.text(x)
            a, b = c.extent.start.offset, c.extent.end.offset
            if any(same(y) and not (a <= y.extent.start.offset < b) for y, _ in _walk(scope)): continue
            ty = x.type.get_canonical().spelling
            if any(y.kind == K.CALL_EXPR and y.referenced is not None and y.referenced.canonical.hash in u.defs for y, _ in _walk(scope)) \
                    and (x.kind != K.DECL_REF_EXPR or u.parent.get(nid(x.referenced)) is None or u.parent[nid(x.referenced)].kind != K.DECL_STMT): continue   # a call may see x
            if post and st.kind in (K.IF_STMT, K.RETURN_STMT):
                v, xt = fresh(src, "p"), u.text(x); s0 = st.extent.start.offset; ind = _indent_at(src, s0)
                edit = [(s0, s0, f"{ty} {v} = {xt};\n{ind}{xt} = {xt} {op} 1;\n{ind}"), (a, b, v)]; break
            xt, s0, s1 = u.text(x), *_whole(u, st)
            ind = _indent_at(src, s0)
            stm = f"{xt} = {xt} {op} 1;" if c.kind == K.UNARY_OPERATOR else t + ";"
            edit = [(s1, s1, f"\n{ind}{stm}")] if post else [(s0, s0, f"{stm}\n{ind}")]
            edit.append((a, b, xt)); break
        if edit is None: return done
        _apply(path, src, edit)
        if refused(path, src, flags, "inner_effects"): return done
        done += 1
    return done


# ---------------------------------------------------------------- casts
_RANK = {"bool": (0, 1), "char": (1, 7), "signed char": (1, 7), "unsigned char": (0, 8), "short": (1, 15), "unsigned short": (0, 16),
         "int": (1, 31), "unsigned int": (0, 32), "long": (1, 63), "long long": (1, 63), "unsigned long": (0, 64), "unsigned long long": (0, 64)}
_MANT = {"float": 24, "double": 53}


def _keeps(a, b):
    """Converting any a to b keeps its value."""
    if a == b: return True
    if a in _RANK and b in _RANK:
        (sa, ba), (sb, bb) = _RANK[a], _RANK[b]
        return b != "bool" and (bb >= ba and (sb or not sa))
    if a in _RANK and b in _MANT: return _RANK[a][1] <= _MANT[b]
    return a == "float" and b == "double"


def _plain(t): return re.sub(r"\b(const|volatile) ", "", t.get_canonical().spelling).rstrip("&").strip()


def casts(path, flags):
    """A conversion C++ does by itself that can change a number (`int n = v.size();`, a double kept
    in an int, a negative int meeting an unsigned) is written out as the static_cast it is."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits, seen, bools, extra = [], set(), [], 0
    has_str = b"topstack::Str" in u.src
    def put(e, to, small=False):
        s = _strip(e)
        while s.kind == K.UNEXPOSED_EXPR and _kids(s): s = _strip(_kids(s)[0])
        a = _plain(s.type)
        if a not in _RANK and a not in _MANT or to not in _RANK and to not in _MANT or _keeps(a, to) and not small: return
        if s.kind in (K.INTEGER_LITERAL, K.CXX_BOOL_LITERAL_EXPR, K.CHARACTER_LITERAL) and to in _RANK and to != "bool" and not (to == "char" and s.kind == K.INTEGER_LITERAL): return
        if s.kind == K.UNARY_OPERATOR and re.fullmatch(r"-\s*\d+", u.text(s)) and _RANK.get(to, (0,))[0]: return
        if s.kind == K.FLOATING_LITERAL and to in _RANK and to not in ("bool", "char") and re.fullmatch(r"\d{1,9}\.0*", u.text(s).strip()) and e.extent == s.extent:      # V85: `int m = 3.0;`
            if (e.extent.start.offset, 0) not in seen: seen.add((e.extent.start.offset, 0)); bools.append((e.extent.start.offset, e.extent.end.offset, str(int(float(u.text(s))))))
            return
        lo, hi = e.extent.start.offset, e.extent.end.offset
        if (lo, hi) in seen or not u.src[lo:hi] or u.src[hi - 1:hi] == b";": return
        seen.add((lo, hi))
        if to == "bool":
            x = u.src[lo:hi].decode()
            if x.strip() in ("0", "1"): bools.append((lo, hi, "true" if x.strip() == "1" else "false")); return
            edits.append((lo, lo, "(")); edits.append((hi, hi, ") != 0")); return
        long = {"unsigned long": "std::size_t"}.get(to, to)
        # V69: `n = v.size() - 1;` in int: the same number, and an empty v gives -1 without wrapping
        if to == "int" and (m := re.fullmatch(r"([\w.>\[\]-]+\.size\(\)) *([-+]) *(\d+)", u.src[lo:hi].decode())):
            edits.append((lo, hi, f"(static_cast<int>({m[1]}) {m[2]} {m[3]})")); return
        edits.append((lo, lo, f"static_cast<{long}>(")); edits.append((hi, hi, ")"))
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if u.fn(c) is None: continue
        ks = _kids(c)
        if c.kind == K.VAR_DECL and _scalar(c.type) and p.kind != K.CXX_FOR_RANGE_STMT:
            i = [k for k in ks if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if i and i[-1].kind != K.INIT_LIST_EXPR: put(i[-1], _plain(c.type))
        elif c.kind == K.CXX_FOR_RANGE_STMT and u.parent.get(nid(c)) is not None and u.parent[nid(c)].kind == K.COMPOUND_STMT:   # V75: `for (int x : longs)`
            m = re.match(r"for\s*\(\s*(const\s+)?([\w:]+(?: \w+)*)\s+(\w+)\s*:\s*([\w.]+)\s*\)", u.text(c))
            v = next((k for k in ks if k.kind == K.VAR_DECL), None); b = _strip(ks[-1])
            r = next((k for k in ks if k.kind != K.VAR_DECL and k.kind != K.COMPOUND_STMT), None)
            if m and v is not None and _scalar(v.type) and v.type.kind != TK.LVALUEREFERENCE and b.kind == K.COMPOUND_STMT and r is not None:
                E = r.type.get_canonical().get_template_argument_type(0) if r.type.get_canonical().get_num_template_arguments() > 0 else None
                if E is not None and _scalar(E) and not _keeps(_plain(E), _plain(v.type)) and _plain(v.type) not in ("bool", "char"):
                    t = fresh(u.src, "y"); o = c.extent.start.offset
                    edits += [(o, o + len(m.group(0).encode()), f"for ({_plain(E)} {t} : {m[4]})"),
                              (b.extent.start.offset + 1, b.extent.start.offset + 1, f" {_plain(v.type)} {m[3]} = static_cast<{_plain(v.type)}>({t});")]
                    extra += 2
        elif c.kind in (K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and ks and ks[0].type.get_canonical().kind == TK.CHAR_S and u.is_stmt(c) and no_effects(ks[0]):
            t = u.text(c).strip(); x = u.text(ks[0]); m = re.match(r"\s*([-+*/%&|^]|<<|>>)=", u.src[ks[0].extent.end.offset:c.extent.end.offset].decode(errors="replace"))      # V75: `ch++;`, `ch += 2;`
            if t.startswith(("++", "--")) or t.endswith(("++", "--")): edits.append((c.extent.start.offset, c.extent.end.offset, f"{x} = static_cast<char>({x} {'+' if '++' in t else '-'} 1)")); extra += 1
            elif m and c.kind == K.COMPOUND_ASSIGNMENT_OPERATOR: edits.append((c.extent.start.offset, c.extent.end.offset, f"{x} = static_cast<char>({x} {m[1]} ({u.text(ks[1])}))")); extra += 1
        elif c.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and len(ks) == 2 and _plain(ks[0].type) == "float" and _plain(ks[1].type) == "double" and u.is_stmt(c) and no_effects(ks[0]) \
                and (m := re.match(r"\s*([-+*/])=", u.src[ks[0].extent.end.offset:ks[1].extent.start.offset].decode(errors="replace"))):              # V85: `sum += a * b;`, kept in a float
            x = u.text(ks[0]); edits.append((ks[0].extent.start.offset, ks[1].extent.start.offset, f"{x} = static_cast<float>({x} {m[1]} (")); edits.append((ks[1].extent.end.offset, ks[1].extent.end.offset, "))"))
        elif c.kind == K.BINARY_OPERATOR and u.op(c) == "=" and _scalar(ks[0].type): put(ks[1], _plain(ks[0].type))
        elif c.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and len(ks) == 2 and re.match(rb"\s*[|&^]=", u.src[ks[0].extent.end.offset:ks[1].extent.start.offset]) and _RANK.get(_plain(ks[0].type), (1, 0))[0] == 0 \
                and _RANK.get(_plain(ks[0].type), (1, 0))[1] >= 32 and _RANK.get(_plain(_strip(ks[1]).type), (0, 0))[0] and _strip(ks[1]).kind != K.INTEGER_LITERAL: put(ks[1], _plain(ks[0].type))      # V100: `word |= 1 << k;`
        elif (c.kind == K.RETURN_STMT and not _in_lambda(c)) and ks and _scalar(u.fn(c).result_type): put(ks[0], _plain(u.fn(c).result_type))
        elif c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in u.defs and c.referenced.kind in FUNC:
            for a, q in zip(c.get_arguments(), c.referenced.get_arguments()):
                if _scalar(q.type): put(a, _plain(q.type))
        elif c.kind == K.BINARY_OPERATOR and u.op(c) in ("+", "-", "*", "/", "%", "<", "<=", ">", ">=", "==", "!=", "&", "|", "^"):
            a, b = (_plain(_strip(k).type) for k in ks)
            if a in _RANK and b in _RANK:
                big = max((a, b), key=lambda z: (_RANK[z][1], ))
                if not _RANK[big][0] and _RANK[big][1] >= 32:
                    for k, z in zip(ks, (a, b)):
                        size = re.search(r"\.size\(\)$", u.text(ks[1] if k is ks[0] else ks[0]))
                        if _RANK[z][0] and not (size and u.op(c) in ("<", ">", "<=", ">=")) and _strip(k).kind != K.INTEGER_LITERAL: put(k, big)
                        elif not _RANK[z][0] and 1 < _RANK[z][1] < 32 and no_effects(k): put(k, big, small=True)      # V101: an unsigned char beside an unsigned goes through int
    if not edits and not bools: return 0
    edits += bools
    order = {id(e): i for i, e in enumerate(edits)}
    edits.sort(key=lambda e: (e[0], 0, -order[id(e)]) if e[2].startswith(")") else (e[0], 1, order[id(e)]))      # V100: what was opened last closes first (`(d & static_cast<T>(m)) != 0`)
    out, pos = [], 0
    for a, b, s in edits: out += [u.src[pos:a], s.encode()]; pos = b
    path.write_bytes(b"".join(out) + u.src[pos:])
    return 0 if refused(path, u.src, flags, "casts") else (len(edits) - len(bools)) // 2 + len(bools)


# ---------------------------------------------------------------- loops_to_while
def loops_to_while(path, flags):
    """`for (T i = a; c; inc) B` that is not `for (int i = <number>; i < <name or number>; ++i)`
    becomes `T i = a; while (c) { B inc; }`; a `continue` of the loop runs inc first. The counter is
    renamed when the function declares its name elsewhere. `for (;;)` becomes `while (true)`."""
    done = 0
    while True:
        u = Unit(path, flags)
        if u.errs: return done
        hit = None
        for c, par in _walk(u.tu.cursor):
            if c.kind != K.FOR_STMT or not _mine(c, path) or par is None or par.kind != K.COMPOUND_STMT: continue
            f = u.fn(c)
            if f is None: continue
            t = u.text(c)
            p0 = t.index("("); p1 = cr._match_paren(t, p0)
            parts = _split_semi(t[p0 + 1:p1 - 1])
            if len(parts) != 3: continue
            init, cond, inc = (x.strip() for x in parts)
            ds = _kids(c)[0] if init and _kids(c)[0].kind == K.DECL_STMT else None
            if init and ds is None and not init.replace(" ", "").count("="): continue
            m = re.fullmatch(r"(?:int|auto)\s+(\w+)\s*=\s*\d+", init)
            if m:
                v = m.group(1)
                if re.fullmatch(rf"{v}\s*<\s*(\w+|\w+(\.|->)size\(\)|static_cast<int>\(\w+\.size\(\)\))", cond) and \
                        re.fullmatch(rf"\+\+\s*{v}|{v}\s*\+\+|{v}\s*\+=\s*1", inc) and not _wide_bound(u, c): continue
            if ds is not None and any(k.kind != K.VAR_DECL for k in _kids(ds)): continue
            if ds is not None and any(k.type.kind == TK.POINTER for k in _kids(ds)): continue       # for_pointer's
            hit = (c, f, ds, init, cond, inc, t, p1); break
        if hit is None: return done
        c, f, ds, init, cond, inc, t, p1 = hit
        src, base = u.src, c.extent.start.offset
        ren = {}
        if ds is not None:
            for v in _kids(ds):
                if any(k.kind in (K.VAR_DECL, K.PARM_DECL) and k.spelling == v.spelling and k.hash != v.hash for k, _ in _walk(f)):
                    ren[v.hash] = (v, fresh(src, v.spelling + "_"))
        ed = []
        # by token, so names inside a macro's arguments (assert) are renamed too
        byname = {v.spelling: n for v, n in ren.values()}
        if any(k.kind == K.VAR_DECL and k.spelling in byname and k.hash not in ren for k, _ in _walk(c)):
            inner = next(k for k, _ in _walk(c) if k.kind == K.VAR_DECL and k.spelling in byname and k.hash not in ren)
            return done + _rename(path, u, inner, fresh(src, inner.spelling + "_")) and loops_to_while(path, flags) + done + 1
        prev = ""
        for tok in c.get_tokens():
            if tok.kind == cl.TokenKind.IDENTIFIER and tok.spelling in byname and prev not in (".", "->", "::"):
                ed.append((tok.extent.start.offset, tok.extent.end.offset, byname[tok.spelling]))
            prev = tok.spelling
        def sub(lo, hi, extra=()):
            out, pos = [], lo
            for a, b, s in sorted(set([e for e in ed if lo <= e[0] and e[1] <= hi]) | set(extra)):
                out += [src[pos:a].decode(), s]; pos = b
            return "".join(out) + src[pos:hi].decode()
        p0 = t.index("("); off = base + len(t[:p0 + 1].encode())
        seg = []
        for part in _split_semi(t[p0 + 1:p1 - 1]):
            n = len(part.encode()); seg.append((off, off + n)); off += n + 1
        ini, cnd, inc_ = (sub(*s).strip() for s in seg)
        incs = " ".join(x.strip() + ";" for x in cr._split_top(inc_)) if inc_ else ""
        body = _kids(c)[-1]
        conts = []
        def find(n):
            for k in _kids(n):
                if k.kind in LOOPS: continue
                if k.kind == K.CONTINUE_STMT: conts.append(k)
                find(k)
        find(body)
        extra = [(k.extent.start.offset, _semi_end(src, k.extent.end.offset), "{ " + (incs + " " if incs else "") + "continue; }") for k in conts]
        ind = _indent_at(src, base)
        if body.kind == K.COMPOUND_STMT:
            b, end = sub(body.extent.start.offset + 1, body.extent.end.offset - 1, extra).rstrip(), body.extent.end.offset
        else:
            end = _semi_end(src, body.extent.end.offset)
            b = f"\n{ind}    " + ("" if body.kind == K.NULL_STMT else sub(body.extent.start.offset, end, extra))
        if ds is not None:
            # one declaration per name, each with its own type
            vs = _kids(ds)
            if len(vs) > 1:
                ini = f"\n{ind}".join(f"{cr._tyname(v.type)} {ren[v.hash][1] if v.hash in ren else v.spelling}" +
                                      _init_of(u, v, sub) + ";" for v in vs)[:-1]
        else:
            ini = f";\n{ind}".join(cr._split_top(ini))
        out = (ini + f";\n{ind}" if ini else "") + f"while ({cnd or 'true'}) {{{b}" + (f"\n{ind}    {incs}" if incs else "") + f"\n{ind}}}"
        _apply(path, src, [(base, end, out)])
        done += 1
        if done > 200: return done


def _rename(path, u, d, new):
    """Renames a local variable declared in an inner block of a loop."""
    b = d
    while b.kind not in (K.COMPOUND_STMT, *LOOPS): b = u.parent.get(nid(b))
    prev, ed = "", []
    for tok in b.get_tokens():
        o = tok.extent.start.offset
        if tok.kind == cl.TokenKind.IDENTIFIER and tok.spelling == d.spelling and o >= d.location.offset and prev not in (".", "->", "::"):
            ed.append((o, tok.extent.end.offset, new))
        prev = tok.spelling
    _apply(path, u.src, ed)
    return 1


def _init_of(u, v, sub):
    ks = [k for k in _kids(v) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
    return f" = {sub(ks[-1].extent.start.offset, ks[-1].extent.end.offset)}" if ks else " = 0"


def _split_semi(s):
    out, depth, cur, q = [], 0, "", None
    i = 0
    while i < len(s):
        ch = s[i]
        if q:
            if ch == "\\": cur += s[i:i + 2]; i += 2; continue
            if ch == q: q = None
        elif ch in "\"'": q = ch
        elif ch in "([{": depth += 1
        elif ch in ")]}": depth -= 1
        if ch == ";" and depth == 0 and not q: out.append(cur); cur = ""
        else: cur += ch
        i += 1
    return out + [cur]


def _wide_bound(u, c):
    """The bound of `i < n` is a name that is not an int, or that the loop changes."""
    ks = _kids(c)
    if len(ks) != 4 or len(_kids(ks[1])) != 2: return False
    b = _strip(_kids(ks[1])[1])
    if b.kind == K.MEMBER_REF_EXPR: return True
    if b.kind != K.DECL_REF_EXPR: return False
    return b.type.get_canonical().kind != TK.INT or cr._assigned_in(ks[3], b.referenced.hash)


# ---------------------------------------------------------------- swaps
def _swapper(u, f):
    """V75: `void swap(int& a, int& b) { int t = a; a = b; b = t; }`, whatever its name."""
    ps = list(f.get_arguments()); b = _kids(_body(f)) if _body(f) is not None else []
    if len(ps) != 2 or len(b) not in (3, 4) or not all(q.type.kind == TK.LVALUEREFERENCE and _scalar(q.type.get_pointee()) for q in ps): return False
    t = re.sub(r"\s+", "", u.src[b[0].extent.start.offset:_body(f).extent.end.offset - 1].decode(errors="replace"))
    t = re.sub(r"^[a-z]+?(\w+);\1=", r"int\1=", t)                      # V78: `int t; t = a;`
    x, y = ps[0].spelling, ps[1].spelling
    return any(re.fullmatch(rf"\w+?(\w+)={p};{p}={q};{q}=(\w+);", t) and re.search(rf"={q};{q}=(\w+);$", t)[1] in re.match(rf"(\w+)={p};", t)[1] for p, q in ((x, y), (y, x)))


def swaps(path, flags):
    """`std::swap(x, y);` of two numbers -> `T t = x; x = y; y = t;`."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or not _mine(c, path) or not u.is_stmt(c) or c.spelling != "swap" and (c.referenced is None or c.referenced.canonical.hash not in u.defs or "swap" not in c.spelling.lower()): continue
        a = list(c.get_arguments())
        if len(a) == 2 and c.referenced is not None and c.referenced.canonical.hash in u.defs and _swapper(u, u.defs[c.referenced.canonical.hash]) \
                and any(_strip(x).kind == K.ARRAY_SUBSCRIPT_EXPR or _strip(x).spelling == "operator[]" for x in a) and all(no_effects(x) for x in a):
            t = fresh(u.src, "t"); x, y = u.text(a[0]), u.text(a[1]); ind = _indent_at(u.src, c.extent.start.offset); ty = a[0].type.get_canonical().spelling
            edits.append((c.extent.start.offset, _semi_end(u.src, c.extent.end.offset), f"{ty} {t} = {x};\n{ind}{x} = {y};\n{ind}{y} = {t};")); continue
        if len(a) != 2 or not all(_scalar(x.type) and no_effects(x) for x in a): continue
        if c.referenced is not None and c.referenced.location.file is not None and _mine(c.referenced, path): continue
        t = fresh(u.src, "t"); x, y = u.text(a[0]), u.text(a[1])
        ind = _indent_at(u.src, c.extent.start.offset)
        ty = a[0].type.get_canonical().spelling
        edits.append((c.extent.start.offset, _semi_end(u.src, c.extent.end.offset), f"{ty} {t} = {x};\n{ind}{x} = {y};\n{ind}{y} = {t};"))
    if edits: _apply(path, u.src, edits)
    return len(edits)


# ---------------------------------------------------------------- arrays_to_vectors
def _elem_ptr(t):
    """The number type T for T*, T[] or unique_ptr<T[]>; None for others (char strings included)."""
    c = t.get_canonical()
    if c.kind == TK.LVALUEREFERENCE: return None
    if c.kind == TK.POINTER: e = c.get_pointee()
    elif c.kind in (TK.INCOMPLETEARRAY, TK.CONSTANTARRAY, TK.VARIABLEARRAY): e = c.element_type
    elif re.match(r"std::unique_ptr<[\w ]+\[\]", c.spelling): e = c.get_template_argument_type(0).element_type
    else: return None
    e = e.get_canonical()
    if e.kind == TK.RECORD:                               # V75: an array of plain structs (a pointer to one has other uses, and stays)
        d = e.get_declaration()
        return d.spelling if d.spelling and re.fullmatch(r"\w+", d.spelling) and re.sub(r"^const ", "", e.spelling) == d.spelling and _plain_struct(e) else None
    return re.sub(r"^const ", "", e.spelling) if _scalar(e) else None


def _fill(T): return _zero(T) if re.sub(r"\b(unsigned|signed|long|short|int|char|bool|float|double) ?", "", T) == "" else T + "{}"


def _alloc(u, e, el):
    """(size text, fill text or None, brace list or None) when e makes an array of el, else None."""
    e = _strip(e)
    while e.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR, K.CXX_REINTERPRET_CAST_EXPR) and _kids(e): e = _strip(_kids(e)[-1])
    t = u.text(e)
    if e.kind == K.CXX_NEW_EXPR:
        m = re.match(r"(?:::\s*)?new\s*(?:\(\s*std\s*::\s*nothrow\s*\)\s*)?[\w:\s]+?\[", t)
        if not m: return None
        j = cr._match_paren(t, m.end() - 1)
        size, rest = t[m.end():j - 1].strip(), t[j:].strip()
        if rest in ("", "()", "{}"): return size, None, None
        if rest.startswith("{") and rest.endswith("}"): return size, None, rest
        return None
    if e.kind == K.CALL_EXPR and e.spelling in ("malloc", "calloc"):
        a = [u.text(x).strip() for x in e.get_arguments()]
        so = r"sizeof\s*(?:\(\s*[\w :]+\s*\)|\(\s*\*\s*\w+\s*\)|\*\s*\w+|\(\s*\w+\[0\]\s*\))"
        if e.spelling == "calloc" and len(a) == 2:
            if re.fullmatch(so, a[1]): return a[0], None, None
            if re.fullmatch(so, a[0]): return a[1], None, None
        if e.spelling == "malloc" and len(a) == 1:
            if re.fullmatch(so, a[0]) and _fill(el) == _zero(el): return "1", None, None              # V75: one number, used as an array of one
            m = re.fullmatch(rf"(.+?)\s*\*\s*{so}", a[0], re.S) or re.fullmatch(rf"{so}\s*\*\s*(.+)", a[0], re.S)
            if m and (simple(m.group(1)) or re.fullmatch(r"\(.*\)", m.group(1), re.S)): return m.group(1), None, None
        return None
    if e.kind == K.CALL_EXPR and e.spelling == "make_unique" and re.search(r"\[\s*\]\s*>\s*\(", t):
        a = list(e.get_arguments())
        return (u.text(a[0]), None, None) if len(a) == 1 else None
    return None


class Groups:
    """Union-find over the places a container's storage flows through, with the edits each place
    needs. A group with a use that has no form is dropped as a whole."""
    def __init__(self): self.up, self.bad, self.edits, self.live = {}, set(), {}, set()
    def find(self, a):
        self.up.setdefault(a, a)
        while self.up[a] != a: a = self.up[a]
        return a
    def join(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b: return
        self.up[a] = b
        if a in self.bad: self.bad.add(b)
        if a in self.live: self.live.add(b)
        self.edits.setdefault(b, []).extend(self.edits.pop(a, []))
    def drop(self, a):
        if DEBUG and self.find(a) not in self.bad:
            fr = sys._getframe(1); names = {k: v for k, v in fr.f_locals.items() if k in ("c", "d", "nm", "x")}
            print(f"    [{fr.f_code.co_name}:{fr.f_lineno}] left as written: " + ", ".join(
                f"{v if isinstance(v, str) else v.spelling + ' line ' + str(v.location.line)}" for v in names.values() if isinstance(v, (str, cl.Cursor))) + next((
                    " | " + Path(v.location.file.name).read_text(errors="replace").split("\n")[v.location.line - 1].strip()[:150] for v in (names.get("c"), names.get("x"), names.get("d")) if isinstance(v, cl.Cursor) and v.location.file is not None), ""), file=sys.stderr)
        self.bad.add(self.find(a))
    def mark(self, a): self.live.add(self.find(a))
    def edit(self, a, *e): self.edits.setdefault(self.find(a), []).append(e)
    def chosen(self): return {r for r in self.up if self.up[r] == r and r in self.live and r not in self.bad}


def _above(u, c):
    c = u.parent.get(nid(c))
    while c is not None:
        yield c
        c = u.parent.get(nid(c))


def _uses(u, keys):
    """(name or member expression, declaration key) for each use of a tracked declaration."""
    for c, _ in _walk(u.tu.cursor):
        if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _mine(c, u.path):
            k = key(c.referenced)
            if k in keys: yield c, k


def _decls(u, elem_of):
    """{key: [declarations]} of the variables, fields and parameters whose type elem_of accepts."""
    out = {}
    for c, p in _walk(u.tu.cursor):
        if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(c, u.path):
            k = key(c)
            if k and elem_of(c.type): out.setdefault(k, []).append(c)
    return out


def _callee(u, call):
    r = call.referenced
    return None if r is None else u.defs.get(r.canonical.hash)


def arrays_to_vectors(path, flags):
    """See the module's text. The rewritten program is plain C++ with std::vector."""
    u = Unit(path, flags)
    if u.errs: return 0
    src, g = u.src, Groups()
    decls = _decls(u, _elem_ptr)
    rets = {}
    for f in u.fns:
        if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and f.result_type.get_canonical().kind == TK.POINTER and _elem_ptr(f.result_type):
            rets[("r", f.canonical.hash)] = f
    if not decls: return 0
    el = {k: _elem_ptr(ds[0].type) for k, ds in decls.items()} | {k: _elem_ptr(f.result_type) for k, f in rets.items()}
    keys = set(decls)
    fixed = {k for k, ds in decls.items() if ds[0].type.get_canonical().kind == TK.CONSTANTARRAY}
    for k in list(keys) + list(rets): g.find(k)
    def join(a, b):
        if el[a] != el[b]: g.drop(a); g.drop(b)
        g.join(a, b)
    def source(k, e, node, decl):
        """k is given e: an allocation, null, or a call of a function that returns such an array."""
        e = _strip(e)
        al = _alloc(u, e, el[k])
        T = el[k]
        if al is not None:
            size, _, braces = al
            g.mark(k)
            if decl is None:
                if braces: g.edit(k, *_whole(u, node), f"{u.text(_kids(node)[0])} = {braces};")
                else: g.edit(k, *_whole(u, node), f"{u.text(_kids(node)[0])}.assign({size}, {_fill(T)});")
                return None
            return braces if braces else f"({size})"
        x = e                                              # V75: `a = (T*)realloc(a, n * sizeof(T));`
        while x.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR) and _kids(x): x = _strip(_kids(x)[-1])
        if decl is None and x.kind == K.CALL_EXPR and x.spelling == "realloc" and len(list(x.get_arguments())) == 2:
            a = list(x.get_arguments()); z = u.text(a[1]).strip(); z = z[1:-1].strip() if re.fullmatch(r"\((?:[^()]|\([^()]*\))*\)", z) and not re.match(r"\([^()]*\)\s*\*", z) else z
            so = r"\(?\s*sizeof\s*(?:\(\s*[\w :]+\s*\)|\(\s*\*\s*[\w.>-]+\s*\)|\*\s*\w+)\s*\)?"
            m = re.fullmatch(rf"(.+?)\s*\*\s*{so}", z, re.S) or re.fullmatch(rf"{so}\s*\*\s*(.+)", z, re.S)
            if m and u.text(a[0]).strip() == u.text(_kids(node)[0]).strip() and _fill(T) == _zero(T):
                g.mark(k); g.edit(k, *_whole(u, node), f"{u.text(_kids(node)[0])}.resize({m[1].strip()});"); return None
        if cr._is_null(e):
            if decl is None: g.edit(k, *_whole(u, node), f"{u.text(_kids(node)[0])}.clear();")
            return ""
        if e.kind == K.CALL_EXPR and _callee(u, e) is not None and ("r", _callee(u, e).canonical.hash) in rets:
            join(k, ("r", _callee(u, e).canonical.hash))
            return None if decl is None else f" = {u.text(e)}"
        if decl is None and moved(e, node): join(k, key(ref(e))); g.edit(k, *_whole(u, node), f"{u.text(_kids(node)[0])} = {u.text(e)};"); return None
        g.drop(k); return None
    def moved(e, node):
        """V86: `a = b;` where b is a local array that nothing uses afterwards: a copy of it does the same."""
        if e.kind != K.DECL_REF_EXPR or e.referenced is None or e.referenced.kind != K.VAR_DECL or key(ref(e)) not in keys or key(ref(e)) in fixed: return False
        f = u.fn(node); l = _strip(_kids(node)[0])
        return f is not None and u.is_stmt(node) and _last_use(u, f, e) and l.kind in (K.MEMBER_REF_EXPR, K.DECL_REF_EXPR) and key(ref(l)) in keys and key(ref(l)) not in fixed and key(ref(l)) != key(ref(e))
    # declarations
    for k, ds in decls.items():
        T = el[k]
        for d in ds:
            t = d.type.get_canonical()
            p = u.parent.get(nid(d))
            if d.kind == K.PARM_DECL:
                f = d.semantic_parent
                if f is None or f.canonical.hash not in u.defs or f.spelling == "main" or _kids(d) and any(
                        x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.INTEGER_LITERAL) for x in _kids(d)): g.drop(k); continue
                g.edit(k, d.extent.start.offset, d.extent.end.offset, f"std::vector<{T}>& {d.spelling}")
                continue
            if d.kind == K.FIELD_DECL:
                if t.kind == TK.CONSTANTARRAY or _shares_line(u, d): g.drop(k); continue
                init = [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
                if init and not cr._is_null(init[-1]): g.drop(k); continue
                g.edit(k, d.extent.start.offset, d.extent.end.offset, f"std::vector<{T}> {d.spelling}")
                continue
            if p is not None and p.kind == K.TRANSLATION_UNIT and t.kind == TK.POINTER:       # V70: `T* p;` at file scope
                init = [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
                if init and not cr._is_null(init[-1]) or sum(1 for x in _kids(p) if x.extent.start.offset == d.extent.start.offset and _mine(x, path)) != 1 \
                        or len(ds) != 1 or "extern" in u.text(d).split(): g.drop(k); continue
                g.edit(k, d.extent.start.offset, _semi_end(src, d.extent.end.offset), f"static std::vector<{T}> {d.spelling};")
                continue
            # a local (or global) variable, declared alone
            if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: g.drop(k); continue
            if re.search(r"\bstatic\b", u.text(d)): g.drop(k); continue
            s0, s1 = p.extent.start.offset, _semi_end(src, p.extent.end.offset)
            init = [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if t.kind == TK.VARIABLEARRAY:                 # V75: `int a[n];`
                m = re.fullmatch(r"[\w\s]*?\b" + re.escape(d.spelling) + r"\s*\[(.*)\]", u.text(d).strip(), re.S)
                if not m or init and any(x.kind == K.INIT_LIST_EXPR for x in init) or "][" in m[1].replace(" ", "") or re.search(rf"sizeof\s*\(?\s*{re.escape(d.spelling)}\b", u.text(u.fn(d))): g.drop(k); continue
                g.mark(k); g.edit(k, s0, s1, f"std::vector<{T}> {d.spelling}({m[1].strip()});"); continue
            if t.kind == TK.CONSTANTARRAY:
                n = t.element_count
                il = next((x for x in init if x.kind == K.INIT_LIST_EXPR), None)
                if n > 4096: g.drop(k); continue
                if il is None:
                    if any(x.kind == K.STRING_LITERAL for x in init): g.drop(k); continue
                    g.edit(k, s0, s1, f"std::vector<{T}> {d.spelling}({n});"); continue
                vals = [u.text(x) for x in _kids(il)]
                if n - len(vals) > 64: g.drop(k); continue
                vals += [_fill(T)] * (n - len(vals))
                g.edit(k, s0, s1, f"std::vector<{T}> {d.spelling} = {{{', '.join(vals)}}};")
                continue
            if t.kind != TK.POINTER:          # unique_ptr<T[]> a(new T[n]); / = std::make_unique<T[]>(n);
                e = next((x for i in init for x, _ in _walk(i) if x.kind == K.CXX_NEW_EXPR or x.kind == K.CALL_EXPR and x.spelling == "make_unique"), None)
                if e is None: g.drop(k); continue
                how = source(k, e, d, d)
            else:
                how = source(k, init[-1], d, d) if init else ""
            if how is not None: g.edit(k, s0, s1, f"std::vector<{T}> {d.spelling}{' = ' if how.startswith('{') else ''}{how};")
    # uses
    for c, k in _uses(u, keys):
        p = u.up(c)
        nm = u.text(c)
        if p is None or u.src[c.location.offset:c.location.offset + len(c.spelling)].decode(errors="replace") != c.spelling:
            if p is not None and p.kind == K.CALL_EXPR and _callee(u, p) is not None:
                for i, a in enumerate(p.get_arguments()):
                    if _strip(a).hash == c.hash and ("p", _callee(u, p).canonical.hash, i) in keys: join(k, ("p", _callee(u, p).canonical.hash, i))
            g.drop(k); continue                 # written by a macro: no text to edit
        q = p
        while q is not None and q.kind in (K.UNARY_OPERATOR, K.ARRAY_SUBSCRIPT_EXPR, K.CXX_UNARY_EXPR) and q.kind != K.CXX_UNARY_EXPR: q = u.up(q)
        if q is not None and q.kind == K.CXX_UNARY_EXPR and u.text(q).startswith("sizeof"): continue    # part of a size
        if p.kind == K.CONSTRUCTOR:          # a constructor's `field(new T[n])`
            ks = _kids(p); i = next((i for i, x in enumerate(ks) if x.hash == c.hash), None)
            e = ks[i + 1] if i is not None and i + 1 < len(ks) else None
            if e is None: g.drop(k); continue
            n = next((x for x, _ in _walk(e) if x.kind == K.CXX_NEW_EXPR), e)
            al = _alloc(u, n, el[k])
            if al is not None and not al[2]: g.mark(k); g.edit(k, n.extent.start.offset, n.extent.end.offset, al[0])
            elif cr._is_null(e): g.edit(k, e.extent.start.offset, e.extent.end.offset, "")
            else: g.drop(k)
            continue
        if p.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(p)[0]).hash == c.hash or p.kind == K.CALL_EXPR and p.spelling == "operator[]":
            q = u.up(p)
            if q is not None and q.kind == K.UNARY_OPERATOR and u.text(q).startswith("&"): g.drop(k)
            continue
        if p.kind == K.UNARY_OPERATOR and u.text(p).startswith("*"):
            q = u.up(p)
            if q is not None and q.kind == K.UNARY_OPERATOR and u.text(q).startswith("&"): g.drop(k); continue
            g.edit(k, p.extent.start.offset, p.extent.end.offset, f"{nm}[0]"); continue
        if p.kind == K.BINARY_OPERATOR and u.op(p) == "+":
            q = u.up(p); other = next(x for x in _kids(p) if _strip(x).hash != c.hash)
            if q is not None and q.kind == K.UNARY_OPERATOR and u.text(q).startswith("*"):
                g.edit(k, q.extent.start.offset, other.extent.start.offset, f"{nm}[")
                g.edit(k, other.extent.end.offset, q.extent.end.offset, "]"); continue
            if q is not None and q.kind == K.CALL_EXPR and _algo_args(u, q, c, k, keys, g, el): continue
            g.drop(k); continue
        if p.kind == K.CXX_DELETE_EXPR and u.is_stmt(p) or p.kind == K.CALL_EXPR and p.spelling == "free" and _callee(u, p) is None and u.is_stmt(p):
            if p.kind == K.CXX_DELETE_EXPR and not re.match(r"(?:::\s*)?delete\s*\[", u.text(p)): g.drop(k); continue
            f = u.fn(p)
            if f is None: g.drop(k); continue
            last = f.kind == K.DESTRUCTOR or (c.kind == K.DECL_REF_EXPR and c.referenced.kind == K.VAR_DECL and _last_use(u, f, c))
            g.edit(k, *_whole(u, p), "" if last else f"{nm}.clear();")
            continue
        if p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and _strip(_kids(p)[0]).hash == c.hash:
            if not u.is_stmt(p) or k in fixed: g.drop(k); continue
            source(k, _kids(p)[1], p, None); continue
        if p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and _strip(_kids(p)[1]).hash == c.hash and moved(c, p): continue           # its left side has the edit
        # V77: a local set once, by an allocation: it is not null, whatever its size (an allocation that fails stops the program)
        isnull = p.kind == K.BINARY_OPERATOR and u.op(p) == "==" and any(cr._is_null(x) for x in _kids(p)) or p.kind == K.UNARY_OPERATOR and u.text(p).startswith("!")
        if (isnull or p.kind == K.BINARY_OPERATOR and u.op(p) == "!=" and any(cr._is_null(x) for x in _kids(p))) and _set_once(u, c):
            q, x = u.up(p), p
            while q is not None and q.kind in (K.PAREN_EXPR, K.UNEXPOSED_EXPR): q, x = u.up(q), q
            if isnull and q is not None and q.kind == K.IF_STMT and len(_kids(q)) == 2 and _kids(q)[0].hash == x.hash and u.is_stmt(q): g.edit(k, *_whole(u, q), "")
            else: g.edit(k, p.extent.start.offset, p.extent.end.offset, "false" if isnull else "true")
            continue
        if p.kind == K.BINARY_OPERATOR and u.op(p) in ("==", "!=") and any(cr._is_null(x) for x in _kids(p)):
            g.edit(k, p.extent.start.offset, p.extent.end.offset, ("" if u.op(p) == "==" else "!") + f"{nm}.empty()"); continue
        if p.kind == K.UNARY_OPERATOR and u.text(p).startswith("!"):
            g.edit(k, c.extent.start.offset, c.extent.end.offset, f"(!{nm}.empty())"); continue
        if (p.kind == K.RETURN_STMT and not _in_lambda(p)):
            f = u.fn(p)
            if f is not None and ("r", f.canonical.hash) in rets and c.kind == K.DECL_REF_EXPR and c.referenced.kind == K.VAR_DECL and k not in fixed:
                join(k, ("r", f.canonical.hash)); continue
        if p.kind == K.CALL_EXPR:
            f = _callee(u, p)
            args = [_strip(a) for a in p.get_arguments()]
            i = next((i for i, a in enumerate(args) if a.hash == c.hash), None)
            if f is not None and i is not None:
                pk = ("p", f.canonical.hash, i)
                if pk in keys: join(k, pk); continue
            if f is None and _algo_args(u, p, c, k, keys, g, el): continue
            if f is None and p.spelling == "realloc" and i == 0:       # its assignment has a form (source), or drops the group
                q = u.up(p)
                while q is not None and q.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR): q = u.up(q)
                if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and u.is_stmt(q) and u.text(_kids(q)[0]).strip() == nm.strip(): continue
        g.drop(k)
    # a function's results: each return gives a tracked local, and every call's result has a place
    for k, f in rets.items():
        for x, _ in _walk(_body(f)):
            if (x.kind == K.RETURN_STMT and not _in_lambda(x)):
                r = _strip(_kids(x)[0]) if _kids(x) else None
                rk = key(ref(r)) if r is not None else None
                if rk not in keys or rk[0] != "v":
                    g.drop(k)
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.FUNCTION_DECL and c.canonical.hash == f.canonical.hash and _mine(c, path):
                toks = list(c.get_tokens()); nm = next(t for t in toks if t.spelling == c.spelling)
                t0 = c.extent.start.offset
                pre = re.match(r"(?:(?:static|inline)\s+)*", src[t0:nm.extent.start.offset].decode()).group(0)
                g.edit(k, t0 + len(pre), nm.extent.start.offset, f"std::vector<{el[k]}> ")
            if c.kind == K.CALL_EXPR and _mine(c, path) and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash:
                p = u.up(c)
                if p is None or not (p.kind == K.VAR_DECL or p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and u.is_stmt(p)): g.drop(k)
        if f.kind != K.FUNCTION_DECL: g.drop(k)
    # a parameter that only fixed local arrays reach: worth it when the function is in the group
    for (a) in keys:
        if a[0] == "p" and any(b in fixed and g.find(b) == g.find(a) for b in keys): g.mark(a)
    ch = g.chosen()
    edits = [e for r in ch for e in g.edits.get(r, [])]
    if not edits: return 0
    if overlaps(edits): return 0
    n = sum(1 for k in keys if g.find(k) in ch)
    if b"#include <vector>" not in src: edits.append((0, 0, "#include <vector>\n"))
    # a macro use cannot be edited where it is expanded
    _apply(path, src, sorted(set(edits)))
    if refused(path, src, flags, "arrays_to_vectors"): return 0
    return n


def _zero(T): return {"bool": "false", "double": "0.0", "float": "0.0f"}.get(T, "0" if re.fullmatch(r"(?:(?:un)?signed |long |short )*(?:int|long|char|short|unsigned|signed)|\w+_t|std::\w+_t", T) else f"static_cast<{T}>(0)")


def _whole(u, n):
    return n.extent.start.offset, _semi_end(u.src, n.extent.end.offset)


def _shares_line(u, d):
    """The field is declared together with others (`int *a, *b;`)."""
    p = d.semantic_parent
    return any(k.kind == K.FIELD_DECL and k.hash != d.hash and k.extent.start.offset == d.extent.start.offset for k in _kids(p))


def _set_once(u, c):
    """c names a local whose initializer allocates and that nothing sets, frees or takes the address of before c."""
    d = c.referenced if c.kind == K.DECL_REF_EXPR else None
    if d is None or d.kind != K.VAR_DECL or u.fn(d) is None or not _kids(d): return False
    if not any(x.kind == K.CXX_NEW_EXPR or x.kind == K.CALL_EXPR and x.spelling in ("malloc", "calloc") for x, _ in _walk(_kids(d)[-1])): return False
    for x, _ in _walk(u.fn(d)):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != d.hash: continue
        q = u.up(x)
        if q is None or q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _strip(_kids(q)[0]).hash == x.hash: return False
        if q.kind == K.UNARY_OPERATOR and u.text(q).startswith("&"): return False
        if (q.kind == K.CXX_DELETE_EXPR or q.kind == K.CALL_EXPR and q.spelling in ("free", "realloc")) and x.extent.start.offset < c.extent.start.offset: return False
    return True


def _last_use(u, f, c):
    """No later use of c's variable in f, and c is not in a loop the variable is declared outside of."""
    d = c.referenced
    for x, _ in _walk(f):
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash and x.location.offset > c.location.offset: return False
    p = u.parent.get(nid(c))
    while p is not None and p.hash != f.hash:
        if p.kind in LOOPS and not (p.extent.start.offset <= d.extent.start.offset < p.extent.end.offset): return False
        p = u.parent.get(nid(p))
    return True


def _algo_args(u, call, c, k, keys, g, el):
    """A library call on a whole array: memset(a, 0, ...), std::sort(a, a + n), std::fill(a, a + n, x),
    std::reverse, std::accumulate, ...: the iterators become the vector's."""
    a = [_strip(x) for x in call.get_arguments()]
    nm, t = u.text(c), call.spelling
    if t == "memset" and len(a) == 3 and a[0].hash == c.hash and u.is_stmt(call) and u.text(a[1]).strip() in ("0", "false", "'\\0'"):
        size = u.text(a[2])
        so = rf"sizeof\s*(?:\(\s*(?:\*\s*{re.escape(nm)}|[\w :]+)\s*\)|\*\s*{re.escape(nm)})"
        n = re.sub(rf"\*\s*{so}|{so}\s*\*", "", size).strip()
        if re.fullmatch(rf"sizeof\s*\(?\s*{re.escape(nm)}\s*\)?", size.strip()): n = f"static_cast<int>({nm}.size())"
        elif "sizeof" in n or n == size.strip() and el[k] not in ("char", "unsigned char", "signed char", "bool"): return False
        g.mark(k)
        g.edit(k, *_whole(u, call), f"std::fill({nm}.begin(), {nm}.begin() + ({n}), {_zero(el[k])});")
        return True
    if t in ("sort", "reverse", "fill", "iota", "accumulate", "max_element", "min_element", "is_sorted", "count") and len(a) >= 2:
        q = a[1]
        if a[0].hash == c.hash:
            if key(ref(a[0])) != k: return False
            if not (q.kind == K.BINARY_OPERATOR and u.op(q) == "+" and key(ref(_kids(q)[0])) == k): return False
            g.edit(k, c.extent.start.offset, c.extent.end.offset, f"{nm}.begin()"); return True
        if q.kind == K.BINARY_OPERATOR and u.op(q) == "+" and _strip(_kids(q)[0]).hash == c.hash and key(ref(a[0])) == k:
            g.edit(k, c.extent.start.offset, c.extent.end.offset, f"{nm}.begin()"); return True
    return False


# ---------------------------------------------------------------- write_instances
def _targs(c):
    """The template arguments of a specialization, as C++ text, or None."""
    n = c.get_num_template_arguments()
    out = []
    for i in range(max(n, 0)):
        try: kd = c.get_template_argument_kind(i)
        except ValueError: return None                  # a kind the Python bindings do not know
        if kd == cl.TemplateArgumentKind.TYPE:
            s = c.get_template_argument_type(i).get_canonical().spelling
            if "lambda" in s or "(anonymous" in s: return None
            out.append(s)
        elif kd == cl.TemplateArgumentKind.INTEGRAL: out.append(str(c.get_template_argument_value(i)))
        else: return None
    return tuple(out) or None


def _tparams(c):
    ks = [k for k in _kids(c) if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER, K.TEMPLATE_TEMPLATE_PARAMETER)]
    if any(k.kind == K.TEMPLATE_TEMPLATE_PARAMETER or not k.spelling for k in ks): return None
    return [k.spelling for k in ks]


def _after_head(u, c):
    """Offset just past `template <...>` at the start of c, or None."""
    t = u.text(c)
    m = re.match(r"template\s*<", t)
    if not m: return None
    d, i = 1, m.end()
    while i < len(t) and d:
        d += {"<": 1, ">": -1}.get(t[i], 0); i += 1
    while i < len(t) and t[i].isspace(): i += 1
    return c.extent.start.offset + len(t[:i].encode())


def _with(u, c, lo, hi, names, extra=()):
    """The text of [lo, hi) with template parameters replaced by their arguments."""
    ed = list(extra)
    for tok in c.get_tokens():
        o = tok.extent.start.offset
        if tok.spelling in names and lo <= o < hi and tok.kind == cl.TokenKind.IDENTIFIER:
            ed.append((o, tok.extent.end.offset, names[tok.spelling]))
    out, pos = [], lo
    for a, b, s in sorted(set(ed)):
        if a < pos: continue
        out += [u.src[pos:a].decode(), s]; pos = b
    return "".join(out) + u.src[pos:hi].decode()


def _angle_end(src, o):
    """Just past a `<...>` that starts at or after o (blanks between), else o."""
    i = o
    while src[i:i + 1] in (b" ", b"\t"): i += 1
    if src[i:i + 1] != b"<": return o
    d = 0
    while i < len(src):
        d += {b"<": 1, b">": -1}.get(src[i:i + 1], 0); i += 1
        if d == 0: return i
    return o


_ARRAYISH = re.compile(r"\bnew\b|\bstd\s*::|\[|\bvector\b|\bcout\b|\bassert\b|\*")


def _template_copies(u, c, name, insts):
    src = u.src; lo, hi = c.extent.start.offset, _semi_end(src, c.extent.end.offset); body = src[lo:hi].decode()
    if any(x.semantic_parent is not None and x.semantic_parent.hash == c.hash and x.lexical_parent is not None and x.lexical_parent.hash != c.hash for x, _ in _walk(u.tu.cursor)): return None
    norm = lambda t: re.sub(r"\s", "", t).replace("std::basic_string<char>", "std::string").replace("std::", "")
    key_ = {tuple(norm(x) for x in i): f"{name}_{k}" for k, i in enumerate(insts, 1)}
    if any(f"{n}".encode() in src for n in key_.values()): return None
    ed = [(lo, hi, "\n".join(re.sub(rf"\b{name}\b", n, body) for n in key_.values()))]
    code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', lambda m: b" " * len(m[0]), src, flags=re.S)
    for m in re.finditer(rb"\b" + name.encode() + rb"\b", code):
        if lo <= m.start() < hi: continue
        e = _angle_end(src, m.end())
        if e == m.end(): return None
        a = tuple(norm(x) for x in cr._split_top(src[m.end():e].decode().strip()[1:-1]))
        if a not in key_: return None
        ed.append((m.start(), m.end(), key_[a]))
    return sorted(ed)


def _own_calls(u, c, name, ps):
    """Where the template c calls itself, when each argument whose parameter has a type of the template is a variable of that same type; else []."""
    bare = lambda t: re.sub(r"\s+", "", re.sub(r"\bconst\b|&", "", t)); mine = [p for p in _kids(c) if p.kind == K.PARM_DECL]; out = []
    for x, _ in _walk(c):
        if x.kind != K.CALL_EXPR or not _kids(x): continue
        f = _strip(_kids(x)[0]); r = f if f.kind == K.OVERLOADED_DECL_REF else next((k for k, _ in _walk(f) if k.kind == K.OVERLOADED_DECL_REF), None)
        if r is None or r.spelling != name: continue
        a = _kids(x)[1:]
        if len(a) != len(mine): return []
        for e, p in zip(a, mine):
            e = _strip(e)
            if any(re.search(rf"\b{re.escape(q)}\b", p.type.spelling) for q in ps) and (e.kind != K.DECL_REF_EXPR or bare(e.type.spelling) != bare(p.type.spelling)): return []
        out.append(r.location.offset)
    refs = sum(1 for x, _ in _walk(c) if x.kind == K.OVERLOADED_DECL_REF and x.spelling == name)
    return out if len(out) == refs else []


def write_instances(path, flags):
    """A function template that works on arrays, or a class template, used with at most four
    different argument lists becomes one ordinary function (or class) per list, `f_1`, `f_2` when
    there are several: the other passes then see plain types."""
    done, first = 0, path.read_bytes()
    while done < 40:
        u = Unit(path, flags)
        if u.errs or not u.templates: return done
        if len(u.src) > 3 * len(first) + 20000: path.write_bytes(first); return 0       # templates that make templates
        src, old, step = u.src, u.src, False
        for c in u.templates:
            if c.kind == K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION or b"..." in src[c.extent.start.offset:c.extent.end.offset].split(b"{")[0]: return done
            ps = _tparams(c); head = _after_head(u, c)
            if not ps or head is None or not (EVERY_FILE[0] or _ARRAYISH.search(u.text(c)) or re.search(r"\b(begin|end|first|last)\b|[Ii]ter", u.text(c))): continue
            if any(o.hash != c.hash and o.spelling == c.spelling for o in u.templates): continue
            edits, name = [], c.spelling
            if c.kind == K.FUNCTION_TEMPLATE:
                p = c.semantic_parent
                if p is not None and p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
                insts, calls, bad, own = [], [], False, False
                for x, _ in _walk(u.tu.cursor):
                    if not _mine(x, path): continue
                    if x.kind == K.DECL_REF_EXPR and x.spelling == name and x.referenced is not None and \
                            x.referenced.location.offset == c.location.offset and x.referenced.kind == K.FUNCTION_DECL:
                        a = _targs(x.referenced)
                        if a is None or len(a) != len(ps): bad = True; break
                        if a not in insts: insts.append(a)
                        calls.append((x, a))
                    elif x.kind == K.OVERLOADED_DECL_REF and x.spelling == name:
                        if c.extent.start.offset <= x.location.offset < c.extent.end.offset: own = True; continue     # V75: it calls itself
                        bad = True; break
                again = _own_calls(u, c, name, ps) if own and len(insts) > 1 else []       # V102: calls of itself with its own types: each copy calls itself
                if bad or not insts or len(insts) > 4 or own and len(insts) > 1 and not again: continue
                nm = {a: name if len(insts) == 1 else f"{name}_{i + 1}" for i, a in enumerate(insts)}
                txt = []
                for a in insts:
                    m = dict(zip(ps, a))
                    ex = [(c.location.offset, c.location.offset + len(name), nm[a])] + [(o, _angle_end(src, o + len(name)), nm[a]) for o in again]
                    txt.append(_with(u, c, head, c.extent.end.offset, m, ex))
                edits.append((c.extent.start.offset, c.extent.end.offset, "\n\n".join(txt)))
                for x, a in calls:
                    o = x.location.offset
                    if src[o:o + len(name)].decode() != name: edits = []; break
                    edits.append((o, _angle_end(src, o + len(name)), nm[a]))
            else:
                insts = []
                for x, _ in _walk(u.tu.cursor):
                    if not _mine(x, path): continue
                    ty = x.type.get_canonical()
                    while ty.kind in (TK.POINTER, TK.LVALUEREFERENCE): ty = ty.get_pointee().get_canonical()
                    d = ty.get_declaration()
                    if d is None or d.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or d.spelling != name or d.location.offset != c.location.offset: continue
                    a = tuple(ty.get_template_argument_type(i).get_canonical().spelling for i in range(ty.get_num_template_arguments()))
                    if not all(a) and (m := re.fullmatch(r"(?:.*::)?" + name + r"\s*<(.*)>", ty.spelling, re.S)):                           # V104: `template <int N>`: a number is no type
                        from lambdas import _split
                        z = _split(m[1]); a = tuple(x or y for x, y in zip(a, z)) if len(z) == len(a) else a
                    if a and all(a) and a not in insts and not set(ps) & set(re.findall(r"\w+", " ".join(a))) and "type-parameter" not in " ".join(a): insts.append(a)
                # V78: another template that uses this one goes first: what it will use it with is not written yet
                if any(o.hash != c.hash and re.search(rf"\b{name}\s*<", u.text(o)) for o in u.templates): continue
                if 2 <= len(insts) <= 4 and all(len(i) == len(ps) for i in insts):       # V78: one copy of the template for each, which the next rounds write out
                    ed = _template_copies(u, c, name, insts)
                    if ed:
                        _apply(path, src, ed)
                        if _parse(path, flags)[1]: path.write_bytes(old); continue
                        step = True; done += 1; break
                if len(insts) != 1 or len(insts[0]) != len(ps): continue
                m = dict(zip(ps, insts[0]))
                outs = [x for x, p in _walk(u.tu.cursor) if x.semantic_parent is not None and x.semantic_parent.hash == c.hash
                        and x.lexical_parent is not None and x.lexical_parent.hash != c.hash and _mine(x, path)
                        and x.kind in FUNC + (K.FUNCTION_TEMPLATE,)]
                spans = [(c, head, m)]
                for x in outs:
                    h = _after_head(u, x)
                    if h is None: break
                    qs = re.findall(r"(\w+)\s*(?=[,>])", src[x.extent.start.offset:h].decode())
                    if len(qs) != len(ps): break
                    spans.append((x, h, dict(zip(qs, insts[0]))))
                else:
                    drop = []
                    for mt in re.finditer(rb"\b" + name.encode() + rb"\b", src):
                        e = _angle_end(src, mt.end())
                        if e != mt.end(): drop.append((mt.end(), e, ""))
                    for x, h, mm in spans:
                        lo, hi = x.extent.start.offset, x.extent.end.offset
                        edits.append((lo, hi, _with(u, x, h, hi, mm, [d for d in drop if h <= d[0] < hi])))
                    edits += [d for d in drop if not any(x.extent.start.offset <= d[0] < x.extent.end.offset for x, _, _ in spans)]
            if not edits or overlaps(edits): continue
            _apply(path, src, sorted(set(edits)))
            if _parse(path, flags)[1]: path.write_bytes(old); continue
            step = True; done += 1; break
        if not step: return done
    return done


# ---------------------------------------------------------------- std_arrays
def std_arrays(path, flags):
    """`std::array<T, N>` of numbers (a local, a const& or & parameter) becomes `std::vector<T>` with
    N elements. Not when one is copied, returned, or a class field."""
    u = Unit(path, flags)
    if u.errs: return 0
    def arr(t):
        t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
        c = t.get_canonical()
        if not re.match(r"(const )?std::array<", c.spelling): return None
        e = c.get_template_argument_type(0)
        m = re.search(r",\s*(\d+)>$", c.spelling)
        return (e.get_canonical().spelling, int(m.group(1))) if _scalar(e) and m else None
    if any(arr(f.result_type) for f in u.fns): return 0
    edits = []
    for c, p in _walk(u.tu.cursor):
        if c.kind not in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) or not _mine(c, path) or arr(c.type) is None: continue
        el, n = arr(c.type)
        if c.kind == K.FIELD_DECL or n > 4096: return 0
        if c.kind == K.PARM_DECL:
            if c.type.kind != TK.LVALUEREFERENCE: return 0
            edits.append((c.extent.start.offset, c.location.offset, f"{'const ' if c.type.get_pointee().is_const_qualified() else ''}std::vector<{el}>& "))
            continue
        if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: return 0
        il = [x for x, _ in _walk(c) if x.kind == K.INIT_LIST_EXPR]
        vals = [u.text(v) for v in _kids(il[-1])] if il else []
        if any(v.startswith("{") for v in vals) or n - len(vals) > 64 and vals: return 0
        if not il and any(x.kind == K.DECL_REF_EXPR for x, _ in _walk(c)): return 0
        new = f"std::vector<{el}> {c.spelling} = {{{', '.join(vals + [_zero(el)] * (n - len(vals)))}}};" if vals else f"std::vector<{el}> {c.spelling}({n});"
        edits.append((*_whole(u, p), new))
    if not edits: return 0
    if b"#include <vector>" not in u.src: edits.append((0, 0, "#include <vector>\n"))
    _apply(path, u.src, sorted(set(edits)))
    if _parse(path, flags)[1]: path.write_bytes(u.src); return 0
    return len(edits)


# ---------------------------------------------------------------- main_returns
def main_returns(path, flags):
    """In main, `return(0);` becomes `return 0;`, the form main_root and main_split look for."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for f in u.fns:
        if f.spelling != "main": continue
        for x, _ in _walk(_body(f)):
            if x.kind == K.RETURN_STMT and re.fullmatch(r"return\s*\(\s*(0|EXIT_SUCCESS)\s*\)", u.text(x).strip()):
                edits.append((x.extent.start.offset, x.extent.end.offset, "return 0"))
    if edits: _apply(path, u.src, edits)
    return len(edits)


# ---------------------------------------------------------------- returned_vectors
def returned_vectors(path, flags):
    """A local vector its function returns is declared empty and filled by a statement:
    `std::vector<T> v(n);` -> `std::vector<T> v; v.assign(n, 0);`. vec_returns then lets the caller's
    vector take its place."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for f in u.fns:
        if not _vec_of(f.result_type) or f.result_type.kind == TK.LVALUEREFERENCE: continue
        back = {y.referenced.hash for x, _ in _walk(_body(f)) if (x.kind == K.RETURN_STMT and not _in_lambda(x)) for y, _ in _walk(x)
                if y.kind == K.DECL_REF_EXPR and y.referenced is not None and _vec_of(y.type)}
        for v, p in _walk(_body(f)):
            if v.kind != K.VAR_DECL or v.hash not in back or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
            T, t = _vec_of(v.type), u.src[v.location.offset + len(v.spelling):v.extent.end.offset].decode().strip()
            if not t or t in ("()", "{}"): continue
            ind = _indent_at(u.src, p.extent.start.offset)
            if t.startswith("(") and t.endswith(")"):
                a = cr._split_top(t[1:-1])
                if len(a) > 2 or any(re.search(r"\b(begin|end)\s*\(", x) for x in a) or len(a) == 1 and "vec" in a[0].lower(): continue
                now = f"{v.spelling}.assign({a[0]}, {a[1] if len(a) == 2 else _zero(T)});"
            elif re.match(r"=?\s*\{", t): now = f"{v.spelling} = {t.lstrip('= ')};"
            else: continue
            edits.append((*_whole(u, p), f"std::vector<{T}> {v.spelling};\n{ind}{now}"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "returned_vectors") else len(edits)


# ---------------------------------------------------------------- returns_param
def _repointed(u, f, a):
    """The parameter a may point elsewhere at the end of f: `a = `, `a += 1`, `a++`, `&a`, or handed on by reference. (V88: only `=` was looked for,
    so a cursor `const uint8_t*& cur` that a helper moves with `cur += 4` stopped moving.)"""
    is_a = lambda e: _strip(e).kind == K.DECL_REF_EXPR and _strip(e).referenced is not None and _strip(e).referenced.hash == a.hash
    for x, _ in _walk(_body(f)):
        ks = _kids(x)
        if x.kind == K.BINARY_OPERATOR and u.op(x) == "=" and is_a(ks[0]) or x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and is_a(ks[0]): return True
        if x.kind == K.UNARY_OPERATOR and ks and is_a(ks[0]) and re.match(r"\s*(?:\+\+|--|&)|.*(?:\+\+|--)\s*$", u.text(x), re.S): return True
        if x.kind == K.LAMBDA_EXPR and any(is_a(y) for y, _ in _walk(x) if y.kind == K.DECL_REF_EXPR): return True
        if x.kind == K.VAR_DECL and x.type.get_canonical().kind == TK.LVALUEREFERENCE and any(is_a(k) for k in ks): return True
        if x.kind == K.CALL_EXPR:
            ps = list(x.referenced.get_arguments() or []) if x.referenced is not None else []
            for n, y in enumerate(x.get_arguments()):
                if is_a(y) and (n >= len(ps) and x.referenced is None or n < len(ps) and ps[n].type.get_canonical().kind == TK.LVALUEREFERENCE): return True
    return False


def returns_param(path, flags):
    """`T* f(T* a, int n) { ...; return a; }`, which gives back the array it was handed, becomes a
    void function when every call is a statement of its own or stores the result where it came from
    (`a = f(a, n);` -> `f(a, n);`)."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for f in u.fns:
        t = f.result_type.get_canonical()
        if f.kind != K.FUNCTION_DECL or t.kind != TK.POINTER or f.spelling == "main": continue
        e = t.get_pointee().get_canonical()
        if not (_scalar(e) or e.kind == TK.POINTER and _scalar(e.get_pointee())): continue
        rs = [x for x, _ in _walk(_body(f)) if (x.kind == K.RETURN_STMT and not _in_lambda(x))]
        keys = {key(ref(_kids(r)[0])) if _kids(r) else None for r in rs}
        if len(keys) != 1 or None in keys: continue
        k = keys.pop()
        if k[0] != "p" or k[1] != f.canonical.hash: continue
        a = list(f.get_arguments())[k[2]]
        if _repointed(u, f, a): continue
        ed, ok = [], True
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.FUNCTION_DECL and c.canonical.hash == f.canonical.hash and _mine(c, path):
                pre = re.match(r"(?:(?:static|inline)\s+)*", u.text(c)).group(0)
                ed.append((c.extent.start.offset + len(pre), c.location.offset, "void "))
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.referenced is None or c.referenced.canonical.hash != f.canonical.hash: continue
            if u.is_stmt(c): continue
            p = u.up(c); arg = list(c.get_arguments())[k[2]]
            if p is not None and p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and u.is_stmt(p) and u.text(_kids(p)[0]).strip() == u.text(arg).strip():
                ed.append((p.extent.start.offset, c.extent.start.offset, "")); continue
            ok = False
        if not ok: continue
        last = _kids(_body(f))[-1]
        for r in rs: ed.append((*_whole(u, r), "" if nid(r) == nid(last) else "return;"))
        edits += ed
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "returns_param") else 1


# ---------------------------------------------------------------- flat_matrices
def _elem2(t):
    """The number type T of T**, T[R][C], T(*)[C] or std::vector<std::vector<T>>, else None."""
    c = t.get_canonical()
    if c.kind == TK.LVALUEREFERENCE: c = c.get_pointee().get_canonical()
    s = re.sub(r"^const ", "", c.spelling)
    if s.startswith("std::vector<std::vector<"):
        return _vec_of(c.get_template_argument_type(0))
    if c.kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY): e = c.element_type
    elif c.kind == TK.POINTER: e = c.get_pointee()
    else: return None
    e = e.get_canonical()
    if e.kind == TK.CONSTANTARRAY: e = e.element_type
    elif e.kind == TK.POINTER and c.kind != TK.CONSTANTARRAY: e = e.get_pointee()
    else: return None
    e = e.get_canonical()
    if not _scalar(e) or e.is_const_qualified() and e.kind in (TK.CHAR_S, TK.SCHAR): return None
    return re.sub(r"^const ", "", e.spelling)


def flat_matrices(path, flags):
    """A two-dimensional array with rows of one length (`T** m` with each `m[i] = new T[c]`,
    `std::vector<std::vector<T>> m(r, std::vector<T>(c))`, `T m[R][C]`) becomes one vector of r * c
    numbers with `int m_rows, m_cols` beside it: `m[i][j]` is `m[(i) * m_cols + (j)]`, a parameter m
    brings its two sizes along, and a function that returns one sets the caller's. index_guards
    then checks j against m_cols as well as the whole index."""
    u = Unit(path, flags)
    if u.errs: return 0
    src, g = u.src, Groups()
    decls = _decls(u, _elem2)
    if not decls: return 0
    el = {k: _elem2(ds[0].type) for k, ds in decls.items()}
    rets = {("r", f.canonical.hash): f for f in u.fns if (f.kind == K.FUNCTION_DECL or f.kind == K.CXX_METHOD and not f.is_virtual_method()) and _elem2(f.result_type)}
    el |= {k: _elem2(f.result_type) for k, f in rets.items()}
    name = {k: ds[0].spelling for k, ds in decls.items()}
    keys = set(decls)
    for k in list(keys) + list(rets): g.find(k)
    def join(a, b):
        if el[a] != el[b]: g.drop(a); g.drop(b)
        g.join(a, b)
    def dims(nm, r, c, ind): return f"int {nm}_rows = {r};\n{ind}int {nm}_cols = {c};\n{ind}"
    def row_alloc(k, d, f):
        """The one `m[i] = new T[C]` of a T** variable: (C's text, the statement)."""
        out = []
        for x, _ in _walk(_body(f)):
            if x.kind == K.BINARY_OPERATOR and u.op(x) == "=" and u.is_stmt(x):
                l = _strip(_kids(x)[0])
                if l.kind == K.ARRAY_SUBSCRIPT_EXPR and key(ref(_kids(l)[0])) == k:
                    al = _alloc(u, _kids(x)[1], el[k])
                    if al is None or al[2]: return None
                    out.append((al[0], x))
        return out[0] if len(out) == 1 else None
    def scoped(text, at, f):
        """The names in text mean the same at offset `at` of f: none is declared after it, or changed in f after it."""
        ns = set(re.findall(r"[A-Za-z_]\w*", text)) - {"static_cast", "int", "size", "sizeof"}
        for x, _ in _walk(f):
            if x.kind == K.VAR_DECL and x.spelling in ns and x.location.offset > at: return False
            if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and x.extent.start.offset > at:
                if x.kind == K.BINARY_OPERATOR and u.op(x) != "=" or x.kind == K.UNARY_OPERATOR and not re.search(r"\+\+|--", u.text(x)): continue
                r = ref(_kids(x)[0])
                if r is not None and r.spelling in ns: return False
        return True
    gone = set()
    # V100: the matrices that a function gives new sizes (`m.assign(r, std::vector<T>(c, x))`), itself or through a call: their sizes go by reference
    sized, passes_on = {}, []
    for c, k in _uses(u, keys):
        p = u.up(c)
        if p is not None and p.kind == K.MEMBER_REF_EXPR and p.spelling in ("assign", "clear") and u.up(p) is not None and u.is_stmt(u.up(p)) and u.up(p).kind == K.CALL_EXPR:
            z = u.up(p); a = list(z.get_arguments()); m2 = re.fullmatch(r"(?:std::)?vector\s*<[\w: ]+>\s*\((.*)\)", u.text(a[1]).strip(), re.S) if len(a) == 2 else None
            b = cr._split_top(m2.group(1)) if m2 else []
            if p.spelling == "clear" and not a: sized[nid(p)] = (k, z, None, None, None)
            elif p.spelling == "assign" and 1 <= len(b) <= 2 and not re.search(rf"\b{re.escape(name[k])}\b", u.text(a[0]) + m2.group(1)): 
                t1 = u.text(a[1]); lead = len(t1) - len(t1.lstrip()) + m2.start(1); o = a[1].extent.start.offset + len(t1[:t1.index(b[0].strip(), lead)].encode())
                sized[nid(p)] = (k, z, a[0], (o, o + len(b[0].strip().encode())), b[1].strip() if len(b) == 2 else _zero(el[k]))
        if p is not None and p.kind == K.CALL_EXPR and _callee(u, p) is not None:
            j = next((j for j, a in enumerate(p.get_arguments()) if _strip(a).hash == c.hash), None)
            if j is not None: passes_on.append((k, ("p", _callee(u, p).canonical.hash, j)))
    by_ref = {v[0] for v in sized.values()}
    given = {key(ref(list(x.get_arguments())[0])) for x, _ in _walk(u.tu.cursor) if x.kind == K.CALL_EXPR and x.spelling == "operator=" and _mine(x, path) and u.is_stmt(x) and list(x.get_arguments())}      # V102: `m;` and then `m = b;`
    by_ref |= given & keys
    while (more := {a for a, b in passes_on if b in by_ref} - by_ref): by_ref |= more
    for k, ds in decls.items():
        T, nm = el[k], name[k]
        for d in ds:
            if d.kind == K.PARM_DECL:
                f = d.semantic_parent
                if f is None or f.canonical.hash not in u.defs or f.spelling == "main" or d.type.kind != TK.LVALUEREFERENCE and "vector" in d.type.get_canonical().spelling: g.drop(k); continue
                q = d.spelling or nm
                g.edit(k, d.extent.start.offset, d.extent.end.offset, f"std::vector<{T}>& {q}, int{'&' if k in by_ref else ''} {q}_rows, int{'&' if k in by_ref else ''} {q}_cols"); continue
            p = u.parent.get(nid(d))
            if d.kind == K.FIELD_DECL and "vector" in d.type.get_canonical().spelling and not _shares_line(u, d) and d.type.get_canonical().kind != TK.LVALUEREFERENCE \
                    and re.fullmatch(r"[^=({]*", u.text(d)) and not src[_line_start(src, d.extent.start.offset):d.extent.start.offset].strip():      # V102: a matrix in a class
                g.mark(k); g.edit(k, *_whole(u, d), f"std::vector<{T}> {nm};\n{_indent_at(src, d.extent.start.offset)}int {nm}_rows = 0;\n{_indent_at(src, d.extent.start.offset)}int {nm}_cols = 0;"); continue
            if d.kind == K.FIELD_DECL or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or re.search(r"\bstatic\b", u.text(p)): g.drop(k); continue
            f = u.fn(d); s0, s1 = _whole(u, p); ind = _indent_at(src, s0)
            t = d.type.get_canonical()
            init = [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if t.kind == TK.CONSTANTARRAY:
                R, C = t.element_count, t.element_type.get_canonical().element_count
                il = next((x for x in init if x.kind == K.INIT_LIST_EXPR), None)
                if R * C > 65536 or not il and any(x.kind == K.INIT_LIST_EXPR for y in init for x, _ in _walk(y)): g.drop(k); continue
                g.mark(k)
                if il is None: g.edit(k, s0, s1, dims(nm, R, C, ind) + f"std::vector<{T}> {nm}({R * C});"); continue
                rows = _kids(il); vals = []
                if all(x.kind == K.INIT_LIST_EXPR for x in rows):
                    for x in rows: v = [u.text(y) for y in _kids(x)]; vals += v + [_zero(T)] * (C - len(v))
                elif not any(x.kind == K.INIT_LIST_EXPR for x in rows): vals = [u.text(y) for y in rows]
                else: g.drop(k); continue
                if all(v.strip() in ("0", "0.0", "false") for v in vals): g.edit(k, s0, s1, dims(nm, R, C, ind) + f"std::vector<{T}> {nm}({R * C});"); continue
                vals += [_zero(T)] * (R * C - len(vals))
                if len(vals) > 256: g.drop(k); continue
                g.edit(k, s0, s1, dims(nm, R, C, ind) + f"std::vector<{T}> {nm} = {{{', '.join(vals)}}};"); continue
            if t.kind == TK.POINTER:
                e = _strip(init[-1]) if init else None
                if e is not None and e.kind == K.CALL_EXPR and _callee(u, e) is not None and ("r", _callee(u, e).canonical.hash) in rets:
                    join(k, ("r", _callee(u, e).canonical.hash)); gone.add(nid(e))
                    c1 = e.extent.end.offset - 1
                    g.edit(k, s0, s1, f"int {nm}_rows = 0;\n{ind}int {nm}_cols = 0;\n{ind}std::vector<{T}> {nm} = {src[e.extent.start.offset:c1].decode()}"
                                      f"{', ' if list(e.get_arguments()) else ''}{nm}_rows, {nm}_cols);"); continue
                m = None
                while e is not None and e.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR): e = _strip(_kids(e)[-1])
                if e is not None and e.kind == K.CXX_NEW_EXPR: m = re.fullmatch(r"new\s+[\w:\s]+\*\s*\[(.+)\]\s*", u.text(e), re.S)
                elif e is not None and e.kind == K.CALL_EXPR and e.spelling == "malloc":
                    m = re.fullmatch(r"(.+?)\s*\*\s*sizeof\s*\([^()]*\)|sizeof\s*\([^()]*\)\s*\*\s*(.+)", u.text(list(e.get_arguments())[0]), re.S)
                ra = row_alloc(k, d, f) if m else None
                if ra is None or not scoped(ra[0], s0, f): g.drop(k); continue
                g.mark(k); R = next(x for x in m.groups() if x)
                g.edit(k, s0, s1, dims(nm, R, ra[0], ind) + f"std::vector<{T}> {nm}({nm}_rows * {nm}_cols);")
                g.edit(k, *_whole(u, ra[1]), ""); gone.add(nid(_strip(_kids(ra[1])[0])))
                continue
            e = _strip(init[-1]) if init else None                       # V102: `m = f(a);`, `m = b;`
            while e is not None and (e.kind == K.UNEXPOSED_EXPR or e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
            if e is not None and e.kind == K.CALL_EXPR and _callee(u, e) is not None and ("r", _callee(u, e).canonical.hash) in rets and nid(e) not in gone:
                join(k, ("r", _callee(u, e).canonical.hash)); gone.add(nid(e))
                g.edit(k, s0, d.extent.start.offset, f"int {nm}_rows = 0;\n{ind}int {nm}_cols = 0;\n{ind}"); g.edit(k, d.extent.start.offset, e.extent.start.offset, f"std::vector<{T}> {nm} = ")
                g.edit(k, e.extent.end.offset - 1, s1, f"{', ' if list(e.get_arguments()) else ''}{nm}_rows, {nm}_cols);"); continue
            if e is not None and e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and key(e.referenced) in keys and re.fullmatch(r"(?:this->)?\w+(?:(?:\.|->)\w+)*", u.text(e).strip()):
                rt = u.text(e).strip(); join(k, key(e.referenced)); g.edit(k, s0, s1, dims(nm, f"{rt}_rows", f"{rt}_cols", ind) + f"std::vector<{T}> {nm} = {rt};"); continue
            m = re.search(re.escape(nm) + r"\s*\((.*)\)\s*$|" + re.escape(nm) + r"\s*=\s*std::vector<std::vector<[\w ]+>\s*>\s*\((.*)\)\s*$", u.text(d), re.S)
            a = cr._split_top(next(x for x in m.groups() if x is not None)) if m else []
            m2 = re.fullmatch(r"(?:std::)?vector\s*<[\w: ]+>\s*\((.*)\)", a[1], re.S) if len(a) == 2 else None
            b = cr._split_top(m2.group(1)) if m2 else []
            if "vector" in t.spelling and not a:                        # V100: `m;` that a function fills, and `m = {{1, 2}, {3, 4}}`
                il = next((x for y in init for x, _ in _walk(y) if x.kind == K.INIT_LIST_EXPR), None); rows = _kids(il) if il is not None else None
                if rows and len(rows) == 1 and rows[0].kind == K.INIT_LIST_EXPR and _kids(rows[0]) and _kids(rows[0])[0].kind == K.INIT_LIST_EXPR: rows = _kids(rows[0])
                if il is None and k in by_ref and re.fullmatch(r"[^=({]*", u.text(d)): g.mark(k); g.edit(k, s0, s1, dims(nm, 0, 0, ind) + f"std::vector<{T}> {nm};"); continue
                deep = [_strip(x) for x in rows or ()]
                deep = [next((y for y, _ in _walk(x) if y.kind == K.INIT_LIST_EXPR), None) for x in deep]
                if deep and all(x is not None and _kids(x) and not any(y.kind == K.INIT_LIST_EXPR for y in _kids(x)) for x in deep) and len({len(_kids(x)) for x in deep}) == 1 and len(deep) * len(_kids(deep[0])) <= 256:
                    g.mark(k); g.edit(k, s0, s1, dims(nm, len(deep), len(_kids(deep[0])), ind) + f"std::vector<{T}> {nm} = {{{', '.join(u.text(y) for x in deep for y in _kids(x))}}};"); continue
            if not b or len(b) > 2: g.drop(k); continue
            g.mark(k)
            g.edit(k, s0, s1, dims(nm, f"static_cast<int>({a[0]})", f"static_cast<int>({b[0]})", ind) + f"std::vector<{T}> {nm}({nm}_rows * {nm}_cols{', ' + b[1] if len(b) == 2 else ''});")
    for c, k in _uses(u, keys):
        p, nm = u.up(c), u.text(c)
        if p is None or c.kind != K.DECL_REF_EXPR and not re.fullmatch(r"(?:this->)?\w+(?:(?:\.|->)\w+)*", nm) or src[c.location.offset:c.location.offset + len(c.spelling)].decode(errors="replace") != c.spelling: g.drop(k); continue
        idx = p.kind == K.ARRAY_SUBSCRIPT_EXPR or p.kind == K.CALL_EXPR and p.spelling == "operator[]"
        if idx and nid(p) in gone: continue
        if idx:
            i = (_kids(p)[1] if p.kind == K.ARRAY_SUBSCRIPT_EXPR else list(p.get_arguments())[1]); q = u.up(p)
            if q is not None and (q.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(q)[0]).extent.start.offset == p.extent.start.offset
                                  or q.kind == K.CALL_EXPR and q.spelling == "operator[]" and list(q.get_arguments())[0].extent.start.offset == p.extent.start.offset):
                j = _kids(q)[1] if q.kind == K.ARRAY_SUBSCRIPT_EXPR else list(q.get_arguments())[1]
                g.edit(k, i.extent.start.offset, i.extent.start.offset, "("); g.edit(k, i.extent.end.offset, j.extent.start.offset, f") * {nm}_cols + (")
                g.edit(k, j.extent.end.offset, j.extent.end.offset, ")"); continue
            if q is not None and q.kind == K.MEMBER_REF_EXPR and q.spelling == "size":
                z = u.up(q); g.edit(k, z.extent.start.offset, z.extent.end.offset, f"{nm}_cols"); continue
            if q is not None and (q.kind == K.CXX_DELETE_EXPR or q.kind == K.CALL_EXPR and q.spelling == "free" and _callee(u, q) is None) and u.is_stmt(q) and no_effects(i):
                g.edit(k, *_whole(u, q), ""); continue
            if q is not None and q.kind == K.CALL_EXPR and q.spelling == "memset" and u.is_stmt(q) and u.text(list(q.get_arguments())[1]).strip() == "0":
                # clearing a row just made (every row starts as zeros)
                sib = _kids(u.up(q)); w = next((n for n, z in enumerate(sib) if nid(z) == nid(q) or z.extent.start.offset == q.extent.start.offset), 0)
                if w and nid(_strip(_kids(sib[w - 1])[0]) if _kids(sib[w - 1]) else sib[w - 1]) in gone: g.edit(k, *_whole(u, q), ""); continue
            g.drop(k); continue
        if p.kind == K.MEMBER_REF_EXPR and p.spelling == "size":
            z = u.up(p); g.edit(k, z.extent.start.offset, z.extent.end.offset, f"{nm}_rows"); continue
        if p.kind == K.MEMBER_REF_EXPR and p.spelling == "empty":                                    # V102
            z = u.up(p); g.edit(k, z.extent.start.offset, z.extent.end.offset, f"({nm}_rows == 0)"); continue
        if p.kind == K.CALL_EXPR and p.spelling == "operator=" and u.is_stmt(p) and len(list(p.get_arguments())) == 2:      # V102: `a = b;`, `a = f(b);`
            l, r = list(p.get_arguments()); r = _strip(r); ind = _indent_at(src, p.extent.start.offset)
            while r.kind == K.UNEXPOSED_EXPR and _kids(r): r = _strip(_kids(r)[0])
            if _strip(l).hash != c.hash:
                if _strip(r).hash == c.hash and key(ref(l)) in keys: continue
                g.drop(k); continue
            if r.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and key(r.referenced) in keys and u.text(r).strip() != nm.strip():
                rt = u.text(r).strip(); join(k, key(r.referenced)); g.edit(k, *_whole(u, p), f"{nm}_rows = {rt}_rows;\n{ind}{nm}_cols = {rt}_cols;\n{ind}{nm} = {rt};"); continue
            if r.kind == K.CALL_EXPR and _callee(u, r) is not None and ("r", _callee(u, r).canonical.hash) in rets and nid(r) not in gone:
                join(k, ("r", _callee(u, r).canonical.hash)); gone.add(nid(r)); g.edit(k, r.extent.end.offset - 1, r.extent.end.offset - 1, f"{', ' if list(r.get_arguments()) else ''}{nm}_rows, {nm}_cols"); continue
            g.drop(k); continue
        v = u.up(p) if p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR and len(list(p.get_arguments())) == 1 else p      # V102: `m = b;` in a declaration
        if v is not None and v.kind == K.VAR_DECL and key(v) in keys and v.type.kind != TK.LVALUEREFERENCE: continue
        if nid(p) in sized:
            _, z, R, C, x = sized[nid(p)]; ind = _indent_at(src, z.extent.start.offset); z0, z1 = _whole(u, z)
            if x is None: g.edit(k, z0, z1, f"{nm}_rows = 0;\n{ind}{nm}_cols = 0;\n{ind}{nm}.clear();"); continue
            # (in pieces: the sizes can name other matrices)
            g.edit(k, z0, R.extent.start.offset, f"{nm}_rows = static_cast<int>("); g.edit(k, R.extent.end.offset, C[0], f");\n{ind}{nm}_cols = static_cast<int>(")
            g.edit(k, C[1], z1, f");\n{ind}{nm}.assign({nm}_rows * {nm}_cols, {x});"); continue
        if p.kind == K.CXX_DELETE_EXPR and u.is_stmt(p) or p.kind == K.CALL_EXPR and p.spelling == "free" and _callee(u, p) is None and u.is_stmt(p):
            g.edit(k, *_whole(u, p), "" if c.referenced.kind == K.VAR_DECL and _last_use(u, u.fn(p), c) else f"{nm}.clear();"); continue
        if (p.kind == K.RETURN_STMT and not _in_lambda(p)):
            f = u.fn(p)
            if f is not None and ("r", f.canonical.hash) in rets and c.referenced.kind in (K.VAR_DECL, K.FIELD_DECL):
                join(k, ("r", f.canonical.hash)); ind = _indent_at(src, p.extent.start.offset)
                g.edit(k, p.extent.start.offset, p.extent.start.offset, f"topstack_rows = {nm}_rows;\n{ind}topstack_cols = {nm}_cols;\n{ind}"); continue
        if p.kind == K.CALL_EXPR and _callee(u, p) is not None:
            f = _callee(u, p); i = next((i for i, a in enumerate(p.get_arguments()) if _strip(a).hash == c.hash), None)
            if i is not None and ("p", f.canonical.hash, i) in keys:
                join(k, ("p", f.canonical.hash, i)); g.edit(k, c.extent.end.offset, c.extent.end.offset, f", {nm}_rows, {nm}_cols"); continue
        g.drop(k)
    for c, _ in _walk(u.tu.cursor):                                            # V102: a constructor's `m(..)` (matrix_uses writes those it can in the body)
        if c.kind == K.MEMBER_REF and _mine(c, path) and key(c.referenced) in keys: g.drop(key(c.referenced))
    for k, f in rets.items():
        for c, _ in _walk(u.tu.cursor):
            if c.kind == f.kind and c.canonical.hash == f.canonical.hash and _mine(c, path):
                pre = re.match(r"(?:(?:static|inline)\s+)*", u.text(c)).group(0)
                g.edit(k, c.extent.start.offset + len(pre), c.location.offset, f"std::vector<{el[k]}> ")
                o = c.location.offset + len(c.spelling); o = src.index(b"(", o); e = cr._match_paren(src.decode("latin-1"), o)
                g.edit(k, e - 1, e - 1, (", " if list(c.get_arguments()) else "") + "int& topstack_rows, int& topstack_cols")
            if c.kind == K.CALL_EXPR and _mine(c, path) and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash and nid(c) not in gone: g.drop(k)
        for x, _ in _walk(_body(f)):
            if (x.kind == K.RETURN_STMT and not _in_lambda(x)) and (not _kids(x) or key(ref(_kids(x)[0])) not in keys): g.drop(k)
    ch = g.chosen()
    edits = [e for r in ch for e in g.edits.get(r, [])]
    whole = [e for e in edits if re.fullmatch(r"[\w.>-]+_cols", e[2])]               # V102: `m[m.size() - 1].size()`: the inner one goes with it
    edits = [e for e in edits if not any(o[0] <= e[0] and e[1] <= o[1] and o[1] - o[0] > e[1] - e[0] for o in whole)]
    if not edits or overlaps(edits): return 0
    if b"#include <vector>" not in src: edits.append((0, 0, "#include <vector>\n"))
    _apply(path, src, sorted(set(edits)))
    return 0 if refused(path, src, flags, "flat_matrices") else sum(1 for k in keys if g.find(k) in ch)


# ---------------------------------------------------------------- flat_globals
def flat_globals(path, flags):
    """V85: a file-scope `T a[R][C];` (or with three or four lengths; a local one with more than two) becomes `T a[R * C];`, and `a[i][j]` is
    `a[(i) * C + (j)]`. Only when every use has all its indexes, or clears or measures the whole array. flat_matrices does the local ones with two."""
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits, done = u.src, [], 0
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE, K.DECL_STMT): continue
        t = v.type.get_canonical(); dims = []
        while t.kind == TK.CONSTANTARRAY: dims.append(t.element_count); t = t.element_type.get_canonical()
        if len(dims) < (3 if p.kind == K.DECL_STMT else 2) or len(dims) > 4 or not _scalar(t): continue
        n = 1
        for d in dims: n *= d
        il = next((x for x in _kids(v) if x.kind == K.INIT_LIST_EXPR), None)
        if n > 10_000_000 or any(x.kind == K.STRING_LITERAL for x, _ in _walk(v)) or p.kind == K.DECL_STMT and len(_kids(p)) != 1: continue
        def flat(x, ds):
            """The numbers of a brace list, with the zeros it leaves out; None for one that leaves out inner braces."""
            if not ds: return [u.text(x)] if x.kind != K.INIT_LIST_EXPR else None
            if x.kind != K.INIT_LIST_EXPR: return None
            m = 1
            for d in ds[1:]: m *= d
            out = []
            for y in _kids(x):
                z = flat(y, ds[1:])
                if z is None: return None
                out += z
            return out + [_zero(t.spelling)] * (m * ds[0] - len(out)) if m * ds[0] <= 4096 else None
        vals = None
        if il is not None:
            vals = [] if not _kids(il) else flat(il, dims)
            if vals is None: continue
            while vals and vals[-1].strip() in ("0", "0.0", "0.0f", "false"): vals.pop()
            if len(vals) > 256: continue
        mine, ok = [], True
        for c, _ in _uses(u, {key(v)}):
            if src[c.location.offset:c.location.offset + len(c.spelling)].decode(errors="replace") != c.spelling: ok = False; break
            q, k, idx = c, u.up(c), []
            while k is not None and k.kind == K.ARRAY_SUBSCRIPT_EXPR and nid(_strip(_kids(k)[0])) == nid(q): idx.append(_kids(k)[1]); q, k = k, u.up(k)
            if len(idx) == len(dims):
                for i, (x, d) in enumerate(zip(idx, [*dims[1:], 0])):      # a[(i) * C + (j)],  a[((i) * C + (j)) * D + (k)]
                    mine.append((x.extent.start.offset, x.extent.start.offset, "(" * (len(dims) - 1 if i == 0 else 1)))
                    if i + 1 < len(idx): mine.append((x.extent.end.offset, idx[i + 1].extent.start.offset, (")" if i == 0 else "))") + f" * {d} + "))
                    else: mine.append((x.extent.end.offset, x.extent.end.offset, ")"))
                continue
            whole = not idx and k is not None and (k.kind == K.CXX_UNARY_EXPR or k.kind == K.CALL_EXPR and k.spelling == "memset")
            if not whole: ok = False; break
        if not ok: continue
        a = v.location.offset + len(v.spelling); b = v.extent.end.offset
        mine.append((a, b, f"[{n}]" + (f" = {{{', '.join(vals)}}}" if vals is not None else "")))
        if overlaps(mine): continue
        edits += mine; done += 1
    if not edits: return 0
    _apply(path, src, sorted(set(edits)))
    return 0 if refused(path, src, flags, "flat_globals") else done


# ---------------------------------------------------------------- global_arrays
def global_arrays(path, flags):
    """A file-scope array of numbers (`int seen[100];`, `const int days[] = {31, 28, ...};`) becomes a
    file-scope vector the root fills before anything else runs. Only used as `a[i]`, and only when no
    other global's starting value reads it."""
    u = Unit(path, flags)
    if u.errs: return 0
    root = next((f for f in u.fns if f.spelling == ROOT), None)
    if root is None: return 0
    edits, fills, src = [], [], u.src
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
        t = v.type.get_canonical()
        if t.kind != TK.CONSTANTARRAY or not _scalar(t.element_type) or t.element_count > 10_000_000: continue
        T = re.sub(r"^const ", "", t.element_type.get_canonical().spelling); n = t.element_count
        il = next((x for x in _kids(v) if x.kind == K.INIT_LIST_EXPR), None)
        if any(x.kind == K.STRING_LITERAL for x in _kids(v)) or src[v.extent.end.offset:v.extent.end.offset + 1] != b";": continue
        ok = True
        for c, k in _uses(u, {key(v)}):
            q = u.up(c)
            if u.fn(c) is None or q is None or q.kind != K.ARRAY_SUBSCRIPT_EXPR or src[c.location.offset:c.location.offset + len(c.spelling)].decode(errors="replace") != c.spelling: ok = False
        vals = [u.text(x) for x in _kids(il)] if il is not None else []
        if not ok or len(vals) > 256: continue
        nm = v.spelling
        edits.append((v.extent.start.offset, v.extent.end.offset, f"std::vector<{T}> {nm}"))
        if vals and any(x.strip() not in ("0", "0.0", "false") for x in vals): fills.append(f"{nm} = {{{', '.join(vals + [_zero(T)] * min(n - len(vals), 256))}}};" + (f" {nm}.resize({n});" if n - len(vals) > 256 else ""))
        else: fills.append(f"{nm}.assign({n}, {_zero(T)});")
    if not edits: return 0
    b = _body(root); at = b.extent.start.offset + 1
    m = re.match(rb"\s*topstack::Scope \w+;", src[at:]); at += m.end() if m else 0
    edits.append((at, at, "".join("\n    " + x for x in fills)))
    if b"#include <vector>" not in src: edits.append((0, 0, "#include <vector>\n"))
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "global_arrays") else len(fills)


# ---------------------------------------------------------------- list_ranges
def list_ranges(path, flags):
    """`for (int i : {2, 5, 7}) B` ranges over a vector with those numbers."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or p.kind != K.COMPOUND_STMT: continue
        m = re.match(r"for\s*\(\s*(?:const\s+)?([\w:]+)\s*&?\s*(\w+)\s*:\s*(\{[^{}]*\})\s*\)", u.text(c))
        v = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None)
        if not m or v is None or not _scalar(v.type): continue
        T, t, s0 = _plain(v.type), fresh(u.src, "l"), c.extent.start.offset
        edits.append((s0, s0 + len(m.group(0).encode()), f"std::vector<{T}> {t} = {m.group(3)};\n{_indent_at(u.src, s0)}for ({T} {m.group(2)} : {t})"))
    if not edits: return 0
    if b"#include <vector>" not in u.src: edits.append((0, 0, "#include <vector>\n"))
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "list_ranges") else len(edits)


# ---------------------------------------------------------------- constant_globals
def constant_globals(path, flags):
    """V85: a file-scope number that starts as a literal and is never written (`int n = 100;`) becomes a constant: the checker then knows its value."""
    u = Unit(path, flags)
    if u.errs or not any(f.spelling in ("main", ROOT) for f in u.fns): return 0
    found = {}
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.TRANSLATION_UNIT or not _scalar(v.type) or v.type.is_const_qualified() or v.type.is_volatile_qualified(): continue
        o = v.extent.start.offset; t = u.text(v)
        if not re.fullmatch(r"(?:static\s+)?(?:unsigned |long |short |signed )*\w+\s+\w+\s*=\s*-?\s*[\d.][\w.]*(?:[eE][-+]?\d+)?\w*", t.strip()) or re.match(r"extern|constexpr|inline|thread_local", t): continue
        if re.search(rb"[;}/\n]\s*\Z", u.src[:o] or b"\n") and u.src[v.extent.end.offset:v.extent.end.offset + 1] == b";": found[key(v)] = found.get(key(v), []) + [v]
    if not found: return 0
    for c, k in _uses(u, set(found)):
        q = u.parent.get(nid(c))
        while q is not None and q.kind == K.PAREN_EXPR: q = u.parent.get(nid(q))
        # a use of its value is a copy of it; anything else may write it, or keep where it is
        if q is None or q.kind != K.UNEXPOSED_EXPR or _in_lambda(q): found.pop(k, None)
    edits = [(v.extent.start.offset + (len(re.match(r"static\s+", u.text(v))[0]) if re.match(r"static\s+", u.text(v)) else 0),) * 2 + ("const " if re.match(r"static\s", u.text(v)) else "static const ",) for vs in found.values() if len(vs) == 1 for v in vs]
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "constant_globals") else len(edits)


# ---------------------------------------------------------------- buffer_structs
def buffer_structs(path, flags):
    """V85: `Grid g{w, h, {}};`, a struct with a GrowBuf in it: `Grid g; g.w = w; g.h = h;`."""
    u = Unit(path, flags)
    if u.errs or b"topstack::GrowBuf<" not in u.src: return 0
    edits = []
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or u.fn(v) is None or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or v.type.is_const_qualified(): continue
        d = v.type.get_canonical().get_declaration(); L = next((k for k in _kids(v) if k.kind == K.INIT_LIST_EXPR), None)
        if L is None or d.kind != K.STRUCT_DECL or not _mine(d, path) or u.parent[nid(p)].kind != K.COMPOUND_STMT or any(c.kind in (K.CONSTRUCTOR, K.CXX_BASE_SPECIFIER) for c in d.get_children()): continue
        fs = [c for c in d.get_children() if c.kind == K.FIELD_DECL]; m = re.fullmatch(rf"([\w:]+)\s+{re.escape(v.spelling)}\s*=?\s*\{{(.*)\}}", u.text(v).strip(), re.S)
        if not m or not any("topstack::GrowBuf<" in f.type.get_canonical().spelling for f in fs): continue
        xs, deep = [""], 0
        for ch in m[2]:
            deep += (ch in "([{") - (ch in ")]}")
            if ch == "," and not deep: xs.append("")
            else: xs[-1] += ch
        if not xs[-1].strip(): xs.pop()
        if re.search(r"['\"]|//|/\*|<", m[2]): continue
        if len(xs) > len(fs): continue
        out = []
        for f, x in zip(fs, xs + ["{}"] * (len(fs) - len(xs))):
            x = x.strip()
            if re.fullmatch(r"\{\s*\}", x):
                if not re.search(r"GrowBuf<", f.type.get_canonical().spelling) and not _kids(f): out = None; break
                continue
            if not _scalar(f.type) or x.startswith("{"): out = None; break
            out.append(f" {v.spelling}.{f.spelling} = {x};")
        if out is None: continue
        a, b = p.extent.start.offset, p.extent.end.offset
        edits.append((a, b, f"{m[1]} {v.spelling};" + "".join(out)))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "buffer_structs") else len(edits)


# ---------------------------------------------------------------- const_structs
def const_structs(path, flags):
    """V85: `const Grid& g`, a struct with a GrowBuf in it: `Grid& g`, as for a GrowBuf itself. All of them at once, or none."""
    u = Unit(path, flags)
    if u.errs or b"topstack::GrowBuf<" not in u.src: return 0
    def holds(t, n=0):
        t = t.get_canonical(); d = t.get_declaration()
        return t.kind == TK.RECORD and n < 5 and ("topstack::GrowBuf<" in t.spelling or _mine(d, path) and any(f.kind == K.FIELD_DECL and holds(f.type, n + 1) for f in d.get_children()))
    edits = []
    for f, _ in _walk(u.tu.cursor):
        if f.kind != K.PARM_DECL or not _mine(f, path) or f.type.kind != TK.LVALUEREFERENCE or not f.type.get_pointee().is_const_qualified() or not holds(f.type.get_pointee()): continue
        if f.semantic_parent is None or f.semantic_parent.kind not in (K.FUNCTION_DECL, K.CXX_METHOD): continue
        m = re.compile(rb"const\s+").match(u.src, f.extent.start.offset)
        if m: edits.append((m.start(), m.end(), ""))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "const_structs") else len(edits)


# ---------------------------------------------------------------- split_fields
def split_fields(path, flags):
    """V85: `std::vector<double> x, v;` in a struct: a field each, as the passes after this one read them."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for d, _ in _walk(u.tu.cursor):
        if d.kind not in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE) or not _mine(d, path) or not d.is_definition(): continue
        rows = {}
        for f in d.get_children():
            if f.kind == K.FIELD_DECL and _mine(f, path): rows.setdefault(f.extent.start.offset, []).append(f)
        for a, fs in rows.items():
            b = fs[-1].extent.end.offset; t = re.match(r"(?:std::)?(?:vector|string|deque|list|map|unordered_map|set|unordered_set|stack|queue|priority_queue|multiset|multimap)\b", u.src[a:b].decode(errors="replace"))
            lists = any(f.type.get_canonical().kind == TK.CONSTANTARRAY for f in fs) and len(fs) > 1 and d.kind != K.CLASS_TEMPLATE         # V104: `int w, h, dx[8], dy[8];`
            if lists:
                head = u.src[a:fs[0].location.offset].decode(errors="replace").rstrip(); names = [u.src[f.location.offset:f.extent.end.offset].decode(errors="replace").strip() for f in fs]
                if re.fullmatch(r"[\w: ]+", head) and u.src[b:b + 1] == b";" and all(re.fullmatch(r"\w+(?:\s*\[[^\[\]]*\])*", n) for n in names): edits.append((a, b, "; ".join(f"{head} {n}" for n in names)))
                continue
            if len(fs) < 2 or not t or d.kind != K.CLASS_TEMPLATE and fs[0].type.get_canonical().kind != TK.RECORD or any(f.type.spelling != fs[0].type.spelling for f in fs): continue
            head = u.src[a:fs[0].location.offset].decode(errors="replace").rstrip()
            names = [u.src[f.location.offset:f.extent.end.offset].decode(errors="replace").strip() for f in fs]
            if head.endswith(("*", "&")) or u.src[b:b + 1] != b";" or not all(re.fullmatch(r"\w+", n) for n in names): continue
            edits.append((a, b, "; ".join(f"{head} {n}" for n in names)))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "split_fields") else len(edits)


# ---------------------------------------------------------------- ref_ranges
def ref_ranges(path, flags):
    """V85: `for (auto& x : v) x *= 2;` over a vector or GrowBuf of numbers or structs: a loop over its indexes, with v[i] for x."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits, ends = [], []
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or any(a <= c.extent.start.offset < b for a, b in ends): continue
        ks = _kids(c); v = next((k for k in ks if k.kind == K.VAR_DECL), None); body = ks[-1]
        m = re.match(r"for\s*\(\s*[\w:<>, ]+?\s*&\s*(\w+)\s*:\s*(\w+(?:\.\w+)*)\s*\)\s*", u.text(c))
        if not m or v is None or v.type.kind != TK.LVALUEREFERENCE or v.type.get_pointee().is_const_qualified() or m[1] != v.spelling: continue
        r = next((k for k in ks if k not in (v, body)), None); r = _strip(r) if r is not None else None
        if r is None or not re.match(r"(?:topstack::GrowBuf|std::vector|std::__\w+::vector)<(?!bool)", r.type.get_canonical().spelling) or v.type.get_pointee().get_canonical().kind == TK.POINTER: continue
        uses = [x for x, _ in _walk(body) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
        # nothing in the body may name the buffer itself (it could grow), or keep a reference to the element
        root = r
        while root.kind == K.MEMBER_REF_EXPR and _kids(root): root = _strip(_kids(root)[0])
        own = root.kind == K.MEMBER_REF_EXPR and not _kids(root) and root.referenced is not None and re.fullmatch(r"\w+", m[2])          # V104: a field of the object itself: the body calls none of its methods
        if own and any(x.kind == K.CXX_THIS_EXPR or x.kind == K.MEMBER_REF_EXPR and not _kids(x) and x.referenced is not None and (x.referenced.kind == K.CXX_METHOD or x.referenced.hash == root.referenced.hash) for x, _ in _walk(body)): continue
        if not own and (root.kind != K.DECL_REF_EXPR or any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == root.referenced.hash for x, _ in _walk(body))): continue
        if any(x.kind in (K.LAMBDA_EXPR, K.CXX_FOR_RANGE_STMT) for x, _ in _walk(body)): continue
        k = fresh(u.src, "at"); a = c.extent.start.offset
        edits.append((a, a + len(m[0].encode()), f"for (int {k} = 0; {k} < static_cast<int>({m[2]}.size()); {k}++) "))
        edits += [(x.extent.start.offset, x.extent.end.offset, f"{m[2]}[{k}]") for x in uses]
        ends.append((a, c.extent.end.offset))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "ref_ranges") else len(ends)


# ---------------------------------------------------------------- static_globals
def static_globals(path, flags):
    """A file-scope number that no other file can name (the file has main) gets internal linkage."""
    u = Unit(path, flags)
    if u.errs or not any(f.spelling in ("main", ROOT) for f in u.fns): return 0
    edits = []
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.TRANSLATION_UNIT: continue
        t = u.text(v)
        if not _scalar(v.type) or re.match(r"(static|extern|const|constexpr|inline|thread_local)\b", t): continue
        o = v.extent.start.offset
        if re.search(rb"[;}/\n]\s*\Z", u.src[:o] or b"\n") and u.src[v.extent.end.offset:v.extent.end.offset + 1] == b";": edits.append((o, o, "static "))
    if edits: _apply(path, u.src, edits)
    return len(edits)


# ---------------------------------------------------------------- library_ints
_LIB = re.compile(r"(sqrt|pow|floor|ceil|round|trunc|lround|log|log2|log10|exp|fabs|abs|gcd|lcm|toupper|tolower|isdigit|isalpha|isalnum|isupper|islower|isspace|rand|cbrt|hypot|labs|llabs|popcount)f?$")


def _drawn(c):
    """V105: `dice(generator)`, a number drawn from one of the library's distributions."""
    a = _strip(list(c.get_arguments())[0]) if c.kind == K.CALL_EXPR and c.spelling == "operator()" and list(c.get_arguments()) else None
    return a is not None and re.match(r"std::\w+_distribution<", a.type.get_canonical().spelling) is not None


def _is_lib(u, c):
    return c.kind == K.CALL_EXPR and _LIB.match(c.spelling or "") is not None and (c.referenced is None or not _mine(c.referenced, u.path))


_MATH = {"sqrt", "exp", "log", "log2", "log10", "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "cbrt",
         "floor", "ceil", "trunc", "round", "fabs", "abs", "pow", "atan2", "fmod", "hypot"}


def _math(u, c):
    """V70: a math function whose float or double result stays one: the checked code calls it itself.
    (One turned into a whole number is still ordinary code: library_ints.)"""
    if c.kind != K.CALL_EXPR or c.spelling not in _MATH or c.type.get_canonical().kind not in (TK.FLOAT, TK.DOUBLE): return False
    whole = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG)
    p = u.parent.get(nid(c))
    while p is not None and p.kind not in (K.COMPOUND_STMT, K.DECL_STMT, K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.RETURN_STMT, K.CALL_EXPR):
        if p.type.get_canonical().kind in whole: return u.op(p) in ("<", ">", "<=", ">=", "==", "!=")
        p = u.parent.get(nid(p))
    return not (p is not None and p.kind == K.RETURN_STMT and u.fn(c) is not None and u.fn(c).result_type.get_canonical().kind in whole)


def library_ints(path, flags):
    """A whole number worked out with the math library (`static_cast<int>(std::sqrt(n))`,
    `std::gcd(a, b)`) goes into an int of its own first, its array elements into locals before
    that: such a statement is ordinary C++ to the verifier, which lets one set only ints and read
    no TopStack memory."""
    done = 0
    while done < 100:
        u = Unit(path, flags)
        if u.errs or not _uses_array(u): return done
        src, edit = u.src, None
        for c, _ in _walk(u.tu.cursor):
            if not _mine(c, path) or not _is_lib(u, c) and not _drawn(c): continue
            e, x = None, c
            st = u.stmt(c)
            if st is None or u.maybe(c, st): continue
            while x is not None and nid(x) != nid(st):
                k = _plain(x.type) if _scalar(x.type) else None
                if (k == "int" or k == "short" and _drawn(c)) and x.kind != K.VAR_DECL: e = x; break
                p = u.parent.get(nid(x))
                if p is None: break
                if p.kind == K.VAR_DECL and _plain(p.type) == "int" or p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and _plain(_kids(p)[0].type) == "int": e = x; break
                x = p
            if e is None: continue
            idx = [y for y, _ in _walk(e) if y.kind == K.ARRAY_SUBSCRIPT_EXPR or y.kind == K.CALL_EXPR and y.spelling in ("operator[]", "back", "front", "at", "size") or y.kind == K.MEMBER_REF_EXPR and _scalar(y.type)]
            idx = [y for y in idx if _scalar(y.type)]
            s0 = st.extent.start.offset; ind = _indent_at(src, s0)
            if idx:
                y = idx[0]; t = fresh(src, "a")
                edit = [(s0, s0, f"{_plain(y.type)} {t} = {u.text(y)};\n{ind}"), (y.extent.start.offset, y.extent.end.offset, t)]; break
            p = u.up(e)
            while p is not None and p.kind == K.UNEXPOSED_EXPR: p = u.up(p)
            if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and not _mine(p.referenced, path) and \
                    not re.search(r"operator", p.spelling or ""): continue           # an argument of other ordinary code
            if p is not None and p.kind == K.VAR_DECL: continue
            if p is not None and p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and u.is_stmt(p) and _strip(_kids(p)[0]).kind == K.DECL_REF_EXPR: continue
            t = fresh(src, "f")
            edit = [(s0, s0, f"int {t} = {u.text(e)};\n{ind}"), (e.extent.start.offset, e.extent.end.offset, t)]; break
        if edit is None: return done
        _apply(path, src, edit)
        if refused(path, src, flags, "library_ints"): return done
        done += 1
    return done


# ---------------------------------------------------------------- tail_returns
def tail_returns(path, flags):
    """A function that ends in `if (c) { ...; return a; } else { B; return b; }` ends in the return:
    `if (c) { ...; return a; } B; return b;`. One that ends in `while (true)` gets a return after it
    that never runs."""
    done = 0
    while done < 50:
        u = Unit(path, flags)
        if u.errs: return done
        src, edit = u.src, None
        for f in u.fns:
            if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.result_type.kind == TK.VOID or f.spelling == "main": continue
            st = _kids(_body(f))
            if not st: continue
            s = st[-1]; ks = _kids(s)
            if s.kind == K.WHILE_STMT and u.text(ks[0]).strip() in ("true", "1") and _scalar(f.result_type):
                e = s.extent.end.offset; edit = [(e, e, f"\n{_indent_at(src, s.extent.start.offset)}return {_zero(_plain(f.result_type))};")]; break
            if s.kind != K.IF_STMT or len(ks) != 3 or ks[1].kind != K.COMPOUND_STMT: continue
            def ends(b):
                k = _kids(b) if b.kind == K.COMPOUND_STMT else [b]
                return bool(k) and (k[-1].kind == K.RETURN_STMT or k[-1].kind == K.IF_STMT and len(_kids(k[-1])) == 3 and ends(_kids(k[-1])[1]) and ends(_kids(k[-1])[2]))
            if not ends(ks[1]) or not ends(ks[2]): continue
            top = {k.spelling for x in st[:-1] if x.kind == K.DECL_STMT for k in _kids(x)} | {a.spelling for a in f.get_arguments()}
            if ks[2].kind == K.COMPOUND_STMT and any(k.spelling in top for x in _kids(ks[2]) if x.kind == K.DECL_STMT for k in _kids(x)): continue
            ind = _indent_at(src, s.extent.start.offset)
            b = src[ks[2].extent.start.offset + 1:ks[2].extent.end.offset - 1].decode().strip() if ks[2].kind == K.COMPOUND_STMT else u.text(ks[2])
            edit = [(ks[1].extent.end.offset, ks[2].extent.end.offset, f"\n{ind}{b}")]; break
        if edit is None: return done
        _apply(path, src, edit)
        if refused(path, src, flags, "tail_returns"): return done
        done += 1
    return done


# ---------------------------------------------------------------- pairs, struct_uses
def _plain_struct(t):
    """[(field, type)] of a struct of the file that holds only numbers (no methods, constructors or
    bases), else None. A class template's instance is not one."""
    d = t.get_canonical().get_declaration()
    if d is None or d.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or d.location.file is None: return None
    d = d.get_definition() or d
    fs = []
    for k in _kids(d):
        if k.kind == K.FIELD_DECL and (_el(k.type) or re.fullmatch(r"topstack_\w+_ref", d.spelling)) and not k.type.is_const_qualified(): fs.append((k.spelling, _plain(k.type)))
        elif k.kind not in (K.CXX_ACCESS_SPEC_DECL,): return None
    if not fs or d.location.file.name != d.translation_unit.spelling: return None
    return fs


_LESS = "/* topstack: for std::sort */ "


def drop_less(path, flags):
    """The operator< that pairs added goes when no sort uses it any more."""
    n = 0
    for m in reversed(list(re.finditer(re.escape(_LESS) + r"[^\n]*\n", path.read_text(errors="surrogateescape")))):
        before = path.read_bytes(); t = path.read_text(errors="surrogateescape")
        path.write_text(t[:m.start()] + t[m.end():], errors="surrogateescape")
        if _parse(path, flags)[1]: path.write_bytes(before)
        else: n += 1
    return n


def pairs(path, flags):
    """`std::pair<A, B>` of numbers, kept in arrays or vectors, becomes a struct of the file with the same
    two fields, first and second. Not when the file uses what only std::pair has (comparison other
    than by std::sort, tie, get, a map's elements)."""
    u = Unit(path, flags)
    if u.errs: return 0
    src = u.src.decode("latin-1")
    src = re.sub(r"(?<![\w:])std::pair(?=\s*\()", "std::make_pair", src)                       # V102: `std::pair(a, b)`
    pat = r"(?<![\w:])(?:std::)?pair\s*<\s*((?:std::)?[\w ]+?)\s*,\s*((?:std::)?[\w ]+?)\s*>"
    src0 = src; src = re.sub(r"(?<![\w:])pair(?=\s*<)", "std::pair", src); src = re.sub(r"(?<![\w:.])make_pair(?=\s*\()", "std::make_pair", src) if "using namespace std" in src else src      # V78
    src = re.sub(pat, lambda m: "std::pair<" + ", ".join("std::string" if x == "string" else x for x in (m[1], m[2])) + ">" if "string" in m[0] else m[0], src)
    kinds = {re.sub(r"\s+", " ", m.group(0)): (m.group(1), m.group(2)) for m in re.finditer(pat, src)}
    if not kinds: return 0
    queued = re.sub(r"priority_queue\s*<(?:[^<>;]|<(?:[^<>;]|<[^<>;]*>)*>)*>", "", src)                 # V85: less and greater of a queue: heap_queues writes them out
    if re.search(r"\b(tie|get\s*<|priority_queue|set\s*<|less\s*<|greater\s*<)", queued): return 0
    if re.search(r"map\s*<", src) and (re.search(r"map\s*<[^;]*pair", src) or any(_mine(c, path) and re.search(r"std::pair<const |_Rb_tree|_Node_(?:const_)?iterator", c.type.get_canonical().spelling) for c, _ in _walk(u.tu.cursor) if c.kind.is_expression() or c.kind == K.VAR_DECL)): return 0      # V85: a map's own elements
    ok = {"std::string", "string", "int", "long", "long long", "double", "float", "char", "bool", "unsigned", "unsigned int", "short", "std::size_t", "size_t", "int32_t", "int64_t", "uint", "unsigned long", "unsigned long long", "unsigned char", "unsigned short", *(q + b + "int" + w + "_t" for q in ("", "std::") for b in ("", "u") for w in ("8", "16", "32", "64"))}
    if any(a not in ok or b not in ok for a, b in kinds.values()): return 0
    names = {}
    for a, b in kinds.values(): names[(a, b)] = "topstack_pair_" + "_".join(x.replace("std::", "").replace(" ", "_") for x in (a, b))
    new = re.sub(pat, lambda m: names[(m.group(1), m.group(2))], src)
    if "make_pair" in new:
        # V78: a returned one is of the function's type
        f = {}
        for x in u.fns:
            m = re.fullmatch(pat, " ".join(x.result_type.spelling.split()).replace("unsigned int", "unsigned"))
            if m and (m[1], m[2]) in names:
                for r, _ in _walk(_body(x)):
                    if r.kind == K.RETURN_STMT and "make_pair" in u.text(r): f.setdefault(re.sub(r"\s", "", u.text(r)), names[(m[1], m[2])])
        for r, n in f.items():
            for m in reversed(list(re.finditer(r"return\s*\(?\s*std::make_pair\s*\(", new))):
                e = cr._match_paren(new, m.end() - 1)
                if re.sub(r"\s", "", new[m.start():e]) .replace("std::", "") == r.replace("std::", ""): new = new[:m.start()] + "return " + n + "{" + new[m.end():e - 1] + "}" + new[e:]
        if "make_pair" in new and len(names) != 1: return 0
        nm = next(iter(names.values()))
        while (m := re.search(r"std::make_pair\s*\(", new)):
            e = cr._match_paren(new, m.end() - 1); new = new[:m.start()] + nm + "{" + new[m.end():e - 1] + "}" + new[e:]
    if re.search(r"\bpair\s*<", new): return 0
    # std::sort needs the order std::pair has, until vectors_to_bufs replaces the sort
    less = lambda n: (f"{_LESS}static bool operator<(const {n}& a, const {n}& b) {{ return a.first < b.first || (!(b.first < a.first) && a.second < b.second); }}\n"
                      if "std::sort" in src or "priority_queue" in src else "") + (
                      f"{_LESS}static bool operator>(const {n}& a, const {n}& b) {{ return b.first < a.first || (!(a.first < b.first) && b.second < a.second); }}\n" if "priority_queue" in src else "")
    full = lambda T: "std::string" if T == "string" else T
    text = "".join(f"struct {n} {{\n    {full(a)} first{'' if 'string' in a else ' = ' + _zero(a)};\n    {full(b)} second{'' if 'string' in b else ' = ' + _zero(b)};\n}};\n{less(n)}\n" for (a, b), n in names.items())
    ms = [m.end() for m in re.finditer(r"^[ \t]*#[^\n]*\n", new, re.M)]
    at = ms[-1] if ms else 0
    path.write_bytes((new[:at] + "\n" + text + new[at:]).encode("latin-1"))
    return 0 if refused(path, u.src, flags, "pairs") else len(names)


def _svec(t):
    """The struct type of a std::vector<S> (or a reference to one), S as _plain_struct takes it."""
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    c = t.get_canonical()
    if not re.sub(r"^const ", "", c.spelling).startswith("std::vector<") or c.get_num_template_arguments() < 1: return None
    e = c.get_template_argument_type(0)
    return e if _plain_struct(e) else None


def struct_uses(path, flags):
    """A vector (or `new S[n]` array) of plain structs is used field by field: `S p = v[i];` becomes
    `S p{v[i].x, v[i].y};`, `v[i] = e;` and `std::swap(v[i], v[j]);` go through the fields, and
    `for (const S& p : v)` counts an index and names `v[i].x`. std::sort of a pair vector with no
    comparison of its own sorts by both fields."""
    done = 0
    while done < 200:
        u = Unit(path, flags)
        if u.errs: return done
        src, edit = u.src, None
        # `S* a = new S[n];` with `delete[] a;`, used only as a[i]
        for v, p in _walk(u.tu.cursor):
            if v.kind != K.VAR_DECL or not _mine(v, path) or v.type.get_canonical().kind != TK.POINTER or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
            S = v.type.get_canonical().get_pointee()
            m = re.search(r"=\s*new\s+[\w:]+\s*\[(.+)\]\s*(\(\))?\s*$", u.text(v), re.S)
            if not m or not _plain_struct(S) or u.fn(v) is None: continue
            ed, ok = [(*_whole(u, p), f"std::vector<{S.get_declaration().spelling}> {v.spelling}({m.group(1)});")], True
            for c, _ in _uses(u, {key(v)}):
                q = u.up(c); r = u.up(q) if q is not None else None
                if q is not None and q.kind == K.ARRAY_SUBSCRIPT_EXPR and not (r is not None and r.kind == K.UNARY_OPERATOR): continue
                if q is not None and q.kind == K.CXX_DELETE_EXPR and u.is_stmt(q): ed.append((*_whole(u, q), "")); continue
                if q is not None and q.kind == K.CALL_EXPR and q.spelling == "sort" and u.text(q).replace(" ", "").startswith(f"std::sort({v.spelling},{v.spelling}+"):
                    ed.append((c.extent.start.offset, c.extent.end.offset, f"{v.spelling}.begin()")); continue
                if q is not None and u.op(q) == "+" and u.up(q) is not None and u.up(q).spelling == "sort":
                    ed.append((c.extent.start.offset, c.extent.end.offset, f"{v.spelling}.begin()")); continue
                ok = False
            if ok:
                if b"#include <vector>" not in src: ed.append((0, 0, "#include <vector>\n"))
                edit = ed; break
        if edit is None:
            for c, p in _walk(u.tu.cursor):
                if not _mine(c, path) or u.fn(c) is None: continue
                ind = _indent_at(src, c.extent.start.offset)
                def elem(e):
                    e = _strip(e)
                    while e.kind == K.UNEXPOSED_EXPR and _kids(e): e = _strip(_kids(e)[0])
                    while e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
                    if e.kind == K.CALL_EXPR and e.spelling == "operator[]" and _svec(_strip(list(e.get_arguments())[0]).type) and no_effects(e): return u.text(e)
                    return None
                if c.kind == K.VAR_DECL and p.kind == K.DECL_STMT and len(_kids(p)) == 1 and _plain_struct(c.type) and c.type.kind != TK.LVALUEREFERENCE and u.up(p) is not None and u.up(p).kind == K.COMPOUND_STMT:
                    i = [k for k in _kids(c) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
                    e = elem(i[-1]) if i else None
                    if e:
                        S = c.type.get_canonical().get_declaration().spelling
                        edit = [(*_whole(u, p), f"{S} {c.spelling}{{{', '.join(f'{e}.{f}' for f, _ in _plain_struct(c.type))}}};")]; break
                asg = c.kind == K.BINARY_OPERATOR and u.op(c) == "=" and len(_kids(c)) == 2 or c.kind == K.CALL_EXPR and c.spelling == "operator=" and len(list(c.get_arguments())) == 2
                if asg and u.is_stmt(c):
                    l, r = _kids(c) if c.kind == K.BINARY_OPERATOR else list(c.get_arguments())
                    fs = _plain_struct(l.type) if l.type.get_canonical().kind == TK.RECORD else None
                    if not fs: continue
                    a, b, rt = elem(l), elem(r), u.text(r).strip()
                    if a is None and b is None: continue
                    a = a or (u.text(l) if _strip(l).kind == K.DECL_REF_EXPR else None)
                    if a is None: continue
                    if b or re.fullmatch(r"\w+", rt): vals = [f"{b or rt}.{f}" for f, _ in fs]
                    else:
                        m = re.fullmatch(r"(?:\w+\s*)?\{(.*)\}", rt, re.S)
                        xs = cr._split_top(m.group(1)) if m else None
                        if xs is None or len(xs) != len(fs) or re.search(r"\[", rt) and re.match(r"\w+", a).group(0) in rt: continue
                        vals = xs
                    edit = [(*_whole(u, c), f"\n{ind}".join(f"{a}.{f} = {x};" for (f, _), x in zip(fs, vals)))]; break
                if c.kind == K.CALL_EXPR and c.spelling == "swap" and u.is_stmt(c) and len(list(c.get_arguments())) == 2:
                    a, b = (elem(x) for x in c.get_arguments())
                    if a and b:
                        fs = _plain_struct(list(c.get_arguments())[0].type)
                        edit = [(*_whole(u, c), f"\n{ind}".join(f"std::swap({a}.{f}, {b}.{f});" for f, _ in fs))]; break
                if c.kind == K.CXX_FOR_RANGE_STMT and p.kind == K.COMPOUND_STMT:
                    m = re.match(r"for\s*\(\s*(?:const\s+)?([\w:]+)\s*(&?)\s*(\w+)\s*:\s*(\w+)\s*\)", u.text(c))
                    r = next((k for k in _kids(c) if k.kind == K.DECL_REF_EXPR or k.kind == K.UNEXPOSED_EXPR and _svec(k.type)), None)
                    if not m or r is None or not _svec(r.type) or not m.group(4) == u.text(r).strip(): continue
                    v = next(k for k in _kids(c) if k.kind == K.VAR_DECL); body = _kids(c)[-1]; i = fresh(src, "r"); ed = []; ok = True
                    for x, xp in _walk(body):
                        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash:
                            q = u.up(x)
                            if q is None or q.kind != K.MEMBER_REF_EXPR: ok = False; break
                            ed.append((x.extent.start.offset, x.extent.end.offset, f"{m.group(4)}[{i}]"))
                    if not ok or re.search(rf"\b{m.group(4)}\s*(\.\s*(push_back|clear|resize|erase|insert)|=)", u.text(body)): continue
                    n = fresh(src, "n"); s0 = c.extent.start.offset
                    ed.append((s0, s0 + len(m.group(0).encode()), f"int {n} = static_cast<int>({m.group(4)}.size());\n{ind}for (int {i} = 0; {i} < {n}; ++{i})"))
                    edit = ed; break
                if c.kind == K.CALL_EXPR and c.spelling in ("push_back", "emplace_back") and u.is_stmt(c) and _kids(c):
                    mr = _strip(_kids(c)[0])
                    if mr.kind != K.MEMBER_REF_EXPR or not _kids(mr) or not _svec(_strip(_kids(mr)[0]).type): continue
                    S = _svec(_strip(_kids(mr)[0]).type); nm = S.get_declaration().spelling; fs = _plain_struct(S)
                    a = list(c.get_arguments()); at = [u.text(x).strip() for x in a]
                    if c.spelling == "emplace_back" and len(a) == len(fs) and len(fs) > 1: new = f"{nm}{{{', '.join(at)}}}"
                    elif len(at) == 1 and re.fullmatch(r"\{.*\}", at[0], re.S): new = nm + at[0]
                    elif len(at) == 1 and re.fullmatch(r"\w+", at[0]) or len(at) == 1 and elem(a[0]): new = f"{nm}{{{', '.join(at[0] + '.' + f for f, _ in fs)}}}"
                    else: continue
                    edit = [(c.extent.start.offset, c.extent.end.offset, f"{u.text(_kids(mr)[0])}.push_back({new})")]; break
        if edit is None: return done
        _apply(path, src, edit)
        if refused(path, src, flags, "struct_uses"): return done
        done += 1
    return done


# ---------------------------------------------------------------- vec_assigns
def vec_assigns(path, flags):
    """`x = f(...);` where f returns a vector becomes `std::vector<T> x = f(...);` when x is declared
    in the same block and not used before, so vec_returns can hand x to f; else the result goes
    through a new vector that is copied into x."""
    done = 0
    while done < 50:
        u = Unit(path, flags)
        if u.errs: return done
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "operator=" or not _mine(c, path) or not u.is_stmt(c): continue
            a = list(c.get_arguments())
            if len(a) != 2 or not _vec_of(a[0].type): continue
            r = _strip(a[1])
            while r.kind == K.UNEXPOSED_EXPR and _kids(r): r = _strip(_kids(r)[0])
            if r.kind != K.CALL_EXPR or r.referenced is None or r.referenced.canonical.hash not in u.defs: continue
            T, x = _vec_of(a[0].type), ref(a[0])
            ind = _indent_at(u.src, c.extent.start.offset)
            edits = None
            if x is not None and x.kind == K.VAR_DECL and u.parent.get(nid(x)) is not None and u.parent[nid(x)].kind == K.DECL_STMT:
                ds = u.parent[nid(x)]; blk = u.parent.get(nid(ds))
                early = [y for y, _ in _walk(u.fn(c)) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == x.hash
                         and y.location.offset < c.extent.end.offset]
                inits = [k for k in _kids(x) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF) and list(k.get_arguments())]
                if len(early) == 1 and not inits and len(_kids(ds)) == 1 and blk is not None and nid(blk) == nid(u.up(c)):
                    edits = [(*_whole(u, ds), ""), (c.extent.start.offset, r.extent.start.offset, f"std::vector<{T}> {x.spelling} = ")]
            if edits is None:
                t = fresh(u.src, "r")
                edits = [(*_whole(u, c), f"std::vector<{T}> {t} = {u.text(r)};\n{ind}{u.text(a[0])} = {t};")]
            _apply(path, u.src, edits)
            if refused(path, u.src, flags, "vec_assigns"): return done
            done += 1; break
        else: return done
    return done


_PRINTS = re.compile(r"\b(printf|puts|putchar|cout|cerr|cin|scanf|abort|exit)\b")


def _is_ts_str(t): return re.sub(r"^const ", "", t.get_canonical().spelling) == "topstack::Str"


def _el(t):
    """What a GrowBuf's element or its field may be: a number, or (V69) a topstack::Str."""
    return _scalar(t) or _is_ts_str(t) or t.get_canonical().kind == TK.ENUM and re.fullmatch(r"(?:\(anonymous namespace\)::)?\w+", t.get_canonical().spelling) is not None      # V104: `enum class Color`


def _vec_of(t):
    """The element type of a std::vector of numbers (through a reference), else None."""
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    c = t.get_canonical()
    s = re.sub(r"^const ", "", c.spelling)
    if not s.startswith("std::vector<") or c.get_num_template_arguments() < 1: return None
    e = c.get_template_argument_type(0).get_canonical()
    return e.spelling if _el(e) else None


def _needs_bool(u, f):
    """f makes or grows a vector, or prints: things only a bool function (or the root) may do."""
    for x, _ in _walk(_body(f)):
        if x.kind == K.VAR_DECL and (_vec_of(x.type) or _svec(x.type)) and x.type.kind != TK.LVALUEREFERENCE: return True
        if x.kind == K.CALL_EXPR and x.spelling in ("push_back", "emplace_back", "resize", "assign", "insert"): return True
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and _PRINTS.fullmatch(x.spelling) and not _mine(x.referenced, u.path): return True
        if _is_lib(u, x) and not _math(u, x): return True
    return False


# ---------------------------------------------------------------- vectors_to_bufs
_PAIR_SORT = """// std::sort of pairs: by first, then by second (heap sort: equal pairs are the same)
static bool topstack_less_{T}({A} a1, {B} a2, {A} b1, {B} b2) {{ return a1 < b1 || (!(b1 < a1) && a2 < b2); }}
static void topstack_sift_{T}(topstack::GrowBuf<{T}>& v, int topstack_root, int topstack_len) {{
    int r = topstack_root;
    while (r * 2 + 1 < topstack_len) {{
        int c = r * 2 + 1;
        int d = c + 1;
        if (d < topstack_len) {{
            bool up = topstack_less_{T}(v[c].first, v[c].second, v[d].first, v[d].second);
            if (up) {{ c = d; }}
        }}
        bool less = topstack_less_{T}(v[r].first, v[r].second, v[c].first, v[c].second);
        if (!less) return;
        {A} t1 = v[r].first;
        {B} t2 = v[r].second;
        v[r].first = v[c].first;
        v[r].second = v[c].second;
        v[c].first = t1;
        v[c].second = t2;
        r = c;
    }}
}}
static void topstack_sort_{T}(topstack::GrowBuf<{T}>& v, int topstack_len) {{
    int i = topstack_len / 2 - 1;
    while (i >= 0) {{
        topstack_sift_{T}(v, i, topstack_len);
        i = i - 1;
    }}
    int e = topstack_len - 1;
    while (e > 0) {{
        {A} t1 = v[0].first;
        {B} t2 = v[0].second;
        v[0].first = v[e].first;
        v[0].second = v[e].second;
        v[e].first = t1;
        v[e].second = t2;
        topstack_sift_{T}(v, 0, e);
        e = e - 1;
    }}
}}
"""
_HELPERS = {
    "sort": """static void topstack_sift_{E_}(topstack::GrowBuf<{T}>& v, int topstack_root, int topstack_len) {{
    int topstack_r = topstack_root;
    while (topstack_r < topstack_len / 2) {{
        int topstack_c = topstack_r * 2 + 1;
        int topstack_d = topstack_c + 1;
        if (topstack_d < topstack_len && v[topstack_c] {lt} v[topstack_d]) {{ topstack_c = topstack_d; }}
        if (!(v[topstack_r] {lt} v[topstack_c])) return;
        {T} topstack_t = v[topstack_r];
        v[topstack_r] = v[topstack_c];
        v[topstack_c] = topstack_t;
        topstack_r = topstack_c;
    }}
}}
// std::sort over the first topstack_len elements (heap sort: equal numbers are interchangeable)
static void topstack_sort_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len) {{
    int topstack_i = topstack_len / 2 - 1;
    while (topstack_i >= 0) {{
        topstack_sift_{E_}(v, topstack_i, topstack_len);
        topstack_i = topstack_i - 1;
    }}
    int topstack_e = topstack_len - 1;
    while (topstack_e > 0) {{
        {T} topstack_t = v[0];
        v[0] = v[topstack_e];
        v[topstack_e] = topstack_t;
        topstack_sift_{E_}(v, 0, topstack_e);
        topstack_e = topstack_e - 1;
    }}
}}
""",
    "reverse": """static void topstack_reverse_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len) {{
    int topstack_lo = 0;
    int topstack_hi = topstack_len - 1;
    while (topstack_lo < topstack_hi) {{
        {T} topstack_t = v[topstack_lo];
        v[topstack_lo] = v[topstack_hi];
        v[topstack_hi] = topstack_t;
        topstack_lo = topstack_lo + 1;
        topstack_hi = topstack_hi - 1;
    }}
}}
""",
    "fill": """static void topstack_fill_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len, {T} topstack_x) {{
    int topstack_i = 0;
    while (topstack_i < topstack_len) {{
        v[topstack_i] = topstack_x;
        topstack_i = topstack_i + 1;
    }}
}}
""",
    "iota": """static void topstack_iota_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len, {T} topstack_x) {{
    int topstack_i = 0;
    {T} topstack_y = topstack_x;
    while (topstack_i < topstack_len) {{
        v[topstack_i] = topstack_y;
        topstack_y = static_cast<{T}>(topstack_y + 1);
        topstack_i = topstack_i + 1;
    }}
}}
""",
    "is_sorted": """static bool topstack_is_sorted_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len) {{
    int topstack_i = 1;
    while (topstack_i < topstack_len) {{
        int topstack_p = topstack_i - 1;
        if (v[topstack_i] < v[topstack_p]) return false;
        topstack_i = topstack_i + 1;
    }}
    return true;
}}
""",
    "accumulate": """static {A} topstack_sum_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len, {A} topstack_from) {{
    {A} topstack_s = topstack_from;
    int topstack_i = 0;
    while (topstack_i < topstack_len) {{
        topstack_s = static_cast<{A}>(topstack_s + v[topstack_i]);
        topstack_i = topstack_i + 1;
    }}
    return topstack_s;
}}
""",
    "best": """static {T} topstack_{M}_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len) {{
    {T} topstack_b = v[0];
    int topstack_i = 1;
    while (topstack_i < topstack_len) {{
        if ({CMP}) {{ topstack_b = v[topstack_i]; }}
        topstack_i = topstack_i + 1;
    }}
    return topstack_b;
}}
""",
    "contains": """static bool topstack_contains_{E_}(topstack::GrowBuf<{T}>& v, int topstack_len, {T} topstack_x) {{
    int topstack_i = 0;
    while (topstack_i < topstack_len) {{
        if (v[topstack_i] == topstack_x) return true;
        topstack_i = topstack_i + 1;
    }}
    return false;
}}
""",
}


def _range(u, a, b):
    """(vector expression, length text or None for all) of iterators `v.begin(), v.end()` (or
    `v.begin() + n`, std::begin(v)), else None."""
    def side(e):
        t = re.sub(r"\s+", "", u.text(e))
        m = re.fullmatch(r"([\w.]+?)\.c?(begin|end)\(\)(?:\+(.+))?", t) or re.fullmatch(r"std::(begin|end)\(([\w.]+)\)", t)
        if not m: return None
        if len(m.groups()) == 2: return m.group(2), m.group(1), None
        if m.group(3) is not None:
            raw = u.text(e); return m.group(1), m.group(2), raw[raw.index("+", raw.index(")")) + 1:].strip()
        return m.group(1), m.group(2), None
    x, y = side(a), side(b)
    if not x or not y or x[0] != y[0] or x[1] != "begin" or x[2]: return None
    if y[1] == "end": return (x[0], None) if y[2] is None else None
    return x[0], y[2] or "0"


def vectors_to_bufs(path, flags):
    """See the module's text. V75: when the result does not compile, the vectors that cannot change stay and the
    others change all the same."""
    groups = []
    k = _vectors_to_bufs(path, flags, None, groups)
    if k >= 0 or len(groups) < 2: return max(k, 0)
    keep = set()
    for x in groups[:24]:
        was = path.read_bytes()
        if _vectors_to_bufs(path, flags, keep | {x}, []) > 0: keep.add(x); path.write_bytes(was)
    return max(_vectors_to_bufs(path, flags, keep, []), 0) if keep else 0


def _vectors_to_bufs(path, flags, only, groups):
    u = Unit(path, flags)
    if u.errs: return 0
    src, g = u.src, Groups()
    def vec_of(t):
        s = _svec(t)
        return s.get_canonical().get_declaration().spelling if s else _vec_of(t)
    structs = {}
    decls = _decls(u, vec_of)
    if not decls: return 0
    el = {k: vec_of(ds[0].type) for k, ds in decls.items()}
    for k, ds in decls.items():
        if _svec(ds[0].type): structs[el[k]] = _plain_struct(_svec(ds[0].type))
    keys = set(decls)
    helpers = {}                     # key -> set of helper texts
    for k in keys: g.find(k)
    def need(k, *t): helpers.setdefault(k, []).extend(t)
    def fill(k, nm, n, x, ret, ind):
        """n copies of x pushed on nm."""
        c, m = fresh(src, "k"), fresh(src, "n")
        lit = re.fullmatch(r"\(?(\d+)\)?", n.strip())
        head = "" if lit else f"int {m} = static_cast<int>({n});\n{ind}"
        return (f"{head}for (int {c} = 0; {c} < {lit.group(1) if lit else m}; ++{c}) {{\n{ind}    if (!{nm}.push({x})) {ret}\n{ind}}}")
    def value(T, e):
        """An element's text, converted to T where C++ would convert it."""
        t = e if isinstance(e, str) else u.text(e)
        if isinstance(e, str): return t
        if T in structs:
            t = t.strip()
            if t.startswith("{"): return T + t
            return f"{T}{{{', '.join(t + '.' + f for f, _ in structs[T])}}}" if re.fullmatch(r"\w+", t) else t
        s = _strip(e)
        while s.kind == K.UNEXPOSED_EXPR and _kids(s): s = _kids(s)[0]
        st = s.type.get_canonical().spelling.replace("const ", "")
        if s.kind == K.INTEGER_LITERAL and T in ("double", "float"): return t + (".0" if T == "double" else ".0f") if re.fullmatch(r"\d+", t) else f"static_cast<{T}>({t})"
        if st == T or s.kind in (K.INTEGER_LITERAL, K.CXX_BOOL_LITERAL_EXPR) and T in ("int", "bool") and st in ("int", "bool") and (T == "int" or st == "bool"): return t
        if T == "bool" and re.fullmatch(r"\d+", t): return "true" if int(t) else "false"       # V105
        if T == "bool" and s.type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG): return f"({t}) != 0"
        return f"static_cast<{T}>({t})"
    def pushes(k, nm, vals, ret, ind):
        return f"\n{ind}".join(f"if (!{nm}.push({value(el[k], v)})) {ret}" for v in vals)
    def copied(k, nm, of, ret, ind):
        """V102: the elements of `of`, a buffer of structs, pushed on nm field by field."""
        t = fresh(src, "x"); n = fresh(src, "n")
        return (f"int {n} = static_cast<int>({of}.size());\n{ind}for (int {t} = 0; {t} < {n}; ++{t}) {{\n{ind}    if (!{nm}.push({el[k]}{{{', '.join(f'{of}[{t}].{f}' for f, _ in structs[el[k]])}}})) {ret}\n{ind}}}")
    def filled(k, nm, d, ret, ind):
        """Statements that build what d's initializer says, or None."""
        init = [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
        if not init: return ""
        e = init[-1]
        il = next((x for x, _ in _walk(e) if x.kind == K.INIT_LIST_EXPR), None)
        ctor = e
        while ctor.kind == K.UNEXPOSED_EXPR and _kids(ctor): ctor = _kids(ctor)[0]
        if il is not None and ctor.kind != K.INIT_LIST_EXPR and not u.text(e).rstrip().endswith("}"): return None
        if il is not None:
            vs = _kids(il)
            while len(vs) == 1 and vs[0].kind in (K.INIT_LIST_EXPR, K.UNEXPOSED_EXPR) and _kids(vs[0]) and any(z.kind == K.INIT_LIST_EXPR for z, _ in _walk(vs[0])):
                inner = next(z for z, _ in _walk(vs[0]) if z.kind == K.INIT_LIST_EXPR); vs = _kids(inner)
            return pushes(k, nm, vs, ret, ind) if len(vs) <= 256 else None
        while ctor.kind == K.CALL_EXPR and len(_kids(ctor)) == 1 and ctor.referenced is not None and ctor.referenced.kind == K.CONSTRUCTOR \
                and vec_of(_kids(ctor)[0].type): ctor = _strip(_kids(ctor)[0])
        if ctor.kind == K.DECL_REF_EXPR and key(ctor.referenced) in keys and el[k] in structs:           # V102: a copy of a table of structs
            join(k, key(ctor.referenced)); return copied(k, nm, ctor.spelling, ret, ind)
        if ctor.kind == K.DECL_REF_EXPR and key(ctor.referenced) in keys and el[k] not in structs:       # a copy
            j = key(ctor.referenced); join(k, j)
            t = fresh(src, "x")
            return f"for ({el[k]} {t} : {ctor.spelling}) {{\n{ind}    if (!{nm}.push({t})) {ret}\n{ind}}}"
        if ctor.kind == K.CALL_EXPR and (ctor.referenced is None or ctor.referenced.kind == K.CONSTRUCTOR):
            a = [x for x in ctor.get_arguments()]
            a = [x for x in a if u.src[x.extent.start.offset:x.extent.end.offset]]
            if not a: return ""
            if u.text(d).rstrip().endswith("}") : return pushes(k, nm, a, ret, ind)
            if any(re.search(r"\b(begin|end)\s*\(", u.text(x)) for x in a): return None
            if len(a) == 1: return fill(k, nm, u.text(a[0]), _zero(el[k]) if el[k] not in structs else el[k] + '{}', ret, ind)
            if len(a) == 2 and _scalar(_strip(a[1]).type): return fill(k, nm, u.text(a[0]), value(el[k], a[1]), ret, ind)
        return None
    def join(a, b):
        if el[a] != el[b]: g.drop(a); g.drop(b)
        g.join(a, b)
    for k, ds in decls.items():
        T = el[k]
        for d in ds:
            if d.kind == K.PARM_DECL:
                f = d.semantic_parent
                if d.type.kind != TK.LVALUEREFERENCE or f is None or f.canonical.hash not in u.defs or f.spelling == "main" or public_names.keeps(f): g.drop(k); continue
                g.edit(k, d.extent.start.offset, d.extent.end.offset, f"topstack::GrowBuf<{T}>& {d.spelling}"); g.mark(k); continue
            if d.type.kind == TK.LVALUEREFERENCE: g.drop(k); continue
            if d.kind == K.FIELD_DECL:
                if _shares_line(u, d) or [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]: g.drop(k); continue
                g.edit(k, d.extent.start.offset, d.extent.end.offset, f"topstack::GrowBuf<{T}> {d.spelling}"); g.mark(k); continue
            p = u.parent.get(nid(d))
            if p is None: g.drop(k); continue
            if p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE):
                if [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF) and list(x.get_arguments())]: g.drop(k); continue
                if any(x.kind == K.INIT_LIST_EXPR for x, _ in _walk(d)): g.drop(k); continue
                if src[d.location.offset + len(d.spelling):d.extent.end.offset].strip() not in (b"", b"{}", b"()"): g.drop(k); continue     # V75: it starts with elements (const_vectors moves them)
                g.edit(k, d.extent.start.offset, d.extent.end.offset, f"static topstack::GrowBuf<{T}> {d.spelling}"); g.mark(k); continue
            f = u.fn(d)
            ret = fail_of(f) if f is not None else None
            if p.kind != K.DECL_STMT or len(_kids(p)) != 1 or ret is None or re.search(r"\bstatic\b", u.text(p)): g.drop(k); continue
            ind = _indent_at(src, p.extent.start.offset)
            how = filled(k, d.spelling, d, ret, ind)
            if how is None: g.drop(k); continue
            g.mark(k)
            g.edit(k, *_whole(u, p), f"topstack::GrowBuf<{T}> {d.spelling};" + (f"\n{ind}{how}" if how else ""))
    fills_ = {}
    for c, k in _uses(u, keys):
        q = u.up(c)
        if q is not None and q.kind == K.MEMBER_REF_EXPR and q.spelling in ("push_back", "emplace_back", "assign", "resize", "clear", "pop_back", "insert", "erase", "swap") or \
                q is not None and q.kind == K.CALL_EXPR and q.spelling == "operator=": fills_.setdefault(k, []).append(c)
    loops_ = lambda c: any(x.kind in LOOPS for x in _above(u, c))
    def first_fill(k):
        """V75: the one thing that ever changes the size of a table of pointers, done once in main: it was empty."""
        cs = fills_.get(k, []); ds = decls[k]
        return re.fullmatch(r"topstack_\w+_ref", el[k]) is not None and len(cs) == 1 and u.fn(cs[0]) is not None and u.fn(cs[0]).spelling == ROOT and not loops_(cs[0]) and all(d.kind != K.PARM_DECL and "(" not in u.text(d) for d in ds)
    def algo(c, k):
        """A standard algorithm over the vector, found from its `v.begin()`; True when it has a form."""
        call = c
        while call is not None and not (call.kind == K.CALL_EXPR and call.spelling in
                                        ("sort", "reverse", "fill", "iota", "accumulate", "max_element", "min_element", "is_sorted", "find", "stable_sort")):
            call = u.parent.get(nid(call))
            if call is None or call.kind in (K.COMPOUND_STMT, K.DECL_STMT): return False
        a = list(call.get_arguments()); T = el[k]; E_ = re.sub(r"\W+", "_", T)
        r = _range(u, a[0], a[1]) if len(a) >= 2 else None
        if r is None or call.spelling != "sort" and call.referenced is not None and _mine(call.referenced, path): return False
        nm, n = r
        if nm != u.text(c): return False
        if not (a[0].extent.start.offset <= c.extent.start.offset < a[0].extent.end.offset): return True    # done from the first
        n = f"static_cast<int>({nm}.size())" if n is None else f"static_cast<int>({n})" if not re.fullmatch(r"\d+|\w+", n) else n
        t = "sort" if call.spelling == "stable_sort" else call.spelling
        if T in structs:
            fs = structs[T]
            if call.spelling != "sort" or len(a) != 2 or not u.is_stmt(call) or [f for f, _ in fs] != ["first", "second"] or not T.startswith("topstack_pair_"): return False
            need(k, _PAIR_SORT.format(T=T, A=fs[0][1], B=fs[1][1])); g.edit(k, *_whole(u, call), f"topstack_sort_{T}({nm}, {n});"); return True
        s0, s1 = _whole(u, call)
        rest = a[2:]
        if t == "sort":
            lt = "<"
            if rest:
                if not re.fullmatch(r"std::greater\s*<[\w\s]*>\s*(\(\)|\{\})", u.text(rest[0]).strip()): return False
                lt = ">"; E_ += "_down"
            if not u.is_stmt(call): return False
            need(k, _HELPERS["sort"].format(T=T, E_=E_, lt=lt)); g.edit(k, s0, s1, f"topstack_sort_{E_}({nm}, {n});"); return True
        if t == "reverse" and not rest and u.is_stmt(call):
            need(k, _HELPERS[t].format(T=T, E_=E_)); g.edit(k, s0, s1, f"topstack_reverse_{E_}({nm}, {n});"); return True
        if t in ("fill", "iota") and len(rest) == 1 and u.is_stmt(call):
            need(k, _HELPERS[t].format(T=T, E_=E_)); g.edit(k, s0, s1, f"topstack_{t}_{E_}({nm}, {n}, {value(T, rest[0])});"); return True
        # the rest give a value: worked out just before the statement
        st = u.stmt(call)
        if st is None or u.maybe(call, st) or not all(no_effects(x) for x in rest): return False
        ind = _indent_at(src, st.extent.start.offset); v = fresh(src, "w")
        if t == "is_sorted" and not rest:
            need(k, _HELPERS[t].format(T=T, E_=E_)); ty, e, tgt = "bool", f"topstack_is_sorted_{E_}({nm}, {n})", call
        elif t == "accumulate" and len(rest) == 1 and _scalar(call.type):
            A = call.type.get_canonical().spelling; E_ += "_" + A.replace(" ", "_")
            need(k, _HELPERS[t].format(T=T, E_=E_, A=A)); ty, e, tgt = A, f"topstack_sum_{E_}({nm}, {n}, {value(A, rest[0])})", call
        elif t in ("max_element", "min_element") and not rest:
            tgt = u.up(call)
            while tgt is not None and tgt.kind == K.UNEXPOSED_EXPR: tgt = u.up(tgt)
            if tgt is None or not u.text(tgt).startswith("*") or tgt.kind not in (K.UNARY_OPERATOR, K.CALL_EXPR): return False
            M = t[:3]; cmp_ = "topstack_b < v[topstack_i]" if M == "max" else "v[topstack_i] < topstack_b"
            need(k, _HELPERS["best"].format(T=T, E_=E_, M=M, CMP=cmp_).replace("v_none", _zero(T)))
            ty, e = T, f"topstack_{M}_{E_}({nm}, {n})"
        elif t == "find" and len(rest) == 1:
            tgt = u.up(call)
            if tgt is None or tgt.spelling not in ("operator!=", "operator=="): return False
            other = [x for x in tgt.get_arguments() if not (x.extent.start.offset <= call.extent.start.offset < x.extent.end.offset)]
            if len(other) != 1 or re.sub(r"\s+", "", u.text(other[0])) not in (f"{nm}.end()", f"std::end({nm})"): return False
            need(k, _HELPERS["contains"].format(T=T, E_=E_)); ty, e = "bool", f"topstack_contains_{E_}({nm}, {n}, {value(T, rest[0])})"
            if cr._cmp_op(src, tgt) == "operator==":
                g.edit(k, st.extent.start.offset, st.extent.start.offset, f"bool {v} = {e};\n{ind}")
                g.edit(k, tgt.extent.start.offset, tgt.extent.end.offset, f"!{v}"); return True
        else: return False
        g.edit(k, st.extent.start.offset, st.extent.start.offset, f"{ty} {v} = {e};\n{ind}")
        g.edit(k, tgt.extent.start.offset, tgt.extent.end.offset, v)
        return True
    for c, k in _uses(u, keys):
        p = u.up(c); nm = u.text(c); T = el[k]
        f = u.fn(c)
        if p is None or src[c.location.offset:c.location.offset + len(c.spelling)].decode(errors="replace") != c.spelling: g.drop(k); continue
        if p.kind == K.CONSTRUCTOR:
            # a constructor's `field(n)`: the fill comes first in its body (V76)
            ks = _kids(p); i = next((i for i, x in enumerate(ks) if x.hash == c.hash), None)
            e = ks[i + 1] if i is not None and i + 1 < len(ks) else None
            a = [x for x in e.get_arguments()] if e is not None and e.kind == K.CALL_EXPR else None
            if a is None: g.drop(k); continue
            t = src[c.extent.start.offset:e.extent.end.offset + 1].decode()
            if a:
                if len(a) > 2 or "{" in t: g.drop(k); continue
                o = _body(p).extent.start.offset + 1; ind = _indent_at(src, p.extent.start.offset) + "    "
                g.edit(k, o, o, f"\n{ind}" + fill(k, nm, u.text(a[0]), value(T, a[1]) if len(a) == 2 else _zero(T), fail_of(p), ind))
            g.edit(k, *_drop_init(src, c.extent.start.offset), "")
            continue
        if p.kind == K.CXX_FOR_RANGE_STMT and T not in structs: continue
        if p.kind == K.CALL_EXPR and p.spelling == "operator[]":
            if T in structs and (u.up(p) is None or u.up(p).kind != K.MEMBER_REF_EXPR): g.drop(k)       # struct_uses has made whole elements go by fields
            continue
        if p.kind == K.MEMBER_REF_EXPR:
            m, call = p.spelling, u.up(p)
            if call is None or call.kind != K.CALL_EXPR: g.drop(k); continue
            a = list(call.get_arguments()); ind = _indent_at(src, call.extent.start.offset)
            ret = fail_of(f) if f is not None else None
            stm = u.is_stmt(call); s0, s1 = _whole(u, call)
            if m == "size": continue
            if m == "empty": g.edit(k, call.extent.start.offset, call.extent.end.offset, f"({nm}.size() == 0)"); continue
            if m == "at" and len(a) == 1 and b"catch" not in src:
                g.edit(k, c.extent.end.offset, a[0].extent.start.offset, "["); g.edit(k, a[0].extent.end.offset, call.extent.end.offset, "]"); continue
            if m == "front": g.edit(k, call.extent.start.offset, call.extent.end.offset, f"{nm}[0]"); continue
            if m == "back": g.edit(k, call.extent.start.offset, call.extent.end.offset, f"{nm}[static_cast<int>({nm}.size()) - 1]"); continue
            if m in ("begin", "end", "cbegin", "cend"):
                if m.endswith("end"):
                    # handled from the begin() of the same call
                    top = call
                    while top is not None and not (top.kind == K.CALL_EXPR and top.spelling in ("sort", "stable_sort", "reverse", "fill", "iota", "accumulate", "max_element", "min_element", "is_sorted", "find", "operator!=", "operator==")):
                        top = u.parent.get(nid(top))
                        if top is None or top.kind == K.COMPOUND_STMT: break
                    if top is None or top.kind != K.CALL_EXPR or top.spelling in ("operator!=", "operator==") and "find" not in u.text(top): g.drop(k)
                    continue
                if not algo(c, k):
                    q = u.up(call)
                    if q is not None and q.kind == K.BINARY_OPERATOR or q is not None and q.spelling == "operator+":
                        top = u.up(q)
                        while top is not None and top.kind == K.UNEXPOSED_EXPR: top = u.up(top)
                        if top is not None and top.kind == K.CALL_EXPR and top.spelling in ("sort", "reverse", "fill", "iota", "is_sorted", "accumulate", "max_element", "min_element"): continue
                    g.drop(k)
                continue
            if not stm: g.drop(k); continue
            if m == "clear": continue
            if m == "pop_back": g.edit(k, s0, s1, f"{nm}.truncate({nm}.size() - 1);"); continue
            if m == "reserve": g.edit(k, s0, s1, ""); continue
            if ret is None: g.drop(k); continue
            if m in ("push_back", "emplace_back") and len(a) == 1 and ret: g.edit(k, s0, s1, f"if (!{nm}.push({value(T, a[0])})) {ret}"); continue
            pins = ""                                                 # V100: worked out once, before the buffer changes: `v.assign(3, v.size())`
            def pin(t, y):
                nonlocal pins
                if not re.search(rf"\(|\[|\b{re.escape(nm.split('.')[-1].split('>')[-1])}\b", y): return y
                z = fresh(src, "a"); pins += f"{t} {z} = {y};\n{ind}"; return z
            if m == "assign" and len(a) == 2 and _scalar(_strip(a[0]).type):
                h, y = pin("int", u.text(a[0]) if _strip(a[0]).type.get_canonical().spelling == "int" else f"static_cast<int>({u.text(a[0])})") if re.search(r"\(|\[", u.text(a[0])) else u.text(a[0]), pin(T, value(T, a[1]))
                g.edit(k, s0, s1, pins + ("" if first_fill(k) else f"{nm}.clear();\n{ind}") + fill(k, nm, h, y, ret, ind)); continue
            if m == "resize" and len(a) == 2 and not u.text(a[1]).strip(): a = a[:1]                 # V105: std::vector<bool>'s second argument, left out
            if m == "resize" and ret and (T not in structs or len(a) == 1):
                if first_fill(k) and len(a) == 1: g.edit(k, s0, s1, fill(k, nm, u.text(a[0]), _fill(T), ret, ind)); continue
                n, t = fresh(src, "n"), fresh(src, "k")
                x = pin(T, value(T, a[1])) if len(a) == 2 else _fill(T)
                wide = _strip(a[0]).type.get_canonical().get_size() > 4; I = "long long" if wide else "int"; cut = f"static_cast<int>({n})" if wide else n      # V105: `r.resize(a.size() + b.size())`: in an int the sum would be another number to the verifier
                g.edit(k, s0, s1, f"{pins}{I} {n} = static_cast<{I}>({u.text(a[0])});\n{ind}if ({n} >= 0 && {n} < {nm}.size()) {{ {nm}.truncate({cut}); }}\n{ind}"
                                  f"{I} {t} = static_cast<{I}>({nm}.size());\n{ind}while ({t} < {n}) {{\n{ind}    if (!{nm}.push({x})) {ret}\n{ind}    {t} = {t} + 1;\n{ind}}}"); continue
            g.drop(k); continue
        if p.kind == K.CALL_EXPR:
            h = _callee(u, p)
            args = list(p.get_arguments())
            i = next((i for i, a in enumerate(args) if _strip(a).hash == c.hash), None)
            if h is not None and i is not None and ("p", h.canonical.hash, i) in keys: join(k, ("p", h.canonical.hash, i)); continue
            if p.spelling == "operator=" and u.is_stmt(p) and len(args) == 2 and _strip(args[0]).hash == c.hash and f is not None and fail_of(f):
                r = _strip(args[1]); ind = _indent_at(src, p.extent.start.offset); s0, s1 = _whole(u, p)
                il = next((x for x, _ in _walk(args[1]) if x.kind == K.INIT_LIST_EXPR), None)
                if il is not None and re.search(rf"\b{re.escape(c.spelling)}\b", u.text(args[1])): g.drop(k); continue       # `v = {v[1], v[0]};`
                if r.kind == K.DECL_REF_EXPR and key(r.referenced) == k and c.kind == K.DECL_REF_EXPR: g.edit(k, s0, s1, ";"); continue      # v = v;
                if il is not None and re.match(r"(?:std::vector\s*<[^{}()]*>\s*)?\{", u.text(args[1])):
                    g.edit(k, s0, s1, f"{nm}.clear();\n{ind}" + pushes(k, nm, _kids(il), fail_of(f), ind)); continue
                rt = u.text(r).strip()
                if r.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and (T in structs or r.kind == K.MEMBER_REF_EXPR) and key(r.referenced) in keys and rt != nm.strip() and re.fullmatch(r"[\w.>-]+", rt):      # V102
                    j = key(r.referenced); join(k, j); of = rt; first = ""
                    push = lambda to, of: copied(k, to, of, fail_of(f), ind) if T in structs else f"for ({T} {(x_ := fresh(src, 'x'))} : {of}) {{\n{ind}    if (!{to}.push({x_})) {fail_of(f)}\n{ind}}}"
                    if j == k: of = fresh(src, "l"); first = f"topstack::GrowBuf<{T}> {of};\n{ind}{push(of, rt)}\n{ind}"      # the same field of two objects, which could be one
                    g.edit(k, s0, s1, f"{first}{nm}.clear();\n{ind}{push(nm, of)}"); continue
                if r.kind == K.DECL_REF_EXPR and key(r.referenced) in keys and key(r.referenced) != k and T not in structs:
                    join(k, key(r.referenced)); t = fresh(src, "x")
                    g.edit(k, s0, s1, f"{nm}.clear();\n{ind}for ({T} {t} : {r.spelling}) {{\n{ind}    if (!{nm}.push({t})) {fail_of(f)}\n{ind}}}"); continue
            if p.spelling == "operator=" and len(args) == 2 and _strip(args[1]).hash == c.hash and key(ref(args[0])) in keys: continue
            if p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR and u.up(p) is not None and u.up(p).kind == K.VAR_DECL and key(u.up(p)) in keys: continue
        if p.kind == K.VAR_DECL and key(p) in keys: continue
        g.drop(k)
    ch = g.chosen()
    first_of = {}
    for k, ds in decls.items(): first_of[g.find(k)] = min([first_of.get(g.find(k), 1 << 60)] + [d.location.offset for d in ds])
    if only is not None: ch = {r for r in ch if first_of.get(r) in only}
    groups += sorted(first_of[r] for r in ch if r in first_of)
    if not ch: return 0
    edits = [e for r in ch for e in g.edits.get(r, [])]
    if overlaps(edits):
        if DEBUG:
            e = in_order(edits)
            for a, b in zip(e, e[1:]):
                if a[1] > b[0] and a[0] != a[1]: print('    [vectors_to_bufs] edits overlap:', a, b, file=sys.stderr)
        return -1
    pre = []
    for k, ts in helpers.items():
        if g.find(k) in ch: pre += [t for t in dict.fromkeys(ts) if t not in pre]
    pre = [t for t in pre if re.search(r"topstack_\w+(?=\()", t) and (w := re.search(r"static [\w: ]+? (topstack_\w+)\(", t)) and w.group(1).encode() + b"(topstack::" not in src]
    at = min([f.extent.start.offset for f in u.fns] + [c.extent.start.offset for c in _kids(u.tu.cursor) if _mine(c, path) and c.kind in (K.CLASS_DECL, K.STRUCT_DECL, K.NAMESPACE)] or [0])
    for q in [q for q in pre if (w := re.search(r"GrowBuf<([\w ]+)>", q)) and w.group(1) in structs]:
        S = re.search(r"GrowBuf<([\w ]+)>", q).group(1)
        d = next(c for c, _ in _walk(u.tu.cursor) if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and c.spelling == S and _mine(c, path))
        e = _semi_end(src, d.extent.end.offset); edits.append((e, e, "\n\n" + q)); pre.remove(q)
    if pre: edits.append((_line_start(src, at), _line_start(src, at), "\n".join(pre) + "\n"))
    inc = b"".join(b"#include <topstack/" + h + b".hpp>\n" for h in (b"grow_buf", b"stack") if b"topstack/" + h + b".hpp" not in src).decode()
    if inc: edits.append((0, 0, inc))
    _apply(path, src, sorted(set(edits)))
    if refused(path, src, flags, "vectors_to_bufs"): return -1
    return sum(1 for k in keys if g.find(k) in ch)


def _line_start(src, o):
    """The start of the line at o, before any comment lines directly above it."""
    s = src.rfind(b"\n", 0, o) + 1
    m = re.search(rb"(?:/\*(?:(?!\*/).)*\*/[ \t]*\n|(?:(?:(?<=\n)|(?<![\s\S]))[ \t]*//[^\n]*\n)+)\Z", src[:s], re.S)
    return m.start() if m else s


def _drop_init(src, o):
    """The span of the member initializer that starts at o, with one comma (or the colon)."""
    t = src.decode("latin-1")
    e = cr._match_paren(t, min(i for i in (t.find("(", o), t.find("{", o)) if i >= 0))
    a = o
    while t[a - 1].isspace(): a -= 1
    b = e
    while t[b].isspace(): b += 1
    if t[a - 1] == ",": return a - 1, e
    if t[b] == ",":
        b += 1
        while t[b].isspace(): b += 1
        return o, b
    return a - 1, e           # the only one: the colon goes too


# ---------------------------------------------------------------- open_conditions, hoist_calls
def _heavy(u):
    """The file's functions the checked code only calls as a statement of their own: they take a
    container, print, allocate, loop with while, recurse, or call such a function."""
    out = set()
    for f in u.fns:
        if any(_vec_of(a.type) or _svec(a.type) for a in f.get_arguments()) or _needs_bool(u, f): out.add(f.canonical.hash)
        if any(a.type.kind == TK.LVALUEREFERENCE or a.type.get_canonical().kind == TK.RECORD and _plain_struct(a.type) for a in f.get_arguments()): out.add(f.canonical.hash)     # V78: or a struct
        for x, _ in _walk(_body(f)):
            if x.kind == K.WHILE_STMT or x.kind == K.CXX_THIS_EXPR: out.add(f.canonical.hash)
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash: out.add(f.canonical.hash)
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and _vec_of(x.type): out.add(f.canonical.hash)
        if f.kind == K.CXX_METHOD: out.add(f.canonical.hash)
    grow = True
    while grow:
        grow = False
        for f in u.fns:
            if f.canonical.hash in out: continue
            if any(x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and ref(_kids(x)[0]) is not None
                   and ref(_kids(x)[0]).semantic_parent is not None and ref(_kids(x)[0]).semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)
                   and (x.kind != K.BINARY_OPERATOR or u.op(x) == "=") and (x.kind != K.UNARY_OPERATOR or "++" in u.text(x) or "--" in u.text(x))
                   for x, _ in _walk(_body(f))): out.add(f.canonical.hash); grow = True; continue      # writes a global
            if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in out for x, _ in _walk(_body(f))):
                out.add(f.canonical.hash); grow = True
    return out


def _heavy_calls(u, heavy, lib=False):
    return [c for c, _ in _walk(u.tu.cursor) if c.kind == K.CALL_EXPR and _mine(c, u.path) and c.referenced is not None
            and (c.referenced.canonical.hash in heavy or lib and _is_lib(u, c) and not _math(u, c)) and u.fn(c) is not None]


EVERY_FILE = [False]                 # V78: second_forms turns these passes on in a file they leave alone


def _uses_array(u):
    """The file works on arrays or vectors of numbers: these passes leave other files alone."""
    return EVERY_FILE[0] or any(c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and _mine(c, u.path) and (_vec_of(c.type) or _svec(c.type)) for c, _ in _walk(u.tu.cursor))


def open_conditions(path, flags, heavy=None):
    """A call the checked code allows only as its own statement, sitting where it runs only
    sometimes, gets a statement to itself:
      while (A && f(v)) B    ->  while (true) { if (!(A)) break; if (!(f(v))) break; B }
      x = c ? f(v) : 0;      ->  if (c) { x = f(v); } else { x = 0; }
      if (A && f(v)) ...     ->  bool t = A; if (t) { t = f(v); } if (t) ..."""
    done = 0
    while done < 100:
        u = Unit(path, flags)
        if u.errs or not heavy and not _uses_array(u): return done
        src, edit = u.src, None
        for c in _heavy_calls(u, heavy(u) if heavy else _heavy(u), lib=not heavy):
            x, st, top = c, None, None
            while True:
                p = u.parent.get(nid(x))
                if p is None or p.kind in (K.COMPOUND_STMT, K.LAMBDA_EXPR): break
                if p.kind == K.WHILE_STMT and nid(x) == nid(_kids(p)[0]): st = p; break
                x = p
            if st is not None:
                body = _kids(st)[1]; ind = _indent_at(src, st.extent.start.offset)
                if body.kind != K.COMPOUND_STMT: break
                tests = f"\n{ind}    ".join(f"if (!({u.text(z)})) break;" for z in _conjuncts(u, _kids(st)[0]))
                edit = (st.extent.start.offset, body.extent.start.offset + 1, f"while (true) {{\n{ind}    {tests}"); break
            st = u.stmt(c)
            if st is None or not u.maybe(c, st): continue
            ind = _indent_at(src, st.extent.start.offset)
            # the outermost place that makes c conditional
            x, top = c, None
            while nid(x) != nid(st):
                p = u.parent.get(nid(x))
                if p.kind == K.CONDITIONAL_OPERATOR and nid(x) != nid(_kids(p)[0]) or \
                        p.kind == K.BINARY_OPERATOR and u.op(p) in ("&&", "||") and nid(x) == nid(_kids(p)[1]): top = p
                x = p
            ks = _kids(top)
            if top.kind == K.CONDITIONAL_OPERATOR:
                if not _scalar(top.type): continue
                t, ty = fresh(src, "c"), top.type.get_canonical().spelling
                a = f"{ty} {t} = {_zero(ty)};\n{ind}if ({u.text(ks[0])}) {{ {t} = {u.text(ks[1])}; }} else {{ {t} = {u.text(ks[2])}; }}\n{ind}"
            else:
                t = fresh(src, "c")
                a = f"bool {t} = {u.text(ks[0])};\n{ind}if ({t if u.op(top) == '&&' else '!' + t}) {{ {t} = {u.text(ks[1])}; }}\n{ind}"
            if any(not no_effects(z) and not all(y.referenced is not None and y.referenced.canonical.hash in u.defs for y, _ in _walk(z) if y.kind == K.CALL_EXPR)
                   for z in ks[:1]): pass
            s0 = st.extent.start.offset
            edit = (s0, top.extent.end.offset, a + src[s0:top.extent.start.offset].decode() + t); break
        if edit is None: return done
        _apply(path, src, [edit])
        if _parse(path, flags)[1]: path.write_bytes(src); return done
        done += 1
    return done


def _conjuncts(u, e):
    s = _strip(e)
    if s.kind == K.BINARY_OPERATOR and u.op(s) == "&&": return _conjuncts(u, _kids(s)[0]) + _conjuncts(u, _kids(s)[1])
    return [s]


def hoist_calls(path, flags, only=None):
    """The same calls inside a larger expression are worked out into a variable just before their
    statement (the innermost first). Not in a print chain when the call prints itself."""
    done = 0
    while done < 200:
        u = Unit(path, flags)
        if u.errs or not only and not _uses_array(u) and not re.search(rb"GrowBuf|topstack::Str\b", u.src): return done
        src, edit = u.src, None
        heavy = only(u) if only else _heavy(u)
        for f in u.fns if not only else ():
            if any(re.search(r"GrowBuf|topstack::Str\b", a.type.get_canonical().spelling) for a in f.get_arguments()) \
                    or f.result_type.get_canonical().spelling == "topstack::Str" \
                    or re.search(r"GrowBuf|topstack::Str\b", u.text(f)) and any(v.kind == K.VAR_DECL and re.search(r"GrowBuf|topstack::Str\b", v.type.get_canonical().spelling) for v, _ in _walk(f)):     # V104: or one inside
                heavy.add(f.canonical.hash)
        for c in _heavy_calls(u, heavy):
            if not _scalar(c.type) and c.type.get_canonical().spelling != "topstack::Str" or c.type.kind == TK.LVALUEREFERENCE: continue
            if c.referenced.result_type.get_canonical().kind == TK.LVALUEREFERENCE and getattr(u.parent.get(nid(c)), "kind", None) != K.UNEXPOSED_EXPR: continue     # V85: written to
            p = u.up(c)
            if p is None or p.kind == K.COMPOUND_STMT: continue
            if p.kind == K.VAR_DECL and u.parent.get(nid(p)).kind == K.DECL_STMT: continue
            if p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and u.is_stmt(p) and nid(_strip(_kids(p)[1])) == nid(c) and _strip(_kids(p)[0]).kind == K.DECL_REF_EXPR: continue
            st = u.stmt(c)
            if st is None or u.maybe(c, st): continue
            if any(y.kind == K.CALL_EXPR and nid(y) != nid(c) and y.referenced is not None and y.referenced.canonical.hash in heavy for y, _ in _walk(c)): continue
            if "<<" in u.text(_kids(st)[0] if st.kind == K.IF_STMT else st) and _needs_bool(u, u.defs[c.referenced.canonical.hash]): continue            # (V105: of an if, its test)
            t, ty, s0 = fresh(src, "v"), c.type.get_canonical().spelling, st.extent.start.offset
            edit = [(s0, s0, f"{ty} {t} = {u.text(c)};\n{_indent_at(src, s0)}"), (c.extent.start.offset, c.extent.end.offset, t)]; break
        if edit is None: return done
        _apply(path, src, edit)
        if _parse(path, flags)[1]: path.write_bytes(src); return done
        done += 1
    return done


# ---------------------------------------------------------------- index_guards
def _buf_index(u, c):
    """(base text, bound text, index node) of a[i] on a GrowBuf or a fixed local array, else None."""
    if c.kind == K.CALL_EXPR and c.spelling == "operator[]":
        a = list(c.get_arguments())
        if len(a) != 2: return None
        t = a[0].type.get_canonical().spelling
        if "topstack::GrowBuf<" not in t or "_ref" in t: return None
        b = u.text(_strip(a[0])); return b, f"{b}.size()", a[1]
    if c.kind == K.ARRAY_SUBSCRIPT_EXPR:
        b, i = _kids(c); b = _strip(b)
        t = b.type.get_canonical()
        if t.kind != TK.CONSTANTARRAY or b.kind != K.DECL_REF_EXPR: return None
        if _strip(i).kind == K.INTEGER_LITERAL: return None
        return u.text(b), str(t.element_count), i
    return None


# ---------------------------------------------------------------- named_updates
def named_updates(path, flags):
    """`a[e]++;` and `a[e] += x;` read e once; the checked code writes them out with e twice, which it
    accepts for a plain index only. An e that reads memory or divides is named first."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits, n = [], 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) or not _mine(c, path) or not u.is_stmt(c): continue
        got = _buf_index(u, _strip(_kids(c)[0]))
        if not got or not re.search(r"[\[/%]|static_cast<", re.sub(r"\.size\(\)", "", u.text(got[2]))): continue
        i = got[2]; ty = _strip(i).type.get_canonical().spelling.replace("const ", "")
        if ty not in ("int", "unsigned int", "long", "long long", "unsigned long"): ty = "int"
        v, ind = fresh(u.src, "i"), _indent_at(u.src, c.extent.start.offset)
        edits += [(c.extent.start.offset, c.extent.start.offset, f"{ty} {v} = {u.text(i)};\n{ind}"), (i.extent.start.offset, i.extent.end.offset, v)]
        n += 1
        break                                    # one at a time: fresh() looks at the text
    if not edits: return 0
    _apply(path, u.src, edits)
    if refused(path, u.src, flags, "named_updates"): return 0
    return n + named_updates(path, flags)


# ---------------------------------------------------------------- cin_elems
def cin_elems(path, flags):
    """`std::cin >> a[i];` reads into a local first: `T t = a[i]; std::cin >> t; a[i] = t;` (a
    failed read then leaves the element as it would have been left)."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "operator>>" or not _mine(c, path) or not u.is_stmt(c): continue
        a = list(c.get_arguments())
        if len(a) != 2 or re.sub(r"\s+", "", u.text(a[0])) not in ("std::cin", "cin") or not _scalar(a[1].type) or not _buf_index(u, _strip(a[1])): continue
        t, ind, x = fresh(u.src, "in"), _indent_at(u.src, c.extent.start.offset), u.text(a[1])
        edits.append((*_whole(u, c), f"{a[1].type.get_canonical().spelling} {t} = {x};\n{ind}std::cin >> {t};\n{ind}{x} = {t};"))
    if edits: _apply(path, u.src, edits)
    return len(edits)


# ---------------------------------------------------------------- the order
def install(passes):
    """Puts these passes among certify_rewrites' own."""
    def at(name): return next(i for i, p in enumerate(passes) if p[0] == name)
    passes.insert(0, ("own_macros", own_macros))
    passes.insert(at("flat_namespaces") + 1, ("write_instances", write_instances))
    passes.insert(at("write_instances") + 1, ("limit_macros", limit_macros))
    passes.insert(at("write_instances") + 1, ("inline_members", inline_members))
    passes.insert(at("split_decls"), ("split_arrays", split_arrays))
    passes.insert(at("main_args"), ("main_returns", main_returns))
    passes.insert(at("brace_ifs") + 1, ("brace_all", brace_all))
    passes.insert(at("for_pointer"), ("loops_to_while", loops_to_while))
    passes.insert(at("for_pointer"), ("inner_effects", inner_effects))
    passes.insert(at("write_instances") + 1, ("pairs", pairs))
    import string_rewrites
    i = at("array_len") + 1
    passes[i:i] = [("strs", string_rewrites.strs), ("static_locals", static_locals), ("static_globals", static_globals), ("const_refs", const_refs), ("tail_returns", tail_returns), ("std_arrays", std_arrays), ("returns_param", returns_param), ("flat_matrices", flat_matrices),
                   ("list_ranges", list_ranges), ("flat_globals", flat_globals), ("global_arrays", global_arrays), ("arrays_to_vectors", arrays_to_vectors), ("struct_uses", struct_uses), ("swaps", swaps)]
    passes.insert(at("vec_returns"), ("vec_assigns", vec_assigns)); passes.insert(at("vec_returns"), ("returned_vectors", returned_vectors))
    i = at("vec_returns") + 1
    passes[i:i] = [("open_conditions", open_conditions), ("library_ints", library_ints), ("hoist_calls", hoist_calls),
                   ("swaps", swaps), ("vectors_to_bufs", vectors_to_bufs), ("drop_less", drop_less), ("object_fields", object_fields)]
    passes.insert(at("cin_locals"), ("cin_elems", cin_elems))
    import small_rewrites as sm                                                                    # V70
    passes.insert(at("ref_ptr_params") + 1, ("ref_field_args", sm.ref_field_args))
    passes.insert(at("brace_all") + 1, ("choice_stmts", sm.choice_stmts))
    passes.insert(at("brace_all") + 1, ("plain_deletes", sm.plain_deletes))
    passes.insert(at("loop_conds"), ("cmp_loops", sm.cmp_loops))
    passes.insert(at("loop_conds"), ("else_tests", sm.else_tests))
    passes.insert(0, ("line_ends", sm.line_ends))
    passes.insert(at("flat_namespaces") + 1, ("overloads", sm.overloads))
    passes.insert(at("ref_ptr_params"), ("ptr_ptr_params", sm.ptr_ptr_params))
    import links                                                                                   # V78
    passes.insert(at("ptr_ptr_params"), ("link_pointers", links.link_pointers))
    import text_fields, struct_values
    passes[at("struct_uses"):at("struct_uses")] = [("struct_arrays", struct_values.struct_arrays), ("struct_values", struct_values.struct_values), ("const_struct_params", struct_values.const_struct_params)]
    passes[at("cout_args"):at("cout_args")] = [("range_values", text_fields.range_values), ("str_fields", text_fields.str_fields)]
    passes.insert(at("cout_args"), ("str_inits", text_fields.str_inits))
    passes.insert(at("cout_args"), ("small_steps", sm.small_steps))
    passes.insert(0, ("plain_escapes", text_fields.plain_escapes))
    passes += [("literal_defaults", text_fields.literal_defaults), ("fields_first", text_fields.fields_first)]
    passes.insert(at("rec_calls"), ("rec_ptr_params", sm.rec_ptr_params))
    passes.insert(at("ptr_ternary"), ("pointer_tests", sm.pointer_tests))
    passes.insert(at("lib_calls"), ("abs_values", sm.abs_values))
    import c_rewrites as cr_
    passes.insert(at("write_instances"), ("shadowed_globals", cr_.shadowed_globals))
    passes.insert(at("doc_comments"), ("typedef_structs", cr_.typedef_structs))
    passes.insert(at("main_split"), ("main_files", cr_.main_files))
    i = at("main_root") + 1
    passes[i:i] = [("setup_globals", cr_.setup_globals), ("main_globals", cr_.main_globals), ("scanf_blocks", cr_.scanf_blocks), ("exit_returns", cr_.exit_returns), ("struct_mallocs", cr_.struct_mallocs)]
    passes.insert(at("static_globals") + 1, ("global_inits", cr_.global_inits))
    passes.insert(at("open_conditions"), ("math_args", cr_.math_args))
    passes.insert(at("cout_args") + 1, ("file_tests", cr_.file_tests))
    passes.insert(at("cout_args") + 1, ("print_values", cr_.print_values))
    passes.insert(at("call_args"), ("null_arguments", sm.null_arguments))
    i = at("cin_locals") + 1
    passes[i:i] = [("buffer_structs", buffer_structs), ("const_structs", const_structs), ("casts", casts), ("hoist_calls", hoist_calls), ("named_updates", named_updates)]
    passes.insert(at("casts") + 1, ("sizeof_values", cr_.sizeof_values))
    passes.insert(0, ("library_names", sm.library_names))
    passes.insert(0, ("old_spellings", sm.old_spellings))                                          # V71
    passes.append(("main_code_back", sm.main_code_back))
    passes.insert(at("main_returns"), ("main_codes", sm.main_codes))
    import idioms as idm                                                                          # V74
    passes.insert(at("brace_all") + 1, ("pointer_choices", idm.pointer_choices)); passes.insert(at("brace_all") + 1, ("plain_queues", idm.plain_queues)); passes.insert(at("call_args"), ("call_fields", idm.call_fields))
    passes.insert(at("vector_bufs"), ("heap_queues", idm.heap_queues)); passes.insert(at("heap_queues"), ("queue_reads", idm.queue_reads))
    passes.insert(at("typedef_structs"), ("one_decl", cr_.one_decl))                               # V73
    passes.insert(at("one_decl"), ("split_globals", cr_.split_globals)); passes.insert(at("split_globals"), ("struct_then_vars", cr_.struct_then_vars))
    passes.insert(at("typedef_structs") + 1, ("enum_ints", cr_.enum_ints))
    passes.insert(at("one_decl"), ("unused_functions", cr_.unused_functions))
    passes.insert(at("post_inc"), ("inner_assigns", cr_.inner_assigns)); passes.insert(at("limit_macros"), ("named_numbers", cr_.named_numbers))
    passes.insert(at("main_globals") + 1, ("root_floats", cr_.root_floats))
    passes.insert(at("typedef_structs") + 1, ("malloc_sizes", cr_.malloc_sizes))
    passes.insert(at("typedef_structs") + 1, ("out_params", cr_.out_params))
    passes.insert(at("typedef_structs") + 1, ("plain_typedefs", cr_.plain_typedefs))
    passes.insert(at("enum_ints") + 1, ("zero_pointers", cr_.zero_pointers))
    passes.insert(at("switch") + 1, ("end_returns", cr_.end_returns))
    passes.insert(at("split_decls") + 1, ("plain_blocks", cr_.plain_blocks))
    passes.insert(at("plain_blocks") + 1, ("local_fields", cr_.local_fields))
    i = at("static_locals") + 1
    passes[i:i] = [("byte_vars", cr_.byte_vars), ("shift_counts", cr_.shift_counts), ("bool_ints", cr_.bool_ints)]
    passes.insert(at("init_scalars") + 1, ("sink_decls", cr_.sink_decls))
    passes.insert(at("rec_calls"), ("rec_loops", cr_.rec_loops))
    passes.insert(at("pointer_tests") + 1, ("cond_calls", cr_.cond_calls))
    import vector_flow as vf, class_forms as cf, everyday as ev, owners as ow, pointer_elements as pe, ordered as od, rows as rw                                   # V75
    passes.insert(at("unused_functions") + 1, ("unused_methods", cf.unused_methods))
    passes.insert(at("class_ctors") + 1, ("one_constructor", cf.one_constructor))
    passes.insert(at("choice_stmts") + 1, ("text_choices", ev.text_choices)); passes.insert(at("text_choices") + 1, ("text_values", ev.text_values)); passes.insert(at("text_values") + 1, ("index_calls", ev.index_calls))
    i = at("write_instances") + 1
    passes.insert(at("brace_all") + 1, ("string_streams", ev.string_streams)); passes.insert(at("brace_all") + 1, ("printf_strings", ev.printf_strings))
    passes[i:i] = [("owner_refs", ow.owner_refs), ("lists_as_vectors", ev.lists_as_vectors), ("ordered", od.ordered), ("put_runs", od.put_runs), ("element_loops", ev.element_loops), ("iterators", ev.iterators), ("const_vectors", ev.const_vectors),
                   ("vector_values", vf.vector_values), ("vector_results", vf.vector_results), ("vector_tests", vf.vector_tests), ("vector_copies", vf.vector_copies), ("pointer_tables", pe.pointer_tables)]
    passes.insert(at("struct_uses"), ("pointer_elements", pe.pointer_elements))
    import accessors as acc
    passes.insert(at("casts") + 1, ("named_places", acc.named_places))
    passes.insert(at("struct_uses"), ("range_refs", acc.range_refs))                               # V85
    passes.insert(at("anon_objects"), ("plain_class_names", cf.plain_class_names)); passes.insert(at("anon_objects"), ("plain_methods", cf.plain_methods))
    passes.insert(at("vectors_to_bufs") + 1, ("small_tables_back", pe.small_tables_back)); passes.insert(at("size_loops"), ("called_ranges", ev.called_ranges)); passes.insert(at("flat_matrices") + 1, ("row_vectors", rw.row_vectors)); passes.insert(at("row_vectors") + 1, ("index_calls", ev.index_calls)); passes.insert(at("row_vectors") + 1, ("vector_copies", vf.vector_copies)); passes.insert(at("size_loops"), ("pushed_text", ev.pushed_text))
    passes.insert(at("null_flip"), ("same_casts", cr_.same_casts))
    import accessors                                                                                # V85
    passes.insert(at("flat_namespaces"), ("early_braces", accessors.early_braces)); passes.insert(at("flat_namespaces"), ("one_per_line", accessors.one_per_line)); passes.insert(at("one_per_line") + 1, ("accessors", accessors.accessors)); passes.insert(at("one_per_line") + 1, ("vector_members", accessors.vector_members))
    import plain_forms as pf
    i = at("accessors") + 1
    passes[i:i] = [("matrix_fields", pf.matrix_fields), ("vla_rows", pf.vla_rows), ("choice_calls", pf.choice_calls), ("self_returns", pf.self_returns), ("square_tests", pf.square_tests), ("read_fields", pf.read_fields), ("written_types", pf.written_types), ("idle_stream_ops", pf.idle_stream_ops), ("row_arguments", pf.row_arguments), ("erase_remove", pf.erase_remove), ("iterator_sizes", pf.iterator_sizes), ("stream_ops", pf.stream_ops), ("operator_names", pf.operator_names), ("optionals", pf.optionals), ("part_copies", pf.part_copies), ("const_tables", pf.const_tables), ("text_ref_fields", pf.text_ref_fields), ("element_names", pf.element_names), ("char_tests", pf.char_tests), ("named_objects", pf.named_objects), ("counted_places", pf.counted_places), ("else_calls", pf.else_calls), ("emplaces", pf.emplaces), ("found_entries", pf.found_entries), ("free_less", pf.free_less), ("row_bindings", pf.row_bindings), ("choice_assigns", pf.choice_assigns)]
    passes.insert(at("vectors_to_bufs"), ("const_methods", pf.const_methods))
    passes.insert(at("casts"), ("counted_places_of_arrays", pf.counted_places_of_arrays)); passes.insert(at("casts") + 1, ("open_fors", pf.open_fors)); passes.insert(at("casts"), ("mixed_updates", pf.mixed_updates)); passes.insert(at("casts") + 1, ("pointer_calls", pf.pointer_calls)); passes.insert(at("casts") + 1, ("object_results", pf.object_results)); passes.insert(at("casts") + 1, ("ctor_lists", pf.ctor_lists)); passes.insert(at("casts") + 1, ("text_tests", pf.text_tests)); passes.insert(at("casts") + 1, ("text_rows", pf.text_rows)); passes.insert(at("casts") + 1, ("same_texts", pf.same_texts)); passes.insert(at("casts") + 1, ("idle_params", pf.idle_params)); passes.insert(at("casts") + 1, ("split_objects", pf.split_objects))
    import adaptors
    passes.insert(at("lists_as_vectors"), ("adaptors", adaptors.adaptors))
    import constants
    passes[0:0] = [("ref_ranges", ref_ranges), ("split_fields", split_fields), ("digit_marks", constants.digit_marks), ("constant_globals", constant_globals), ("const_globals", constants.const_globals), ("nested_structs", text_fields.nested_structs)]
    import sorts
    import algos, links_rows, string_forms
    passes.insert(at("const_globals") + 1 if any(p[0] == "const_globals" for p in passes) else 0, ("string_forms", string_forms.string_forms))
    passes[at("adaptors") + 1:at("adaptors") + 1] = [("pairs", pairs), ("recursive_results", pf.recursive_results), ("recursive_locals", pf.recursive_locals), ("sorts", sorts.sorts), ("algos", algos.algos), ("link_rows", links_rows.link_rows)]
    import objects
    i = at("inline_members") + 1
    passes[i:i] = [("lone_virtuals", objects.lone_virtuals), ("static_members", objects.static_members), ("plain_objects", objects.plain_objects), ("element_refs", objects.element_refs)]
    import links
    passes.insert(at("ptr_ptr_params"), ("valued_ref_params", links.valued_ref_params))
    import everyday2 as e2
    passes[0:0] = [(f.__name__, f) for f in (e2.remade_params, e2.uncaught, e2.shown_ranges, e2.assign_ifs, e2.inner_using, e2.tagged_aliases, e2.using_names, e2.plain_parens, e2.star_index, e2.new_vectors, e2.list_vectors)]
    passes[0:0] = [("sizeof_types", pf.sizeof_types), ("zeroed_mallocs", pf.zeroed_mallocs), ("counted_ones", pf.counted_ones), ("default_args", pf.default_args), ("early_templates", pf.early_templates)]             # V86
    import c_strings
    passes[6:6] = [("letter_math", c_strings.letter_math), ("c_strings", c_strings.c_strings)]
    import kid_tables
    passes[6:6] = [("kid_tables", kid_tables.kid_tables)]
    passes.insert(at("hoist_calls"), ("hoist_gets", kid_tables.hoist_gets))
    import numbers_in_text as nt
    passes.insert(at("string_forms"), ("text_numbers", nt.text_numbers))
    passes.insert(at("brace_all") + 1, ("string_choices", nt.string_choices))
    import c_forms
    passes[0:0] = [("scalar_aliases", c_forms.scalar_aliases), ("named_inits", c_forms.named_inits), ("out_arrays", c_forms.out_arrays)]
    passes.insert(at("owner_refs"), ("split_decls", cr.split_decls))
    passes.insert(at("owner_refs"), ("struct_matrices", c_forms.struct_matrices))
    passes.insert(at("owner_refs"), ("struct_buffers", c_forms.struct_buffers))
    passes.insert(at("struct_buffers"), ("owner_refs", ow.owner_refs))             # before it too: a `malloc` tested for null is easier to read than a vector
    passes.insert(at("ptr_ptr_params"), ("read_heads", c_forms.read_heads))
    passes.insert(at("struct_buffers") + 2, ("split_objects", c_forms.split_objects))
    passes.insert(at("strs"), ("brace_strings", e2.brace_strings))
    passes.insert(at("strs"), ("field_deletes", e2.field_deletes))
    import string_ops
    passes.insert(at("text_numbers"), ("string_iterators", string_ops.string_iterators))
    passes.insert(at("text_numbers"), ("string_ops", string_ops.string_ops))
    passes.insert(at("text_numbers"), ("read_chars", string_ops.read_chars))
    passes.insert(at("static_locals"), ("returned_texts", string_ops.returned_texts))
    import cells, common_forms as cof                                                               # V95
    passes.insert(at("lone_virtuals"), ("direct_ctors", cof.direct_ctors))
    passes[0:0] = [(f.__name__, f) for f in (cof.whole_floats, cof.float_points, cof.paren_lists, cof.std_names, cof.listed_loops, cof.named_lists, cof.made_texts, cof.number_params, cof.literal_names, cof.text_params, cof.shared_arrays, cof.inline_words, cof.range_names, cof.range_puts, cof.uniques, cof.padded_texts, cof.vector_orders, cof.min_lists, cof.vector_ptr_params, cof.permutations, cof.compares, cof.finds, cof.reversed_results, cof.const_fields, cof.value_results, cof.bool_tests, cof.moves, cof.number_locals, cof.array_sizes, cof.const_texts, cof.passed_texts, cof.struct_tables, cof.array_ranges, cof.choice_places, cof.best_elements, cof.lent_letters, cof.reverse_loops, cof.copied_params, cof.range_tests, cof.template_methods, cof.default_members, cof.same_named_templates, cof.printed_templates)]
    passes.insert(at("flat_namespaces") + 1, ("function_params", cof.function_params)); passes.insert(at("strs"), ("letter_steps", cof.letter_steps)); passes.insert(at("strs"), ("float_tests", cof.float_tests)); passes.insert(at("strs"), ("lent_letters", cof.lent_letters)); passes.insert(at("strs"), ("plain_tables", cof.plain_tables)); passes.append(("math_steps", cof.math_steps)); i = at("write_instances") + 1
    passes[i:i] = [(f.__name__, f) for f in (cof.string_names, cof.std_names, cof.made_texts, cof.number_params, cof.range_names, cof.uniques, cof.range_puts, cof.permutations, cof.compares, cof.finds, cof.padded_texts, cof.vector_orders, cof.best_elements, cof.reversed_results, cof.bool_tests, cof.default_members, cof.popped_values, cof.value_results, cof.vector_ptr_params, cof.copied_params, cof.range_tests)]      # what a template's text held
    passes.insert(at("vectors_to_bufs"), ("range_puts", cof.range_puts)); passes.insert(at("vectors_to_bufs"), ("moved_elements", cof.moved_elements))
    i = at("assert") + 1; passes[i:i] = [("range_names", cof.range_names), ("min_lists", cof.min_lists), ("permutations", cof.permutations), ("compares", cof.compares), ("finds", cof.finds), ("bool_tests", cof.bool_tests)]      # what stood in an assert
    passes.insert(at("ref_field_args") + 1, ("pointer_cells", cells.pointer_cells)); passes.insert(at("valued_ref_params"), ("recursive_cells", cells.recursive_cells))
    passes.insert(at("lists_as_vectors") + 1, ("passed_texts", cof.passed_texts))                       # what was a deque
    passes.insert(at("chain_reads"), ("global_cell", cells.global_cell)); passes.append(("letter_steps", cof.letter_steps)); passes.insert(at("early_braces"), ("default_copies", cof.default_copies)); passes.append(("library_tests", cof.library_tests)); passes.append(("double_nots", cof.double_nots))
    import container_forms as cf                                                                    # V100
    for n in ("vectors_to_bufs", "strs"): passes[at(n):at(n)] = [(f.__name__, f) for f in (cf.value_vectors if n == "vectors_to_bufs" else cf.early_value_vectors, cf.char_loops, cf.container_forms, algos.algos)]
    passes.insert(at("plain_methods"), ("named_temps", cf.named_temps)); passes.insert(at("plain_objects"), ("const_objects", cf.const_objects)); passes.insert(at("plain_objects"), ("named_temps", cf.named_temps)); passes.insert(at("vectors_to_bufs") + 1, ("named_temps", cf.named_temps)); passes.insert(at("vectors_to_bufs") + 1, ("number_refs", cf.number_refs)); passes.insert(at("qualify_std") + 1, ("gcds", cf.gcds)); passes[0:0] = [("vector_names", cf.vector_names), ("plain_results", cf.plain_results), ("split_prints", cf.split_prints)]
    # V97: these change every container of their kind or none; where that fails, each linked group on its own (flow.py)
    import flow
    maps = ("unordered_map", "unordered_set", "map", "set")
    nested = r"\s*<\s*(?:std\s*::\s*)?vector\s*<", r"std::vector<std::vector<"
    for n, kinds, look, of in (("ordered", maps, r"\s*<", None), ("map_bufs", maps, r"\s*<", None), ("lists_as_vectors", ("list", "deque"), r"\s*<", None), ("row_vectors", ("vector",), *nested)):
        passes[at(n)] = (n, flow.by_group(dict(passes)[n], kinds, look, of))
    import small_spellings as sp                                                                   # V101
    passes.insert(at("casts"), ("bool_numbers", sp.bool_numbers)); passes.insert(at("casts"), ("idle_statements", sp.idle_statements)); passes.insert(at("brace_all") + 1, ("idle_statements", sp.idle_statements))
    passes.insert(at("init_scalars"), ("plain_makes", sp.plain_makes)); passes[0:0] = [("word_operators", sp.word_operators), ("brace_numbers", sp.brace_numbers), ("runtime_functions", sp.runtime_functions)]
    import common_uses as cu                                                                       # V102
    passes[0:0] = [("aliased_structs", cu.aliased_structs), ("named_lambdas", cu.named_lambdas), ("const_letters", cu.const_letters), ("case_tables", cu.case_tables), ("filled_structs", cu.filled_structs), ("friend_functions", cu.friend_functions), ("static_methods", cu.static_methods), ("chained_places", cu.chained_places), ("copied_ranges", cu.copied_ranges), ("choice_returns", cu.choice_returns), ("read_ranges", cu.read_ranges), ("braced_rows", cu.braced_rows), ("bits_text", cu.bits_text), ("bitsets", cu.bitsets), ("first_tables", cu.first_tables)]
    i = at("write_instances") + 1; passes[i:i] = [("friend_functions", cu.friend_functions), ("static_methods", cu.static_methods), ("nested_structs", text_fields.nested_structs), ("choice_returns", cu.choice_returns), ("read_ranges", cu.read_ranges)]
    passes.insert(at("unique_locals"), ("letters_first", cu.letters_first)); passes.insert(at("plain_objects") + 1, ("default_args", pf.default_args)); passes.insert(at("unique_locals"), ("named_elements", cu.named_elements))
    passes.insert(at("inline_members"), ("algos", algos.algos)); passes.insert(at("inline_members"), ("sorts", sorts.sorts))        # again: what a map's entries became
    passes.insert(at("strs"), ("string_ops", string_ops.string_ops)); passes.append(("const_letters", cu.const_letters))      # again: what a template or an inlined call held
    import matrices
    passes[at("flat_matrices")] = ("flat_matrices", matrices.matrix_uses(dict(passes)["flat_matrices"]))
    import conditions as clf
    passes.insert(at("early_braces"), ("if_decls", clf.if_decls)); passes.insert(at("early_braces"), ("bounds_split", clf.bounds_split)); passes.append(("unused_names", clf.unused_names)); passes.insert(at("cin_elems"), ("cin_reads", clf.cin_reads)); passes.append(("cin_reads", clf.cin_reads))
    import common_texts as ct
    passes.insert(at("aliased_structs"), ("tidy_parens", ct.tidy_parens)); i = at("write_instances") + 1; passes[i:i] = [("pointer_params", ct.pointer_params), ("letter_calls", ct.letter_calls), ("literal_results", ct.literal_results), ("fixed_streams", ct.fixed_streams)]; passes.insert(at("strs"), ("text_copies", ct.text_copies)); passes.insert(at("strs"), ("new_texts", ct.new_texts))
    import nested_values as nv
    passes.insert(at("const_struct_params") + 1, ("recursive_structs", nv.recursive_structs))
    passes.insert(at("strs"), ("flat_fields", nv.flat_fields)); passes.insert(at("write_instances") + 1, ("tuples", nv.tuples)); passes.insert(at("tuples") + 1, ("loop_bindings", nv.loop_bindings)); passes.insert(at("strs"), ("loop_bindings", nv.loop_bindings))
    import value_objects as vo
    passes.insert(at("write_instances") + 1, ("star_params", vo.star_params))
    passes.insert(at("write_instances") + 1, ("container_bases", vo.container_bases)); passes.insert(at("operator_names") + 1, ("operator_methods", vo.operator_methods)); passes.insert(at("operator_methods") + 1, ("this_returns", vo.this_returns)); passes.insert(at("anon_objects"), ("idle_classes", vo.idle_classes))
    i = at("vectors_to_bufs"); passes[i:i] = [("given_defaults", vo.given_defaults), ("object_params", vo.object_params), ("object_calls", vo.object_calls), ("one_constructor", dict(passes)["one_constructor"]), ("object_copies", vo.object_copies), ("object_results", vo.object_results), ("object_copies", vo.object_copies), ("objects_twice", vo.objects_twice), ("one_constructor", dict(passes)["one_constructor"])]
    passes.insert(at("write_instances") + 1, ("vector_members", acc.vector_members)); passes.insert(at("vectors_to_bufs"), ("element_copies", cu.element_copies)); passes.insert(at("vectors_to_bufs") + 1, ("passed_twice", cu.passed_twice))
    import lambdas as lm
    i = at("named_lambdas") + 1; passes[i:i] = [("lifted_lambdas", lm.lifted_lambdas), ("named_lambdas", dict(passes)["named_lambdas"])]
    # ---- V104
    import lambdas as lm, pool_forms as po, stretches as sc, file_reads as fr
    i = at("named_lambdas"); passes[i:i + 1] = [("local_structs", po.local_structs), ("array_tables", po.array_tables), ("read_only", po.read_only), ("plain_numbers", po.plain_numbers), ("tuple_compares", po.tuple_compares), ("listed_rows", po.listed_rows), ("vector_swaps", po.vector_swaps), ("named_tables", po.named_tables), ("named_lambdas", cu.named_lambdas),
                                               ("lifted_lambdas", lm.lifted_lambdas), ("long_lambdas", po.long_lambdas), ("unused_templates", po.unused_templates), ("named_lambdas", cu.named_lambdas)]
    passes.insert(at("one_per_line") + 1, ("read_all", po.read_all))
    passes.insert(at("write_instances") + 1, ("ref_ranges", ref_ranges)); passes.insert(at("write_instances") + 1, ("local_aliases", po.local_aliases)); passes.insert(at("write_instances") + 1, ("call_operators", po.call_operators)); passes.insert(at("write_instances") + 1, ("named_ranges", po.named_ranges))
    passes.insert(at("ordered") if any(q[0] == "ordered" for q in passes) else at("casts"), ("key_casts", po.key_casts)); passes.insert(at("write_instances"), ("array_ranges", po.array_ranges)); passes.insert(at("casts"), ("char_choices", po.char_choices)); passes.insert(at("casts"), ("struct_assigns", po.struct_assigns)); passes.insert(at("casts"), ("unnamed_params", po.unnamed_params))
    passes.insert(at("ordered"), ("global_params", po.global_params)); passes.insert(at("ordered"), ("global_fills", po.global_fills)); passes.insert(at("write_instances") + 1, ("whole_params", po.whole_params)); passes.insert(at("write_instances") + 1, ("one_letters", po.one_letters)); passes.insert(at("write_instances") + 1, ("pair_gets", po.pair_gets)); passes.insert(at("write_instances") + 1, ("list_params", po.list_params)); passes.insert(at("write_instances") + 1, ("append_returns", po.append_returns)); passes.insert(at("write_instances") + 1, ("place_params", po.place_params)); passes.insert(at("write_instances") + 1, ("type_names", po.type_names))
    import aliases
    passes[0:0] = [("alias_copies", aliases.alias_copies)]
    passes.insert(at("write_instances") + 1, ("accessors", accessors.accessors))                  # again: a class template's are plain now
    passes.insert(at("plain_objects"), ("ctor_defaults", po.ctor_defaults))
    import text_readers as tr
    i = at("strs"); passes[i:i] = [("text_readers", tr.text_readers), ("file_reads", fr.file_reads), ("text_tables", po.text_tables), ("text_searches", po.text_searches), ("named_literals", po.named_literals)]
    passes += [("text_elements", po.text_elements), ("element_asks", po.element_asks), ("shown_numbers", ev.shown_numbers)]
    import row_tables as rt
    i = at("row_vectors") + 1; passes[i:i] = [("row_tables", rt.row_tables), ("text_tables", po.text_tables), ("strs", string_rewrites.strs)];        # (strs again: what a table of texts held back)
    passes.insert(at("struct_uses"), ("element_sets", po.element_sets))
    k = max(i for i, p in enumerate(passes) if p[0] == "pairs"); passes.insert(k + 1, ("paren_lists", cof.paren_lists)); passes.insert(at("pairs"), ("pair_compares", po.pair_compares))
    for n in ("iterators", "vectors_to_bufs"): passes[at(n):at(n)] = [("output_params", po.output_params), ("stepped_finds", po.stepped_finds), ("erase_steps", po.erase_steps), ("stretches", sc.stretches)] + ([("iterators", ev.iterators)] if n == "vectors_to_bufs" else [])
    passes.insert(at("vector_values"), ("plus_signs", sc.plus_signs)); passes.insert(at("ordered"), ("returned_sets", sc.returned_sets))
    import last_forms as lf, value_arrays as va                                                    # V105
    passes.insert(at("write_instances") + 1, ("value_arrays", va.value_arrays)); passes.insert(at("write_instances"), ("value_arrays", va.value_arrays))
    passes += [("static_constants", static_constants), ("paren_texts", paren_texts), ("bool_numbers", bool_numbers), ("octal_letters", octal_letters)]
    passes.insert(at("static"), ("whole_args", whole_args))
    passes.insert(at("early_braces"), ("returned_choices", lf.returned_choices))
    passes.insert(at("inline_members") + 1, ("static_methods", cu.static_methods))
    import plain_decls
    passes[0:0] = [("auto_makes", plain_decls.auto_makes), ("element_pointers", plain_decls.element_pointers)]
    import bit_calls
    passes.append(("bit_calls", bit_calls.bit_calls))
    passes += [(f.__name__, f) for f in lf.RULES]
    import text_arrays as ta
    passes.insert(at("named_ranges"), ("digit_ranges", po.digit_ranges))
    passes.insert(at("write_instances") + 1, ("letter_assigns", po.letter_assigns)); i = at("struct_tables"); passes[i:i] = [("array_counts", ta.array_counts), ("letter_tables", ta.letter_tables), ("table_results", ta.table_results)]
    passes += [("whole_args", whole_args), ("library_ints", library_ints), ("math_steps", cof.math_steps)]                                     # again: what a constructor became
    return passes

"""V104: a lambda that is handed to one of the program's own functions, or that calls itself, is an ordinary function. What it catches is handed along.

    double c = 2;  integrate([c](double x) { return c * x; }, 0, 1);         static double topstack_fn1(double x, double c) { return c * x; }
    double integrate(std::function<double(double)> f, double a, double b)    static double integrate_1(double a, double b, double topstack_c) { .. topstack_fn1(a, topstack_c) .. }
    template <class F> int twice(F f, int x) { return f(f(x)); }             the same: a copy of `twice` for each lambda
    std::function<int(int)> fib = [&](int n) { .. fib(n - 1) .. memo[n] ..}; static int topstack_fn2(int n, std::vector<int>& memo) { .. topstack_fn2(n - 1, memo) .. }

Not when the lambda is kept, returned, given to the library, or catches `this`. What does not compile afterwards is undone."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip, _indent_at
from array_rewrites import Unit, _whole, fresh, refused, FUNC, nid
import vector_flow as vf

TK = cl.TypeKind


def _blank(t): return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\])\'', lambda m: re.sub(r"[^\n]", " ", m[0]), t, flags=re.S)


def _close(t, o):
    """The offset of the bracket that closes t[o]."""
    d = 0
    for i in range(o, len(t)):
        if t[i] in "([{": d += 1
        elif t[i] in ")]}":
            d -= 1
            if d == 0: return i
    return -1


def _split(t):
    """t at its outer commas."""
    out, d, a = [], 0, 0; b = _blank(t)
    for i, ch in enumerate(b):
        if ch in "([{": d += 1
        elif ch in ")]}": d -= 1
        elif ch == "<" and re.search(r"[\w]\s*$", b[:i]) and re.match(r"<[\w:\s*&,<>()]*>", b[i:]): d += 1
        elif ch == ">" and d and b[i - 1:i] != "-" and b[:i].count("<") > b[:i].count(">"): d -= 1
        elif ch == "," and d == 0: out.append(t[a:i]); a = i + 1
    if t[a:].strip(): out.append(t[a:])
    return [x.strip() for x in out]


def _type_text(d):
    """The type of a variable as C++ text without its reference, or None."""
    t = d.type
    if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): t = t.get_pointee()
    s = t.spelling.replace("(anonymous namespace)::", "")
    if re.search(r"\bauto\b|lambda|\[", s):
        c = t.get_canonical(); w = c.spelling
        if vf._is_vec(c): s = vf._elem_text(c); s = f"std::vector<{s}>" if s else None
        elif re.match(r"(?:const )?std::basic_string<char", w): s = "std::string"
        elif re.search(r"[<(\[]|lambda", w): return None
        else: s = w.replace("(anonymous namespace)::", "")
    if s is None: return None
    s = re.sub(r"^const ", "", s); return re.sub(r"(?<![\w:])(vector|string|map|set|unordered_map|unordered_set|pair|deque|list)\b(?=\s*<|\s*$|[>,&\s])", r"std::\1", s) if "std::" not in s else s


class Lifted:
    """The lambda f of the file as a function: .text(name), and .caught: [(its name, how it is a parameter)]."""
    def __init__(self, u, f):
        self.ok = False; t = u.text(f); b = _blank(t)
        e = _close(b, 0)
        if e < 0: return
        head = b[1:e].strip(); o = re.compile(r"\s*\(").match(b, e + 1)
        if o: p1 = _close(b, o.end() - 1); ps = t[o.end():p1]; k = p1 + 1
        else: ps, k = "", e + 1
        m = re.compile(r"\s*(mutable\b)?\s*(?:noexcept\b)?\s*(?:->\s*([^{]+?))?\s*\{").match(b, k)
        if not m or m[1] or "=" in re.sub(r"^\s*=\s*(?=,|$)", "", head) or "this" in head or re.search(r"\bauto\b|\.\.\.", ps): return
        self.params, self.body = ps.strip(), t[m.end() - 1:]
        if any("=" in p for p in _split(self.params)): return
        ret = t[m.start(2):m.end(2)].strip() if m[2] else None
        lo, hi = f.extent.start.offset, f.extent.end.offset; caught, inner = {}, []
        for x, p in _walk(f):
            if x.kind == K.CXX_THIS_EXPR or x.kind == K.LAMBDA_EXPR and x.hash != f.hash and x.extent.start.offset > lo: self.nested = True; return
            if x.kind == K.MEMBER_REF_EXPR and not _kids(x): return                 # a member of the object the lambda was made in
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and not lo <= x.referenced.location.offset < hi:
                d = x.referenced
                if d.semantic_parent is not None and d.semantic_parent.kind in FUNC + (K.FUNCTION_TEMPLATE,) and d.storage_class != cl.StorageClass.STATIC: caught.setdefault(d.spelling, d)
            if ret is None and x.kind == K.RETURN_STMT:
                if not _kids(x): ret = "void"
                else:
                    r = _kids(x)[0].type.get_canonical(); s = r.spelling.replace("(anonymous namespace)::", "")
                    s = "std::string" if s.startswith(("std::basic_string<char", "const std::basic_string<char")) else f"std::vector<{vf._elem_text(r)}>" if vf._is_vec(r) else s
                    if r.kind == TK.DEPENDENT or re.search(r"lambda|\(|dependent", s) or "<" in s and not s.startswith("std::vector<"): return
                    ret = re.sub(r"^const ", "", s)
        self.ret = ret or "void"; self.caught, self.by_value, self.decls = [], [], {}
        for n, d in caught.items():
            T = _type_text(d); listed = re.search(rf"&\s*{n}\b", head) is not None; named = re.search(rf"(?<![&\w])\s*{n}\b", head) is not None and not listed
            ref = listed or not named and head.startswith("&")
            if T is None or "std::function" in T or "lambda" in d.type.get_canonical().spelling: self.fns = True; return
            if d.type.get_canonical().kind == TK.CONSTANTARRAY: return
            small = d.type.get_canonical().kind in (TK.INT, TK.DOUBLE, TK.CHAR_S, TK.BOOL, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.FLOAT, TK.POINTER)
            const = d.type.is_const_qualified() or d.type.kind == TK.LVALUEREFERENCE and d.type.get_pointee().is_const_qualified()
            wr = ref and not const and _changes(f, n, u)
            self.caught.append((n, f"{T}& " if wr or ref and not small and not const else f"{T} " if small else f"const {T}& ")); self.decls[n] = d
            if not ref: self.by_value.append(n)
        self.ok = True

    def text(self, name, self_name=None):
        body = self.body
        if self_name: body = _calls_with(body, self_name, name, [n for n, _ in self.caught])
        ps = ", ".join(([self.params] if self.params else []) + [T + n for n, T in self.caught])
        return f"static {self.ret} {name}({ps}) {body}"


def _changes(f, n, u):
    """May the lambda f change the variable n?"""
    for x, p in _walk(f):
        if x.kind not in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR, K.CALL_EXPR): continue
        t = u.text(x)
        if x.kind == K.UNARY_OPERATOR and re.search(rf"(?:\+\+|--|&)\s*{n}\b|\b{n}\s*(?:\+\+|--)", t): return True
        if x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and re.match(rf"\s*{n}\b", t): return True
        if x.kind == K.BINARY_OPERATOR and u.op(x) == "=" and re.match(rf"\s*{n}\b", t): return True
        if x.kind == K.CALL_EXPR and any(re.fullmatch(rf"\s*{n}\s*", u.text(a)) and i < len(ps) and ps[i].type.kind == TK.LVALUEREFERENCE and not ps[i].type.get_pointee().is_const_qualified()
                                         for ps in [list(x.referenced.get_arguments()) if x.referenced is not None else []] for i, a in enumerate(x.get_arguments())): return True
        if x.kind == K.CALL_EXPR and re.match(rf"\s*{n}\b\s*(?:>>|[-+*/%&|^]?=[^=])|.*>>\s*{n}\b", t, re.S): return True
    return False


def _calls_with(t, old, new, extra, wrap=None):
    """t with `old(args)` as `new(args, extra..)`; None when old is used in another way."""
    b = _blank(t); out, at = [], 0
    for m in re.finditer(rf"(?<![\w.>])(?:\(\s*\*\s*{old}\s*\)|{old}\b)", b):
        if m.start() < at: continue
        o = re.compile(r"\s*\(").match(b, m.end())
        if not o and not extra and re.match(r"\s*[,)]", b[m.end():]) and re.search(r"[(,]\s*$", b[:m.start()]): out.append(t[at:m.start()] + new); at = m.end(); continue      # handed on: it is a function's name now
        if not o and wrap and re.match(r"\s*[,)]", b[m.end():]) and re.search(r"[(,]\s*$", b[:m.start()]): out.append(t[at:m.start()] + wrap); at = m.end(); continue      # handed on with what it catches: a lambda again, for the next round
        if not o: return None
        e = _close(b, o.end() - 1); inner = _calls_with(t[o.end():e], old, new, extra, wrap)
        if inner is None: return None
        out.append(t[at:m.start()] + f"{new}({', '.join(([inner] if inner.strip() else []) + extra)})"); at = e + 1
    return "".join(out) + t[at:]


def _taker(u, h, k):
    """The parameter k of h takes any function: (its name, the template parameter that is only its type or None)."""
    ps = [p for p in _kids(h) if p.kind == K.PARM_DECL]
    if k >= len(ps) or not ps[k].spelling: return None
    t = u.text(ps[k]); s = ps[k].type.get_canonical().spelling
    if h.kind == K.FUNCTION_DECL: return (ps[k].spelling, None) if re.match(r"(?:const )?std::function<", s) or ps[k].type.get_canonical().kind == TK.POINTER and ps[k].type.get_canonical().get_pointee().kind == TK.FUNCTIONPROTO else None
    m = re.fullmatch(rf"(?:const\s+)?(\w+)\s*(?:const\s*)?&?&?\s*{ps[k].spelling}", t)
    fs = [x.spelling for x in _kids(h) if x.kind == K.TEMPLATE_TYPE_PARAMETER]
    if m and m[1] in fs and len(re.findall(rf"\b{m[1]}\b", re.sub(rf"std::forward\s*<\s*{m[1]}\s*>", "", _blank(u.text(h))))) == 2: return ps[k].spelling, m[1]
    return (ps[k].spelling, None) if re.match(r"(?:const )?std::function<", ps[k].type.spelling) else None


def _copy(u, h, k, taker, new, fn, caught, params="", full=False):
    """h as a function called new, whose parameter k is the function fn. full: its one call gives every argument, so default values can go."""
    q, F = taker; t = u.text(h); a0 = h.extent.start.offset; ps = [p for p in _kids(h) if p.kind == K.PARM_DECL]
    body = next((x for x in _kids(h) if x.kind == K.COMPOUND_STMT), None)
    if body is None: return None
    b0 = body.extent.start.offset - a0; head, inner = t[:b0], t[b0:]
    if F: inner = re.sub(rf"std::forward\s*<\s*{F}\s*>\s*\(\s*{q}\s*\)", q, inner)
    names = {n: "topstack_with_" + n.lstrip("_") for n, _ in caught}
    # its calls of itself hand the function on
    own = re.compile(rf"(?<![\w.>]){h.spelling}\s*\("); b, at, out = _blank(inner), 0, []
    for m in own.finditer(b):
        e = _close(b, m.end() - 1); z = _split(inner[m.end():e])
        if m.start() < at or len(z) != len(ps) or z[k] != q: return None
        out.append(inner[at:m.start()] + f"{new}(" + ", ".join(z[:k] + z[k + 1:] + list(names.values())) + ")"); at = e + 1
    given = [re.search(r"(\w+)\s*$", z) for z in _split(params)]; wrap = None
    if caught and all(given): wrap = f"[&]({params}) {{ return {fn}({', '.join([z[1] for z in given] + list(names.values()))}); }}"
    inner = _calls_with("".join(out) + inner[at:], q, fn, list(names.values()), wrap)
    value = lambda p: re.sub(r"\s*=.*", "", u.text(p), flags=re.S) if full else u.text(p)
    if inner is None or "=" in "".join(value(p) for p in ps) and (caught or "=" in u.text(ps[k])): return None
    first, last = ps[0].extent.start.offset - a0, ps[-1].extent.end.offset - a0
    head = head[:first] + ", ".join([value(p) for i, p in enumerate(ps) if i != k] + [T + names[n] for n, T in caught]) + head[last:]
    head = re.sub(rf"\b{h.spelling}(?=\s*\()", new, head, count=1)
    if F:
        m = re.match(r"template\s*<", head); e = head.index(">"); z = [x for x in _split(head[m.end():e]) if not re.fullmatch(rf"(?:typename|class)\s+{F}", x)]
        head = (f"template <{', '.join(z)}>" if z else "") + head[e + 1:]
    return (head.strip() + " " + inner).strip()


def _top(u, c):
    """The declaration of the file that c is in."""
    x = c
    while True:
        p = u.parent.get(nid(x))
        if p is None or p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE): return x
        x = p


def _lambda_of(u, e):
    """The lambda that the argument e is, or that the variable it names was given (and never changed)."""
    e = _strip(e)
    while e.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
    if e.kind == K.LAMBDA_EXPR: return e, None
    d = e.referenced if e.kind == K.DECL_REF_EXPR else None
    if d is None or d.kind != K.VAR_DECL or u.fn(d) is None or d.type.kind == TK.LVALUEREFERENCE: return None, None
    i = next((x for x, _ in _walk(d) if x.kind == K.LAMBDA_EXPR), None)
    if i is None or not re.fullmatch(r"(?:const\s+)?(?:auto|std::function\s*<.*>)\s*(?:const\s*)?&?&?\s*" + d.spelling + r"\s*(?:=\s*|\{\s*)\[.*\}\s*\}?", u.text(d), re.S): return None, None
    return i, d


class Named:
    """A function of the program that is handed on: like a lifted lambda that catches nothing."""
    ok, caught, by_value = True, [], []

    def __init__(self, d): self.name = d.spelling


def _function_of(u, e):
    e = _strip(e)
    while e.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) and len(_kids(e)) == 1 or e.kind == K.UNARY_OPERATOR and u.text(e).startswith("&"): e = _strip(_kids(e)[0])
    d = e.referenced if e.kind == K.DECL_REF_EXPR else None
    if d is None or d.kind != K.FUNCTION_DECL or not _mine(d, u.path) or d.spelling.startswith("operator") or d.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE) or sum(1 for x in u.fns + u.templates if x.spelling == d.spelling) != 1: return None
    return Named(d)


def _held(u, f, names, a, b):
    """Is one of the names given another value in the function f between the offsets a and b?"""
    for y, _ in _walk(f):
        if not a < y.extent.start.offset < b or y.kind not in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.BINARY_OPERATOR, K.UNARY_OPERATOR, K.CALL_EXPR): continue
        t = u.text(y)
        if y.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or y.kind == K.BINARY_OPERATOR and u.op(y) == "=" or y.kind == K.CALL_EXPR and re.match(r"\w+\s*(?:[-+*/%]?=[^=]|\.\w+\s*\()", t) or y.kind == K.UNARY_OPERATOR and re.match(r"\+\+|--|&", t) or y.kind == K.UNARY_OPERATOR and re.search(r"(?:\+\+|--)$", t):
            if set(re.findall(r"\w+", t.split("=")[0])) & set(names): return True
    return False


def lifted_lambdas(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\[[\w\s&=,]*\]\s*[({]|std::function|\btemplate\b|\(\s*\*\s*\w+\s*\)\s*\(", u.src): return n
        for c, p in _walk(u.tu.cursor):
            if not _mine(c, path): continue
            key = (c.kind.value, c.extent.start.offset)
            if key in skip: continue
            if c.kind == K.VAR_DECL and re.match(r"(?:const )?std::function<", c.type.get_canonical().spelling) and u.fn(c) is not None: hit = _own(u, c, p)
            elif c.kind == K.CALL_EXPR: hit = _given(u, c)
            if hit: break
        if not hit: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "lifted_lambdas"): skip.add(key); continue
        n += 1; skip.clear()
    return n


def _own(u, d, p):
    """`std::function<..> f = [&](..) {..};` whose uses are all calls."""
    f = u.fn(d); L, v = None, None
    if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: return None
    L = next((x for x, _ in _walk(d) if x.kind == K.LAMBDA_EXPR), None); at = _whole(u, p); drop = [(*at, "")]
    if L is None:                                                                   # `std::function<int(int)> f; f = [&](int n) {..};`
        s = [x for x, _ in _walk(f) if x.kind == K.CALL_EXPR and x.spelling == "operator=" and u.is_stmt(x) and _strip(list(x.get_arguments())[0]).referenced is not None and _strip(list(x.get_arguments())[0]).referenced.hash == d.hash]
        if len(s) != 1: return None
        L = next((x for x, _ in _walk(s[0]) if x.kind == K.LAMBDA_EXPR), None); drop.append((*_whole(u, s[0]), "")); at = _whole(u, s[0])
        if L is None: return None
    name = d.spelling
    uses = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash and not any(a <= x.extent.start.offset < b for a, b, _ in drop)]
    me = _without_self(u, L, d)
    if me is None: return None
    if me.by_value and uses and _held(u, f, me.by_value, at[1], max(x.extent.end.offset for x in uses)): return None
    fn = fresh(u.src, "fn"); names = [n for n, _ in me.caught]; edits = list(drop)
    if _calls_with(me.body, name, fn, names) is None: return None
    text = me.text(fn, name)
    for x in uses:
        q = u.up(x)
        if q is None or q.kind != K.CALL_EXPR or q.spelling != "operator()": return None
    # (calls may stand inside each other: statement by statement)
    tops = []
    for x in uses:
        st = x
        while u.parent.get(nid(st)) is not None and u.parent[nid(st)].kind != K.COMPOUND_STMT: st = u.parent[nid(st)]
        if not any(a <= st.extent.start.offset < b for a, b in tops): tops.append((st.extent.start.offset, st.extent.end.offset))
    for a, b in tops:
        t = _calls_with(u.src[a:b].decode(), name, fn, names)
        if t is None: return None
        edits.append((a, b, t))
    o = _top(u, f).extent.start.offset
    return edits + [(o, o, text + "\n\n")]


def _without_self(u, L, d):
    """The lambda L, which may call the variable d it is given to."""
    z = Lifted.__new__(Lifted); real = _type_text
    def quiet(x): return "int" if x.hash == d.hash else real(x)
    globals()["_type_text"] = quiet
    try: z.__init__(u, L)
    finally: globals()["_type_text"] = real
    if not z.ok: return None
    z.caught = [(n, T) for n, T in z.caught if n != d.spelling]; z.by_value = [n for n in z.by_value if n != d.spelling]
    return z


def _given(u, c):
    """A call of one of the program's functions with a lambda among its arguments."""
    r = c.referenced
    if r is None or r.kind != K.FUNCTION_DECL or not _mine(r, u.path) or u.fn(c) is None: return None
    h = u.defs.get(r.canonical.hash) or next((x for x in u.templates if x.kind == K.FUNCTION_TEMPLATE and x.location.offset == r.location.offset and x.is_definition()), None)
    if h is None or sum(1 for x in u.fns + u.templates if x.spelling == h.spelling) != 1 or h.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): return None
    args = list(c.get_arguments()); f = u.fn(c)
    if h.extent.start.offset <= c.extent.start.offset < h.extent.end.offset or f.kind == K.FUNCTION_TEMPLATE: return None
    for k, a in enumerate(args):
        L, var = _lambda_of(u, a)
        me = Lifted(u, L) if L is not None else _function_of(u, a)
        if me is None: continue
        t = _taker(u, h, k)
        if t is None or not me.ok: continue
        if var is not None and me.by_value and _held(u, f, me.by_value, var.extent.end.offset, c.extent.start.offset): continue
        fn = me.name if L is None else fresh(u.src, "fn"); new = f"{h.spelling}_{re.sub(r'[^0-9]', '', fn)}" if L is not None else f"{h.spelling}_{fn}"
        if L is None and (re.search(rf"\b{new}\b", u.src.decode(errors="replace")) or re.search(rf"\b{fn}\b", re.sub(rf"\b{fn}\s*\(", "", _blank(u.text(h))))):
            new = fresh(u.src, h.spelling + "_")
        inside = [x for x in args if u.text(x) and c.extent.start.offset <= x.extent.start.offset < c.extent.end.offset]                # (V105: not a default value, which stands in h)
        body = _copy(u, h, k, t, new, fn, me.caught, me.params if L is not None else "", len(inside) == len(list(h.get_arguments())) and h.kind == K.FUNCTION_DECL)
        if body is None: continue
        s, e = c.extent.start.offset, c.extent.end.offset; z = u.src[s:e].decode(); o = _blank(z).index("(")
        if not re.fullmatch(rf"(?:::)?{h.spelling}\s*", z[:o]): continue
        parts = [u.text(x) for i, x in enumerate(args) if i != k and u.text(x) and c.extent.start.offset <= x.extent.start.offset < c.extent.end.offset]
        edits = [(s, e, f"{new}({', '.join(parts + [n for n, _ in me.caught])})")]
        if var is not None and sum(1 for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == var.hash) == 1:
            edits.append((*_whole(u, u.parent[nid(var)]), ""))
        o = _top(u, f).extent.start.offset; first = h.extent.end.offset
        others = [x for x, _ in _walk(u.tu.cursor) if x.kind in (K.DECL_REF_EXPR, K.OVERLOADED_DECL_REF) and x.spelling == h.spelling and _mine(x, u.path) and not h.extent.start.offset <= x.extent.start.offset < h.extent.end.offset]
        if first > o: return None                                                    # (written after its caller: function_order puts it first)
        edits.append((o, o, (me.text(fn) + "\n\n" if L is not None else "") + body + "\n\n"))
        if len(others) <= 1: edits.append((h.extent.start.offset, h.extent.end.offset, ""))
        return edits
    return None

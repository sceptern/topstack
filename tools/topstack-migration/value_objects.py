"""V102: objects that hold a vector and are copied, assigned and returned like numbers (a big number, a polynomial, a matrix class).

A GrowBuf can't be copied by `=`, so what C++ does there is written out:

  operator_methods  an operator of such a class is a method with a name:           a * b + c       a.topstack_times(b).topstack_plus(c)
  object_params     an object handed over by value is copied inside:              P f(P a) { ... }            P f(P& a_from) { P a; copy(a, a_from); ... }
  star_params       a reference that is always given `*p`:                        void tell(A& a) { a.f(); }  tell(*p);     void tell(A* a) { a->f(); }  tell(p);
  this_returns      a method that ends with `return *this;` gives nothing back:   a.add(1).add(2);           a.add(1); a.add(2);
  given_defaults    a constructor's constant default argument is written where it is used:   C(int n, double v = 0.0);  C x(3);     C(int n, double v);  C x(3, 0.0);
  container_bases   `class C : public std::vector<T>` has the vector as a field
  idle_classes      `struct C;` that nothing uses before C is written:            left out (a class of an unnamed namespace has one declaration)
  object_results    a function or method that gives one back fills the caller's:   P r = f(a);     P r; f(a, r);
  object_copies     a copy goes through the fields:                                x = y;          topstack_copy_P(x, y);        P t = y;       P t; topstack_copy_P(t, y);     (a method, x.topstack_copy(y), where the class needs it itself)

Only for a class of the file without a base, a destructor, virtual functions or a copy constructor or `=` of its own, whose fields are numbers, texts, vectors, pointers and such classes, and
whose constructor without arguments (one is added if there is none) touches nothing but the new object."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _mine, _indent_at, _body, _semi_end
from array_rewrites import Unit, refused, fresh, _whole, nid

TK = cl.TypeKind
CLASS = (K.STRUCT_DECL, K.CLASS_DECL)
OPS = {"+": "plus", "-": "minus", "*": "times", "/": "over", "%": "modulo", "==": "same_as", "!=": "differs_from", "<": "less_than", ">": "more_than", "<=": "at_most", ">=": "at_least", "+=": "add", "-=": "subtract",
       "*=": "scale", "/=": "divide", "%=": "reduce", "^": "power", "&": "meet", "|": "join", "<<": "left", ">>": "right", "()": "at", "[]": "item", "!": "none", "~": "flip"}


def _noref(t):
    t = t.get_canonical()
    return t.get_pointee().get_canonical() if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t


def _classes(u, path):
    """{name: definition} of the classes this file's rules are for."""
    alls = {c.spelling: c for c, p in _walk(u.tu.cursor) if c.kind in CLASS and c.is_definition() and _mine(c, path) and c.spelling and p is not None and p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)}
    ok, vec = {}, {}
    def look(n, up=()):
        if n in ok: return ok[n]
        if n in up or n not in alls: return False
        c = alls[n]; good = True; has = False
        for k in _kids(c):
            if k.kind in (K.CXX_BASE_SPECIFIER, K.DESTRUCTOR) or k.kind == K.CXX_METHOD and (k.is_virtual_method() or k.spelling == "operator="): good = False
            if k.kind == K.CONSTRUCTOR and (k.is_copy_constructor() or k.is_move_constructor()): good = False
            if k.kind == K.FIELD_DECL:
                t = k.type.get_canonical(); s = t.spelling
                if t.is_const_qualified() or t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE, TK.CONSTANTARRAY): good = False
                elif re.match(r"std::vector<", s): has = True
                elif t.kind == TK.RECORD and not re.match(r"std::basic_string<char>$|topstack::Str$", s):
                    d = t.get_declaration().spelling
                    if d not in alls or not look(d, (*up, n)): good = False
                    elif vec.get(d): has = True
        ok[n], vec[n] = good, has
        return good
    return {n: c for n, c in alls.items() if look(n) and vec.get(n)}


def _of(t, names):
    """The class's name when t is one of them (or a reference to one)."""
    t = _noref(t)
    if t.kind != TK.RECORD: return None
    n = t.get_declaration().spelling
    return n if n in names else None


def _blank(u, c, path):
    """`C x;` makes an object and nothing else. "" when C has such a constructor, the text to add when it needs one, None when it does more."""
    news = [k for k in _kids(c) if k.kind == K.CONSTRUCTOR]
    if not news: return ""
    for k in news:
        ps = [p for p in _kids(k) if p.kind == K.PARM_DECL]
        if ps and not all(any(x.kind.is_expression() for x in _kids(p)) for p in ps): continue
        for x, _ in _walk(k):
            if x.kind in (K.CXX_NEW_EXPR, K.CXX_THROW_EXPR) or x.kind == K.CALL_EXPR and (x.spelling in ("operator<<", "printf", "puts", "putchar", "rand") or x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL and _mine(x.referenced, path)): return None
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and x.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) and not x.referenced.type.is_const_qualified() and _mine(x.referenced, path): return None
        return ""
    return f"public: {c.spelling}() {{}}\n"


def _public(u, c):
    """The edits that make every member public (a class's own privacy is C++'s check, made already)."""
    if c.kind != K.CLASS_DECL and not any(k.kind == K.CXX_ACCESS_SPEC_DECL for k in _kids(c)): return []
    br = u.src.find(b"{", c.location.offset); out = [] if c.kind == K.STRUCT_DECL or re.match(rb"\s*public\s*:", u.src[br + 1:]) else [(br + 1, br + 1, " public:")]
    return out + [(k.extent.start.offset, k.extent.end.offset, "public:") for k in _kids(c) if k.kind == K.CXX_ACCESS_SPEC_DECL and not u.src[k.extent.start.offset:].startswith(b"public")]


def _named(path, flags, who, step):
    """step(u, names, skip) gives (key, edits) or None; one at a time, each undone when it doesn't compile."""
    n = 0; skip = set()
    while n < 400:
        u = Unit(path, flags)
        if u.errs or u.templates or b"vector" not in u.src: return n
        names = _classes(u, path)
        if not names: return n
        hit = step(u, names, skip)
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit[1]), key=lambda e: (e[0], e[1])))
        if refused(path, u.src, flags, who): skip.add(hit[0]); continue
        n += 1
    return n


# ---------------------------------------------------------------- operator_methods
def operator_methods(path, flags):
    u = Unit(path, flags)
    if u.errs or u.templates or b"operator" not in u.src: return 0
    names = _classes(u, path); ops = {}
    for c in names.values():
        for f in _kids(c):
            o = f.spelling[8:].strip() if f.kind == K.CXX_METHOD and f.spelling.startswith("operator") else None
            if o in OPS and f.is_definition(): ops[f.canonical.hash] = (f, o)
    if not ops: return 0
    simple, calls = [], {}
    for f, o in ops.values(): i = f.location.offset; m = re.match(rb"operator\s*" + re.escape(o.encode()), u.src[i:]); simple.append((i, i + (m.end() if m else 0), "topstack_" + OPS[o]))
    if any(a == b for a, b, _ in simple): return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in ops and _mine(c, path):
            if re.search(r"\boperator\b", u.text(c).split("(")[0]): return 0
            calls[(c.extent.start.offset, c.extent.end.offset)] = c
        elif c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.canonical.hash in ops and _mine(c, path) and c.spelling.startswith("operator") and False: return 0
    def text(a, b, own=None):
        """src[a:b] with the calls in it (but for own) written as methods."""
        inner = [k for k in calls if a <= k[0] and k[1] <= b and k != own]
        top = [k for k in inner if not any(k != q and q[0] <= k[0] and k[1] <= q[1] for q in inner)]
        t, at = "", a
        for k in sorted(top): t += u.src[at:k[0]].decode(errors="replace") + call(k); at = k[1]
        return t + u.src[at:b].decode(errors="replace")
    def call(k):
        c = calls[k]; a = list(c.get_arguments()); f, o = ops[c.referenced.canonical.hash]; x = a[0]
        me = text(x.extent.start.offset, x.extent.end.offset, k if (x.extent.start.offset, x.extent.end.offset) == k else None)
        if not re.fullmatch(r"[\w.]+(?:\[[^\[\]]*\])?|\(.*\)", me.strip(), re.S) and _strip(x).kind != K.CALL_EXPR or _strip(x).kind == K.CALL_EXPR and _strip(x).spelling == "operator*" : me = f"({me})"
        me = "" if re.fullmatch(r"\(*\s*\*\s*this\s*\)*", me.strip()) else me + "."
        return f"{me}topstack_{OPS[o]}({', '.join(text(y.extent.start.offset, y.extent.end.offset) for y in a[1:])})"
    if any(len(list(c.get_arguments())) < 1 or any(x.extent.start.offset >= x.extent.end.offset for x in c.get_arguments()) for c in calls.values()): return 0
    top = [k for k in calls if not any(k != q and q[0] <= k[0] and k[1] <= q[1] for q in calls)]
    _apply(path, u.src, simple + [(k[0], k[1], call(k)) for k in top])
    return 0 if refused(path, u.src, flags, "operator_methods") else len(ops)


# ---------------------------------------------------------------- object_results, object_copies
def _made(e, names):
    """The object expression below the conversions, moves and copies around it."""
    e = _strip(e)
    while True:
        k = _kids(e)
        if e.kind == K.UNEXPOSED_EXPR and len(k) == 1: e = _strip(k[0]); continue
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and (e.referenced.is_copy_constructor() or e.referenced.is_move_constructor()) and len(k) == 1: e = _strip(k[0]); continue
        if e.kind == K.CALL_EXPR and e.spelling == "move" and len(list(e.get_arguments())) == 1: e = _strip(list(e.get_arguments())[0]); continue
        return e


def _place(u, e): return e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or e.kind == K.UNARY_OPERATOR and re.fullmatch(r"\*\s*this", u.text(e).strip())


def _own_call(u, e, names, path):
    """e calls a function or method of the file that gives a C back by value."""
    f = e.referenced if e.kind == K.CALL_EXPR else None
    return f is not None and f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(f, path) and not f.spelling.startswith("operator") and f.result_type.get_canonical().kind == TK.RECORD and _of(f.result_type, names) is not None


def object_calls(path, flags):
    """Each call of a function that gives an object back is the first value of a variable, and `return` gives a variable."""
    def step(u, names, skip):
        for c, p in _walk(u.tu.cursor):
            if not _mine(c, path) or c.extent.start.offset in skip: continue
            if c.kind == K.VAR_DECL and p is not None and p.kind == K.DECL_STMT and (n := _of(c.type, names)) and c.type.get_canonical().kind == TK.RECORD:
                s = u.src[c.location.offset + len(c.spelling):c.extent.end.offset].decode(errors="replace").strip()
                if s.startswith("="):                                                      # `C x = C(a);`, `C x = 0;`: `C x(a);`
                    if re.match(r"(?:const\s+)?auto\b", u.text(c)): return c.extent.start.offset, [(c.extent.start.offset, c.location.offset, n + " ")]
                    e = _made(_kids(c)[-1], names); m = re.fullmatch(rf"=\s*{re.escape(n)}\s*([({{].*[)}}])", s, re.S)
                    if m and _of(e.type, names) == n and not _place(u, e): return c.extent.start.offset, [(c.location.offset + len(c.spelling), c.extent.end.offset, m[1] if not re.fullmatch(r"\(\s*\)|\{\s*\}", m[1]) else "")]
                    if not m and not _place(u, e) and not _own_call(u, e, names, path) and (_of(e.type, names) is None or e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR) and not s[1:].strip().startswith("{") and e.kind != K.INIT_LIST_EXPR: return c.extent.start.offset, [(c.location.offset + len(c.spelling), c.extent.end.offset, f"({s[1:].strip()})")]
            if c.kind == K.RETURN_STMT and _kids(c):
                e = _made(_kids(c)[0], names); n = _of(e.type, names) if e.type.kind != TK.INVALID else None; f = c
                while f is not None and f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.LAMBDA_EXPR): f = u.up(f)
                if f is None or f.kind == K.LAMBDA_EXPR or f.result_type.get_canonical().kind != TK.RECORD or _of(f.result_type, names) is None or not u.is_stmt(c): continue
                R = _of(f.result_type, names); t = u.text(_kids(c)[0]).strip()
                if n and (e.kind == K.DECL_REF_EXPR or e.kind == K.UNARY_OPERATOR and _place(u, e)): continue
                v = fresh(u.src, "made"); ind = _indent_at(u.src, c.extent.start.offset)
                m = re.fullmatch(rf"{re.escape(R)}\s*(\(.*\)|\{{.*\}})", t, re.S)
                new = f"{R} {v}" + ("" if m and re.fullmatch(r"\(\s*\)|\{\s*\}", m[1]) else m[1] if m and e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR else f"{t}" if t.startswith("{") else f" = {t}")
                return c.extent.start.offset, [(*_whole(u, c), f"{new};\n{ind}return {v};")]
            if c.kind == K.CALL_EXPR and _own_call(u, c, names, path):
                x = c; q = u.up(c)
                while q is not None and (q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) or q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.kind == K.CONSTRUCTOR and len(_kids(q)) == 1): x, q = q, u.up(q)
                if q is not None and (q.kind == K.VAR_DECL or q.kind == K.RETURN_STMT): continue
                st = u.stmt(c)
                if st is None or u.maybe(c, st) or st.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT): continue
                if u.is_stmt(c) or st.kind == K.CXX_FOR_RANGE_STMT: pass
                if any(_own_call(u, k, names, path) for a in _kids(c) for k, _ in _walk(a)): continue            # the inner one first
                # what is evaluated before it in the same statement may not be changed by it: only calls of const nature stand there
                n = _of(c.type, names); v = fresh(u.src, "made"); ind = _indent_at(u.src, st.extent.start.offset); T = u.text(c)
                rest = u.src[c.extent.end.offset:st.extent.end.offset]
                if st.kind == K.DECL_STMT and len(_kids(st)) != 1: continue
                return c.extent.start.offset, [(st.extent.start.offset, st.extent.start.offset, f"{n} {v} = {T};\n{ind}"), (c.extent.start.offset, c.extent.end.offset, v)]
        return None
    return _named(path, flags, "object_calls", step)


def object_results(path, flags):
    def step(u, names, skip):
        calls, all_ = {}, {}
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and _mine(c, path) and _own_call(u, c, names, path): calls.setdefault(c.referenced.canonical.hash, []).append(c)
            if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path): all_.setdefault(c.canonical.hash, []).append(c)
        for h, fs in sorted(all_.items(), key=lambda x: x[1][0].extent.start.offset):
            f = next((x for x in fs if x.is_definition()), None)
            if f is None or f.spelling.startswith("operator") or f.location.offset in skip or f.result_type.get_canonical().kind != TK.RECORD or not (n := _of(f.result_type, names)) or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
            if _blank(u, names[n], path) is None or any(k.kind == K.LAMBDA_EXPR for k, _ in _walk(f)): continue
            out = fresh(u.src, "out"); eds = []; ok = True; add = _blank(u, names[n], path)
            for d in fs:                                                                 # its declarations
                a = d.extent.start.offset; head = u.src[a:d.location.offset].decode(errors="replace"); m = re.fullmatch(rf"(\s*(?:static\s+|inline\s+|constexpr\s+|const\s+)*)(?:struct\s+)?(?:\w+::)*{re.escape(n)}\s*((?:\w+::)*)", head)
                o = u.src.find(b"(", d.location.offset); e = _paren(u.src, o)
                if not m or e < 0: ok = False; break
                eds += [(a, d.location.offset, re.sub(r"\bconst\s+", "", m[1]) + "void " + m[2]), (e, e, (", " if list(d.get_arguments()) else "") + f"{n}& {out}")]
                if any(any(x.kind.is_expression() for x in _kids(p)) for p in d.get_arguments()): ok = False; break
            if not ok: skip.add(f.location.offset); return step(u, names, skip)
            for r, _ in _walk(_body(f)):
                if r.kind != K.RETURN_STMT: continue
                e = _made(_kids(r)[0], names); ind = _indent_at(u.src, r.extent.start.offset)
                if not _place(u, e) or not u.is_stmt(r): ok = False; break
                last = _kids(_body(f))[-1].hash == r.hash
                eds.append((*_whole(u, r), _copy(u, names, n, path, out, u.text(e)) + ("" if last else f"\n{ind}return;")))
            for c in calls.get(h, []) if ok else ():
                x = c; q = u.up(c)
                while q is not None and (q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) or q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.kind == K.CONSTRUCTOR and len(_kids(q)) == 1): q = u.up(q)
                s = u.up(q) if q is not None and q.kind == K.VAR_DECL else None
                if s is None or s.kind != K.DECL_STMT or len(_kids(s)) != 1 or not u.is_stmt(s) or q.type.get_canonical().kind != TK.RECORD or re.search(r"\bstatic\b", u.text(s)): ok = False; break
                T = u.text(c); T = T[:T.rindex(")")]; ind = _indent_at(u.src, s.extent.start.offset)
                eds.append((*_whole(u, s), f"{n} {q.spelling};\n{ind}{T}{'' if T.rstrip().endswith('(') else ', '}{q.spelling});"))
            if not ok: skip.add(f.location.offset); return step(u, names, skip)
            return f.location.offset, eds + _helper(u, names, n, path)
        return None
    return _named(path, flags, "object_results", step)


def _paren(src, i):
    d = 0
    while i < len(src):
        c = src[i:i + 1]
        if c == b"(": d += 1
        elif c == b")":
            d -= 1
            if d == 0: return i
        i += 1
    return -1


def _as_method(u, names, n, path):
    """The copy is a method of C when the classes' own methods copy one (a function behind the class would not be known there)."""
    if re.search(rb"\btopstack_copy_" + n.encode() + rb"\b", u.src): return False
    if any(k.kind == K.CXX_METHOD and k.spelling == "topstack_copy" for k in _kids(names[n])): return True
    for x in names.values():
        for f in _kids(x):
            if f.kind == K.CXX_METHOD and (_of(f.result_type, names) or f.is_definition() and any(k.kind == K.CALL_EXPR and k.spelling == "operator=" and _of(k.type, names) or k.kind == K.VAR_DECL and _of(k.type, names) for k, _ in _walk(f))): return True
    return False


def _copy(u, names, n, path, to, what):
    """`to = what`, field by field."""
    if not _as_method(u, names, n, path): return f"topstack_copy_{n}({to}, {what});"
    return f"topstack_copy({what});" if re.fullmatch(r"\*\s*this|\(\*this\)", to.strip()) else f"{to}.topstack_copy({what});"


def _const(u, names):
    """`const ` when the file still has objects of these classes that can't be changed."""
    return "const " if any(re.search(rb"\bconst\s+(?:\w+::)*" + m.encode() + rb"\b", u.src) for m in names) else ""


def _helper(u, names, n, path):
    """The edits that write the copy of a C (and of the classes it holds), once."""
    c = names[n]; own = _as_method(u, names, n, path); out = []
    for k in _kids(c):
        if k.kind == K.FIELD_DECL and (d := _of(k.type, names)): out += _helper(u, names, d, path)
    if re.search(rb"\btopstack_copy_" + n.encode() + rb"\b", u.src) or any(k.kind == K.CXX_METHOD and k.spelling == "topstack_copy" for k in _kids(c)): return out
    e = _semi_end(u.src, c.extent.end.offset); fs = [k for k in _kids(c) if k.kind == K.FIELD_DECL]; me = "" if own else "to."
    body = " ".join(_copy(u, names, _of(k.type, names), path, me + k.spelling, "from." + k.spelling) if _of(k.type, names) else f"{me}{k.spelling} = from.{k.spelling};" for k in fs)
    if own: at = c.extent.end.offset - 1; out.append((at, at, f"public:\n    void topstack_copy({_const(u, names)}{n}& from) {{ {body} }}\n"))
    else: out.append((e, e, f"\nstatic void topstack_copy_{n}({n}& to, {_const(u, names)}{n}& from) {{ {body} }}\n"))
    out += _public(u, c)
    add = _blank(u, c, path)
    if add: br = u.src.find(b"{", c.location.offset); out.append((br + 1, br + 1, " " + add))
    return out


def object_copies(path, flags):
    def step(u, names, skip):
        for c, p in _walk(u.tu.cursor):
            if not _mine(c, path) or c.extent.start.offset in skip: continue
            ind = _indent_at(u.src, c.extent.start.offset)
            if c.kind == K.CALL_EXPR and c.spelling == "operator=" and u.is_stmt(c) and len(list(c.get_arguments())) == 2:
                x, y = c.get_arguments(); n = _of(x.type, names)
                if not n: continue
                e = _made(y, names); X = u.text(x).strip()
                if _blank(u, names[n], path) is None: continue
                if _of(e.type, names) == n and _place(u, e): return c.extent.start.offset, [(*_whole(u, c), _copy(u, names, n, path, X, u.text(e)))] + _helper(u, names, n, path)
                v = fresh(u.src, "made"); t = u.text(y).strip()
                m = re.fullmatch(rf"{re.escape(n)}\s*(\(.*\)|\{{.*\}})", t, re.S)
                new = f"{n} {v}{'' if m and re.fullmatch(r'[({]\s*[)}]', m[1]) else m[1] if m else t if t.startswith('{') else '(' + t + ')' if _of(e.type, names) is None else ' = ' + t}"
                return c.extent.start.offset, [(*_whole(u, c), f"{new};\n{ind}{_copy(u, names, n, path, X, v)}")] + _helper(u, names, n, path)
            if c.kind == K.VAR_DECL and p is not None and p.kind == K.DECL_STMT and len(_kids(p)) == 1 and u.is_stmt(p) and c.type.get_canonical().kind == TK.RECORD and (n := _of(c.type, names)) and _kids(c) and _blank(u, names[n], path) is not None and not re.search(r"\bstatic\b", u.text(p)):
                e = _made(_kids(c)[-1], names)
                while e.kind == K.PAREN_EXPR: e = _made(_kids(e)[0], names)
                if e.kind == K.CONDITIONAL_OPERATOR and all(_of(_made(k, names).type, names) == n and _place(u, _made(k, names)) for k in _kids(e)[1:]):      # `C x = t ? a : b;`
                    t, a, b = _kids(e); i = _indent_at(u.src, p.extent.start.offset)
                    return c.extent.start.offset, [(*_whole(u, p), f"{n} {c.spelling};\n{i}if ({u.text(t)}) {{ {_copy(u, names, n, path, c.spelling, u.text(_made(a, names)))} }} else {{ {_copy(u, names, n, path, c.spelling, u.text(_made(b, names)))} }}")] + _helper(u, names, n, path)
            if c.kind == K.VAR_DECL and p is not None and p.kind == K.DECL_STMT and len(_kids(p)) == 1 and u.is_stmt(p) and c.type.get_canonical().kind == TK.RECORD and (n := _of(c.type, names)) and _kids(c) and not re.search(r"\bstatic\b", u.text(p)):
                e = _made(_kids(c)[-1], names)
                if e.kind.is_expression() and _of(e.type, names) == n and _place(u, e) and _blank(u, names[n], path) is not None:
                    return c.extent.start.offset, [(*_whole(u, p), f"{n} {c.spelling};\n{_indent_at(u.src, p.extent.start.offset)}{_copy(u, names, n, path, c.spelling, u.text(e))}")] + _helper(u, names, n, path)
        return None
    return _named(path, flags, "object_copies", step)


def this_returns(path, flags):
    n = 0; skip = set()
    while n < 100:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        defs, calls, bad = {}, {}, set()
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CXX_METHOD and _mine(c, path): defs.setdefault(c.canonical.hash, []).append(c)
            if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.CXX_METHOD and _mine(c, path): calls.setdefault(c.referenced.canonical.hash, []).append(c)
        ok = {}
        for h, fs in defs.items():
            f = next((x for x in fs if x.is_definition()), None)
            if f is None or f.is_virtual_method() or f.is_static_method() or f.spelling.startswith("operator") or f.location.offset in skip or f.result_type.kind != TK.LVALUEREFERENCE and f.result_type.get_canonical().kind != TK.LVALUEREFERENCE: continue
            if _noref(f.result_type).get_declaration().hash != f.semantic_parent.hash: continue
            rs = [r for r, _ in _walk(_body(f)) if r.kind == K.RETURN_STMT]
            if not rs or any(re.sub(r"[()\s]", "", u.text(_kids(r)[0])) != "*this" or not u.is_stmt(r) for r in rs) or any(k.kind == K.LAMBDA_EXPR for k, _ in _walk(f)): continue
            ok[h] = (f, fs, rs)
        def chain(c):
            """[(call, method text)] from the first to the last, and the object, for a statement that is a chain of these methods."""
            out = []
            while c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in ok:
                m = _strip(_kids(c)[0])
                if m.kind != K.MEMBER_REF_EXPR: return None
                ks = [k for k in _kids(m) if k.kind.is_expression()]
                if not ks: out.append((c, u.text(c))); return "", out[::-1]
                o = _strip(ks[0]); sep = u.src[o.extent.end.offset:m.extent.end.offset].decode(errors="replace").lstrip()
                sep = "->" if sep.startswith("->") else "."; out.append((c, u.src[m.location.offset:c.extent.end.offset].decode(errors="replace"), sep)); c = o
            return (u.text(c), out[::-1]) if re.fullmatch(r"\w+(?:(?:\.|->)\w+)*", u.text(c)) else None
        eds, seen = [], {}
        for h in ok:
            for c in calls.get(h, []):
                x = c
                while (q := u.up(x)) is not None and (q.kind == K.MEMBER_REF_EXPR or q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.canonical.hash in ok and _strip(_kids(q)[0]).hash == x.hash): x = q
                got = chain(x) if x.kind == K.CALL_EXPR and u.is_stmt(x) else None
                if got is None: bad.add(h); continue
                seen[x.extent.start.offset] = (x, got)
        for x, got in seen.values():
            if any(e[0].referenced.canonical.hash in bad for e in got[1]): bad |= {e[0].referenced.canonical.hash for e in got[1]}
        good = [h for h in ok if h not in bad]
        if not good: return n
        for x, (o, es) in seen.values():
            if any(e[0].referenced.canonical.hash in bad for e in es) or len(es) == 1: continue
            ind = _indent_at(u.src, x.extent.start.offset)
            eds.append((x.extent.start.offset, x.extent.end.offset, f";\n{ind}".join((o + (es[0][2] if k == 0 else ".") if o else "") + e[1] if len(e) > 2 else e[1] for k, e in enumerate(es))))
        for h in good:
            f, fs, rs = ok[h]
            for d in fs:
                a = d.extent.start.offset; head = u.src[a:d.location.offset].decode(errors="replace"); m = re.match(r"((?:inline\s+|const\s+)*)(?:\w+::)*\w+\s*&\s*(?=((?:\w+::)*)$)", head)
                if not m: skip.add(f.location.offset); eds = None; break
                eds.append((a, a + m.end(), "void "))
            if eds is None: break
            for r in rs: eds.append((*_whole(u, r), "" if _kids(_body(f))[-1].hash == r.hash else "return;"))
        if eds is None: continue
        _apply(path, u.src, sorted(set(eds)))
        if refused(path, u.src, flags, "this_returns"): return n
        return n + len(good)
    return n


def idle_classes(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', lambda m: re.sub(rb"[^\n]", b" ", m[0]), u.src, flags=re.S); eds = []
    for c, p in _walk(u.tu.cursor):
        if c.kind not in CLASS or c.is_definition() or not _mine(c, path) or p is None or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
        d = c.get_definition(); m = re.match(rb"(?:struct|class)\s+\w+\s*;[ \t]*\n?", u.src[c.extent.start.offset:])
        if d is None or not m or not _mine(d, path) or d.extent.start.offset < c.extent.start.offset or re.search(rb"\b" + c.spelling.encode() + rb"\b", code[c.extent.start.offset + m.end():d.extent.start.offset]): continue
        eds.append((c.extent.start.offset, c.extent.start.offset + m.end(), ""))
    if not eds: return 0
    _apply(path, u.src, eds)
    return 0 if refused(path, u.src, flags, "idle_classes") else len(eds)


def objects_twice(path, flags):
    """`f(a, a, out)`, `a.f(a, out)`: the second use of one object in a call gets a copy, where the function does not change it (it is not the one that is filled)."""
    def step(u, names, skip):
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or not _mine(c, path) or not u.is_stmt(c) or c.extent.start.offset in skip or c.referenced is None or c.referenced.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not _mine(c.referenced, path): continue
            a = list(c.get_arguments()); m = _strip(_kids(c)[0]) if c.referenced.kind == K.CXX_METHOD else None
            o = next((_strip(k) for k in _kids(m) if k.kind.is_expression()), None) if m is not None and m.kind == K.MEMBER_REF_EXPR else None
            had = [u.text(o).strip()] if o is not None and _of(o.type, names) else []
            f = c.referenced.get_definition() or c.referenced; ps = list(f.get_arguments())
            if len(ps) != len(a) or f.spelling.startswith("topstack_copy"): continue
            for x, p in zip(a, ps):
                t = u.text(x).strip(); n = _of(x.type, names)
                if n and t in had:
                    changed = f.is_definition() and any(k.kind == K.CALL_EXPR and (k.spelling == "topstack_copy" or k.spelling == f"topstack_copy_{n}" or k.spelling == "operator=") and re.match(rf"(?:topstack_copy_{re.escape(n)}\s*\(\s*)?{re.escape(p.spelling)}\b", u.text(k)) for k, _ in _walk(f)) or _fills(u, f, p, path)
                    if changed or _blank(u, names[n], path) is None: break
                    v = fresh(u.src, "same"); ind = _indent_at(u.src, c.extent.start.offset); at = c.extent.start.offset
                    return at, [(at, at, f"{n} {v};\n{ind}{_copy(u, names, n, path, v, t)}\n{ind}"), (x.extent.start.offset, x.extent.end.offset, v)] + _helper(u, names, n, path)
                if n: had.append(t)
        return None
    return _named(path, flags, "objects_twice", step)


def _fills(u, f, p, path):
    """f may change what its reference p stands for (a write to it, a method of it that isn't const, or p handed on by reference)."""
    if not f.is_definition(): return True
    for k, _ in _walk(_body(f)):
        if k.kind != K.DECL_REF_EXPR or k.referenced is None or k.referenced.hash != p.hash: continue
        x = k; q = u.up(k)
        while q is not None:
            if q.kind == K.MEMBER_REF_EXPR or q.kind in (K.ARRAY_SUBSCRIPT_EXPR, K.UNEXPOSED_EXPR, K.PAREN_EXPR) or q.kind == K.CALL_EXPR and q.spelling == "operator[]" and _strip(list(q.get_arguments())[0]).extent.start.offset == k.extent.start.offset: x, q = q, u.up(q); continue
            break
        if q is None: continue
        if q.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and _kids(q) and _kids(q)[0].extent.start.offset <= k.extent.start.offset < _kids(q)[0].extent.end.offset and (q.kind != K.BINARY_OPERATOR or u.op(q) == "=") and (q.kind != K.UNARY_OPERATOR or re.search(r"\+\+|--|&", u.text(q)[:2] + u.text(q)[-2:])): return True
        if q.kind == K.CALL_EXPR:
            r = q.referenced
            if r is None: return True
            if r.kind == K.CXX_METHOD and _strip(_kids(q)[0]).hash == _strip(x).hash and not _reads(r): return True
            if any(a.extent.start.offset <= k.extent.start.offset < a.extent.end.offset and b.type.get_canonical().kind == TK.LVALUEREFERENCE and not b.type.get_canonical().get_pointee().get_canonical().is_const_qualified() for a, b in zip(list(q.get_arguments()), list(r.get_arguments()))): return True
    return False


def _reads(m):
    """A method that changes nothing of its object: const, or (a const that was taken away) one whose body only reads."""
    if m.is_const_method() or m.spelling in ("size", "empty", "operator[]", "data", "back", "front", "begin", "end"): return True
    d = m.get_definition()
    if d is None: return False
    for k, p in _walk(_body(d)):
        if k.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR):
            x = _strip(_kids(k)[0]) if _kids(k) else None; t = [w.spelling for w in k.get_tokens()]
            writes = k.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or k.kind == K.UNARY_OPERATOR and t[:1] in (["++"], ["--"], ["&"]) or k.kind == K.UNARY_OPERATOR and t[-1:] in (["++"], ["--"]) or k.kind == K.BINARY_OPERATOR and len(_kids(k)) == 2 and "=" in t[len(list(_kids(k)[0].get_tokens())):len(list(_kids(k)[0].get_tokens())) + 1]
            if writes and x is not None and any(y.kind == K.MEMBER_REF_EXPR for y in [x, *[z for z, _ in _walk(x)]]): return False
        if k.kind == K.CALL_EXPR and k.referenced is not None:
            if k.referenced.kind == K.CXX_METHOD and not (k.referenced.is_const_method() or k.referenced.spelling in ("size", "empty", "operator[]")):
                if any(y.kind == K.MEMBER_REF_EXPR and y.referenced is not None and y.referenced.kind == K.FIELD_DECL for y, _ in _walk(k)) or k.referenced.semantic_parent.hash == d.semantic_parent.hash: return False
            for a, b in zip(list(k.get_arguments()), list(k.referenced.get_arguments())):
                if b.type.get_canonical().kind == TK.LVALUEREFERENCE and not b.type.get_canonical().get_pointee().get_canonical().is_const_qualified() and any(y.kind == K.MEMBER_REF_EXPR for y in [a, *[z for z, _ in _walk(a)]]) and k.referenced.kind != K.CXX_METHOD: return False
    return True


def given_defaults(path, flags):
    u = Unit(path, flags); done = 0
    if u.errs: return 0
    for cls, _ in list(_walk(u.tu.cursor)):
        if cls.kind not in CLASS or not cls.is_definition() or not _mine(cls, path): continue
        n0 = cls.spelling
        for k in range(len([x for x in _kids(cls) if x.kind == K.CONSTRUCTOR])):
            u = Unit(path, flags); c = next((x for x, _ in _walk(u.tu.cursor) if x.kind in CLASS and x.is_definition() and _mine(x, path) and x.spelling == n0), None)
            f = [x for x in _kids(c) if x.kind == K.CONSTRUCTOR][k] if c is not None else None
            if f is None: break
            ps = list(f.get_arguments()); text = {}
            for i, p in enumerate(ps):
                m = re.fullmatch(r"\s*=\s*(-?[\d.]+\w*|true|false|nullptr|'(?:\\.|[^'\\])'|\"(?:\\.|[^\"\\\n])*\")\s*", u.src[p.location.offset + len(p.spelling):p.extent.end.offset].decode(errors="replace"))
                if m: text[i] = m[1]
            if not text or set(text) != set(range(min(text), len(ps))) or any(any(x.kind.is_expression() for x in _kids(p)) for p in ps[:min(text)]): continue
            eds, ok = [], True
            for x, q in _walk(u.tu.cursor):
                if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical.hash != f.canonical.hash or not _mine(x, path): continue
                t = u.text(x); given = [a for a in x.get_arguments() if a.extent.end.offset > a.extent.start.offset and list(a.get_tokens()) and a.extent.start.offset > x.extent.start.offset]
                if len(given) == len(ps): continue
                if t.endswith((")", "}")) and t[-2:] not in ("()", "{}") and len(given) >= min(text): eds.append((x.extent.end.offset - 1, x.extent.end.offset - 1, "".join(", " + text[i] for i in range(len(given), len(ps))))); continue
                if q is not None and q.kind == K.VAR_DECL and not given and min(text) == 0 and q.type.get_canonical().kind == TK.RECORD and (at := q.location.offset + len(q.spelling)) and not u.src[at:q.extent.end.offset].strip(b" (){}"): eds.append((at, q.extent.end.offset, "(" + ", ".join(text[i] for i in range(len(ps))) + ")")); continue
                if t in (n0 + "()", n0 + "{}") and min(text) == 0: eds.append((x.extent.start.offset, x.extent.end.offset, n0 + "(" + ", ".join(text[i] for i in range(len(ps))) + ")")); continue
                ok = False; break
            if not ok: continue
            eds += [(ps[i].location.offset + len(ps[i].spelling), ps[i].extent.end.offset, "") for i in text]
            _apply(path, u.src, sorted(set(eds)))
            if not refused(path, u.src, flags, "given_defaults"): done += 1
    return done


def container_bases(path, flags):
    """`class C : public std::vector<T>`: the vector is a field of C, `topstack_items`; what C inherits from it is used on the field."""
    n = 0
    while n < 8:
        u = Unit(path, flags); hit = None
        if u.errs or u.templates: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind not in CLASS or not c.is_definition() or not _mine(c, path): continue
            bs = [k for k in _kids(c) if k.kind == K.CXX_BASE_SPECIFIER]
            if len(bs) != 1 or not re.match(r"std::(?:vector|list|deque|map|set)<", bs[0].type.get_canonical().spelling) or any(k.kind == K.USING_DECLARATION or k.kind == K.DESTRUCTOR for k in _kids(c)): continue
            name = c.spelling; F = fresh(u.src, "items"); T = u.text(bs[0]); T = re.sub(r"^\s*(?:(?:public|private|protected|virtual)\s+)*", "", T).strip()
            o = u.src.rfind(b":", c.location.offset, bs[0].extent.start.offset + 1); br = u.src.find(b"{", bs[0].extent.end.offset)
            if o < 0 or br < 0: return n
            while u.src[o - 1:o] == b":": o = u.src.rfind(b":", c.location.offset, o - 1)
            eds = [(o, br, " "), (br + 1, br + 1, f" public: {T} {F};" + ("\n private:" if c.kind == K.CLASS_DECL else ""))]; ok = True
            is_c = lambda t: _noref(t).kind == TK.RECORD and _noref(t).get_declaration().hash == c.hash or _noref(t).kind == TK.POINTER and _noref(t).get_pointee().get_canonical().get_declaration().hash == c.hash
            def base_of(x):                                    # a use of the vector's part: the object expression that is a C
                e = _strip(x)
                while e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
                return e if e.kind != K.UNEXPOSED_EXPR and is_c(e.type) else None
            for x, p in _walk(u.tu.cursor):
                if not _mine(x, path): continue
                std = lambda r: r is not None and r.semantic_parent is not None and not _mine(r, path) and re.match(r"(?:vector|_Vector_base|list|_List_base|deque|_Deque_base|map|set)", r.semantic_parent.spelling or "")
                if x.kind == K.MEMBER_REF_EXPR and std(x.referenced):
                    ks = [k for k in _kids(x) if k.kind.is_expression()]
                    if not ks:
                        if any(q.hash == c.hash for q in _up(u, x)): eds.append((x.location.offset, x.location.offset, F + "."))
                    elif (e := base_of(ks[0])) is not None:
                        if e.kind == K.CXX_THIS_EXPR and u.src[x.extent.start.offset:x.extent.start.offset + 4] != b"this": eds.append((x.location.offset, x.location.offset, F + "."))
                        else: eds.append((x.location.offset, x.location.offset, F + "."))
                elif x.kind == K.CALL_EXPR and x.spelling == "operator[]" and std(x.referenced) and (e := base_of(list(x.get_arguments())[0])) is not None:
                    t = u.text(e); a, b = e.extent.start.offset, e.extent.end.offset
                    if re.fullmatch(r"\*\s*this", t.strip()): eds.append((a, b, f"this->{F}"))
                    else: eds.append((b, b, "." + F))
                elif x.kind == K.CXX_FOR_RANGE_STMT:
                    r = next((k for k in _kids(x)[:-1] if k.kind.is_expression() and base_of(k) is not None), None)
                    if r is not None:
                        e = base_of(r); t = u.text(e).strip(); eds.append((e.extent.start.offset, e.extent.end.offset, F if re.fullmatch(r"\*\s*this", t) else t + "." + F))
                elif x.kind == K.CONSTRUCTOR and x.semantic_parent.hash == c.hash:
                    m = re.search(rb"\b(?:std\s*::\s*)?" + re.escape(re.match(r"(?:std::)?(\w+)", T)[1].encode()) + rb"\s*(?:<[^(){}]*>)?\s*(?=[({])", u.src[x.location.offset:(_body(x) or x).extent.start.offset])
                    if m and b":" in u.src[x.location.offset:x.location.offset + m.start()]: eds.append((x.location.offset + m.start(), x.location.offset + m.end(), F))
            hit = eds; break
        if not hit: return n
        _apply(path, u.src, sorted(set(hit), key=lambda e: (e[0], e[1])))
        if refused(path, u.src, flags, "container_bases"): return n
        n += 1
    return n


def _up(u, x):
    out = []
    while x is not None: out.append(x); x = u.up(x)
    return out


def object_params(path, flags):
    def step(u, names, skip):
        for f, _ in _walk(u.tu.cursor):
            if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not _mine(f, path) or not f.is_definition() or f.kind == K.CXX_METHOD and f.is_virtual_method() or f.spelling.startswith("operator"): continue
            for i, p in enumerate(f.get_arguments()):
                n = _of(p.type, names) if p.type.get_canonical().kind == TK.RECORD else None
                if not n or p.location.offset in skip or _blank(u, names[n], path) is None or not p.spelling or any(x.kind.is_expression() for x in _kids(p)): continue
                ds = [d for d, _ in _walk(u.tu.cursor) if d.kind == f.kind and _mine(d, path) and d.canonical.hash == f.canonical.hash]; v = fresh(u.src, "from") + "_" + p.spelling; eds = []
                for d in ds: q = list(d.get_arguments())[i]; eds.append((q.extent.start.offset, q.extent.end.offset, f"const {n}& " + (v if d.is_definition() else q.spelling)))
                b = _body(f); o = b.extent.start.offset + 1; k = next(iter(_kids(b)), None); ind = _indent_at(u.src, k.extent.start.offset) if k is not None else "    "
                h = _helper(u, names, n, path); t = _copy(u, names, n, path, p.spelling, v)
                h = [(x, y, z.replace(f"topstack_copy({n}& from)", f"topstack_copy(const {n}& from)").replace(f", {n}& from)", f", const {n}& from)")) for x, y, z in h]
                return p.location.offset, eds + [(o, o, f"\n{ind}{n} {p.spelling};\n{ind}{t}")] + h
        return None
    return _named(path, flags, "object_params", step)


def star_params(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or u.templates: return n
        calls, refs = {}, {}
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path): calls.setdefault(c.referenced.canonical.hash, []).append(c)
            if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and c.referenced is not None and c.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path): refs[c.referenced.canonical.hash] = refs.get(c.referenced.canonical.hash, 0) + 1
        for f, _ in _walk(u.tu.cursor):
            h = f.canonical.hash
            if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not _mine(f, path) or not f.is_definition() or f.spelling.startswith("operator") or f.kind == K.CXX_METHOD and f.is_virtual_method() or not calls.get(h) or refs.get(h, 0) != len(calls[h]): continue
            for i, p in enumerate(f.get_arguments()):
                t = p.type.get_canonical()
                if t.kind != TK.LVALUEREFERENCE or p.location.offset in skip or not p.spelling: continue
                r = t.get_pointee().get_canonical(); d = r.get_declaration()
                if r.kind != TK.RECORD or d.kind not in CLASS or not _mine(d, path): continue
                eds, ok = [], True
                for c in calls[h]:
                    a = list(c.get_arguments()); e = _strip(a[i]) if len(a) > i else None
                    while e is not None and e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
                    m = re.fullmatch(r"\*\s*(\w+)", u.text(e).strip()) if e is not None and e.kind == K.UNARY_OPERATOR else None
                    if not m or m[1] == "this": ok = False; break
                    eds.append((e.extent.start.offset, e.extent.end.offset, m[1]))
                if not ok: continue
                for x, q in _walk(_body(f)):
                    if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != p.hash: continue
                    q = u.up(x)
                    if q is not None and q.kind == K.MEMBER_REF_EXPR and (o := re.match(rb"\s*\.", u.src[x.extent.end.offset:])): eds.append((x.extent.end.offset, x.extent.end.offset + o.end(), "->"))
                    else: eds.append((x.extent.start.offset, x.extent.end.offset, f"(*{x.spelling})"))
                for g, _ in _walk(u.tu.cursor):
                    if g.kind == f.kind and _mine(g, path) and g.canonical.hash == h:
                        q = list(g.get_arguments())[i]; o = u.src.rfind(b"&", q.extent.start.offset, q.location.offset)
                        if o < 0: ok = False; break
                        eds.append((o, o + 1, "*"))
                if ok: hit = eds; at = p.location.offset; break
            if hit: break
        if not hit: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "star_params"): skip.add(at); continue
        n += 1
    return n

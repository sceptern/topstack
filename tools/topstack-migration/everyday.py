"""V75: everyday C++ that says "every element": iterators, std::copy to a stream, std::for_each, text chosen by ?:.

  iterators      a local iterator into one vector becomes an index: `for (auto it = v.begin(); it != v.end(); ++it) f(*it);`
                 is `for (int it = 0; it != n; ++it) f(v[it]);`. A function that takes a pair of them takes the vector and two indexes
  element_loops  `std::copy(v.begin(), v.end(), std::ostream_iterator<int>(std::cout, " "));` and `std::for_each(..., [](int x) {...});`
                 are range loops
  text_choices   `std::cout << a << (c ? "x" : "y");` prints in an if and an else
  const_vectors  a vector at file scope that starts with elements gets them at the start of main
"""
import re, sys
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, ROOT, _walk, _kids, _strip, _apply, _semi_end, _indent_at, _body, _mine, _scalar
from array_rewrites import Unit, in_order, refused, fresh, nid, _whole, no_effects, DEBUG
from vector_flow import _is_vec, _elem_text

TK = cl.TypeKind
CMP = ("operator==", "operator!=", "operator<", "operator>", "operator<=", "operator>=")


def _is_it(t):
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    s = re.sub(r"^const ", "", t.get_canonical().spelling)
    return s.startswith("__gnu_cxx::__normal_iterator<") and ("std::vector<" in s or "std::basic_string<char" in s)


def _is_seq(t):
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    return _is_vec(t) or re.sub(r"^const ", "", t.get_canonical().spelling).startswith("std::basic_string<char")


def _core(e):
    e = _strip(e)
    while True:
        ks = _kids(e)
        if e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(ks) == 1: e = _strip(ks[0]); continue
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(ks) == 1 and _is_it(ks[0].type): e = _strip(ks[0]); continue
        return e


def _ends(u, e):
    """('begin' or 'end', the vector's text) of `v.begin()` and the like, v a name or a member."""
    t = re.sub(r"\s", "", u.text(e))
    m = re.fullmatch(r"((?:\w+(?:\.|->|::))*\w+)\.c?(begin|end)\(\)", t) or re.fullmatch(r"(?:std::)?()c?(begin|end)\((\w+)\)", t)
    if not m: return None
    v = m[1] or m[3]
    b = next((x for x, _ in _walk(e) if _is_seq(x.type) and x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR)), None)
    return (m[2], v) if b is not None else None


class Refuse(Exception): pass


_LOOP = """(const std::vector<{T}>& v, int from, int to, {A} x) {{
    int i = from;
"""
_RANGED = {
    "has": "static bool {F}" + _LOOP + """    while (i < to) {{
        if (v[i] == x) return true;
        i = i + 1;
    }}
    return false;
}}
""",
    "count": "static int {F}" + _LOOP + """    int n = 0;
    while (i < to) {{
        if (v[i] == x) {{ n = n + 1; }}
        i = i + 1;
    }}
    return n;
}}
""",
    "accumulate": "static {A} {F}" + _LOOP + """    {A} s = x;
    while (i < to) {{
        s = static_cast<{A}>(s + v[i]);
        i = i + 1;
    }}
    return s;
}}
"""}


_FINDS = ("max_element", "min_element", "find", "find_if", "find_if_not", "lower_bound", "upper_bound", "adjacent_find")
_ALGOS = ("sort", "stable_sort", "reverse", "fill", "iota", "accumulate", "count", "count_if", "any_of", "all_of", "none_of", "is_sorted", "copy", "swap_ranges", "rotate", "iter_swap", "for_each", "transform", "partial_sum", "inner_product", "equal", "replace", "generate")


def iterators(path, flags):
    done = 0
    for _ in range(12):
        u = Unit(path, flags)
        if u.errs: return done
        k = _iterators(u, path, flags, params=True) or _iterators(u, path, flags, params=False)
        if not k: return done
        done += k
    return done


def _iterators(u, path, flags, params):
    src = u.src
    for f in u.fns:
        its, home = {}, {}
        ps = list(f.get_arguments())
        for x, p in _walk(f):
            if x.kind == K.VAR_DECL and _is_it(x.type) and x.type.kind != TK.LVALUEREFERENCE and p.kind == K.DECL_STMT and not x.spelling.startswith("__"): its[x.hash] = x
        pit = [q for q in ps if _is_it(q.type) and q.type.kind != TK.LVALUEREFERENCE]
        if params:
            if not pit or f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling == "main": continue
            for q in pit: its[q.hash] = q; home[q.hash] = "topstack_seq"
        elif pit: continue
        if not its: continue
        edits, made = [], {}
        def where(e):
            """The vector an iterator expression points into (its text), or None when not known yet."""
            e = _core(e); r = _ends(u, e)
            if r: return r[1]
            if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in its: return home.get(e.referenced.hash)
            if e.kind in (K.CALL_EXPR, K.UNARY_OPERATOR, K.CONDITIONAL_OPERATOR):
                for a in (_kids(e)[1:] if e.kind == K.CONDITIONAL_OPERATOR else list(e.get_arguments()) if e.kind == K.CALL_EXPR else _kids(e)):
                    if _is_it(a.type):
                        w = where(a)
                        if w: return w
            return None
        def out(e):
            """An iterator expression as an index."""
            e = _core(e); r = _ends(u, e)
            if r: return "0" if r[0] == "begin" else f"static_cast<int>({r[1]}.size())"
            if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in its: return e.spelling
            a = list(e.get_arguments()) if e.kind == K.CALL_EXPR else []
            t = u.text(e).strip()
            if e.kind == K.CALL_EXPR and e.spelling in ("operator+", "operator-") and len(a) == 2:
                o = e.spelling[-1]
                return f"{out(a[0])} {o} {num(a[1])}" if _is_it(a[0].type) else f"{num(a[0])} {o} {out(a[1])}"
            if e.kind == K.CALL_EXPR and e.spelling in ("operator++", "operator--") and a:
                s = e.spelling[-2:]; return f"{s}{out(a[0])}" if t.startswith(s) else f"{out(a[0])}{s}"
            if e.kind == K.CALL_EXPR and e.spelling in ("next", "prev") and a and u.text(e).lstrip().startswith("std::"):
                return f"{out(a[0])} {'+' if e.spelling == 'next' else '-'} {num(a[1]) if len(a) == 2 and u.text(a[1]) else '1'}"
            if e.kind == K.CALL_EXPR and e.spelling in _FINDS and where(e) and (c := library(e) or whole(e)): return f"static_cast<int>({c} - {where(e)}.begin())"
            raise Refuse(t)
        def whole(x):
            """V105: `std::min_element(v.begin(), v.end())`, which names none of our iterators."""
            return u.text(x).strip() if x.referenced is not None and not _mine(x.referenced, path) and all(_ends(u, _core(z)) for z in x.get_arguments() if u.text(z) and _is_it(z.type)) and not any(z.kind == K.LAMBDA_EXPR for z, _ in _walk(x)) else None
        def library(x):
            """V104: a call of the library that is given our iterators: `std::max_element(a, b)` is `std::max_element(v.begin() + a, v.begin() + b)`; stretches.py goes on from there."""
            a = list(x.get_arguments()); g = x.referenced
            if g is None or _mine(g, path) or x.kind != K.CALL_EXPR or x.spelling.startswith("operator") or not a or not u.text(a[0]) or u.text(a[0]) not in u.text(x): return None
            if not any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash in its for z, _ in _walk(x)): return None
            parts = []
            for z in a:
                t = u.text(z)
                if not t: continue
                if _is_it(z.type):
                    r = _ends(u, _core(z)); w = where(z)
                    if w is None: raise Refuse(u.text(x).strip())
                    parts.append(t if r else f"{w}.begin() + ({out(z)})")
                else: parts.append(num(z) if re.fullmatch(r"[\w.]+", t) else t if not any(q.kind == K.DECL_REF_EXPR and q.referenced is not None and q.referenced.hash in its for q, _ in _walk(z)) else num(z))
            head = u.src[x.extent.start.offset:a[0].extent.start.offset].decode()
            return head + ", ".join(parts) + ")" if re.fullmatch(r"(?:std::)?\w+(?:<[\w:]+>)?\s*\(\s*", head) else None
        def num(e):
            t = u.text(e).strip(); s = _strip(e)
            if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in its for x, _ in _walk(e)):
                c = _core(e)
                if c.kind == K.CALL_EXPR and c.spelling == "operator-" and all(_is_it(z.type) for z in c.get_arguments()): a = list(c.get_arguments()); return f"({out(a[0])} - ({out(a[1])}))"
                raise Refuse(t)
            return t if re.fullmatch(r"[\w.]+|\(.*\)", t, re.S) else f"({t})"
        def ranged(x):
            """`std::find(b, e, v) != e`, `std::accumulate(b, e, v)` and `std::count(b, e, v)` over a stretch of numbers."""
            neg = None
            if x.spelling in ("operator!=", "operator=="):
                z = list(x.get_arguments())
                if len(z) != 2 or not all(_is_it(q.type) for q in z): return None
                f, e = (_core(q) for q in z)
                if f.spelling != "find": f, e = e, f
                if f.kind != K.CALL_EXPR or f.spelling != "find" or len(list(f.get_arguments())) != 3 or re.sub(r"\s", "", u.text(e)) != re.sub(r"\s", "", u.text(list(f.get_arguments())[1])): return None
                neg = "" if cr._cmp_op(src, x) == "operator!=" else "!"; x = f
            elif x.spelling not in ("accumulate", "count"): return None
            a = list(x.get_arguments())
            if len(a) != 3 or not _is_it(a[0].type) or x.referenced is None or _mine(x.referenced, path): return None
            T = _vec_elem_of_it(a[0].type); E = a[0].type.get_canonical().get_template_argument_type(0).get_pointee()
            if T is None or not _scalar(E) or any(_ends(u, _core(q)) for q in a[:2]) and all(_ends(u, _core(q)) for q in a[:2]): return None
            v = where(a[0]); n = T.replace(" ", "_"); what = "has" if neg is not None else x.spelling
            A = x.type.get_canonical().spelling if what == "accumulate" else T
            F = f"topstack_{what}_{n}" + ("_" + A.replace(" ", "_") if A != T else "")
            made[F] = _RANGED[what].format(F=F, T=T, A=A)
            return f"{neg or ''}{F}({v}, {out(a[0])}, {out(a[1])}, {num(a[2])})"
        def deref(e): return f"{where(e)}[{out(e)}]"
        try:
            # which vector each one points into
            for _ in range(4):
                for h, v in its.items():
                    if h in home: continue
                    i = [k for k in _kids(v) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
                    w = where(i[-1]) if i else None
                    if w: home[h] = w
                for x, p in _walk(f):
                    if x.kind == K.CALL_EXPR and x.spelling == "operator=" and len(list(x.get_arguments())) == 2:
                        l, r = x.get_arguments(); l = _core(l)
                        if l.kind == K.DECL_REF_EXPR and l.referenced is not None and l.referenced.hash in its:
                            w = where(r)
                            if w and home.setdefault(l.referenced.hash, w) != w: raise Refuse("two vectors")
            if set(home) < set(its): raise Refuse("unknown vector")
            for v in {w for w in home.values()}:
                n = re.escape(v)
                b0 = _body(f).extent.start.offset; own = {x.location.offset - b0 for x, _ in _walk(f) if x.kind == K.VAR_DECL}      # V95: `const vector<int> l = f();` is where it starts
                # V104: only between the first and the last use of an iterator into it. (An erase, insert or assignment leaves the iterators before its place good, and the
                # others are not used by a correct program; after a swap they would follow the elements into the other vector.)
                used = [x.extent.start.offset for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in its and home[x.referenced.hash] == v] + [x.location.offset for x in its.values() if home[x.hash] == v]
                body = src[b0:_body(f).extent.end.offset].decode("latin-1")
                if any(min(used) < b0 + m.start() <= max(used) for m in re.finditer(rf"(?<![\w.]){n}\s*\.\s*swap\b|\bswap\s*\([^;]*\b{n}\b", body)): raise Refuse("the vector changes place")
                if any(m.start() not in own and min(used) < b0 + m.start() <= max(used) for m in re.finditer(rf"(?<![\w.]){n}\s*(?:\.\s*(?:erase|insert|assign)\b|=[^=])", body)): raise Refuse("the vector changes place")
            seen = set()
            def cut(e, t): edits.append((e.extent.start.offset, e.extent.end.offset, t)); seen.update(nid(x) for x, _ in _walk(e))
            def visit(x, p):
                if nid(x) in seen: return
                if x.kind == K.CXX_FOR_RANGE_STMT:             # not the iterators the compiler keeps for it
                    visit(_kids(x)[-1], x)
                    if any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash in its and z.spelling == u.text(z) for k in _kids(x)[:-1] for z, _ in _walk(k)): raise Refuse("range")
                    return
                if x.kind == K.DECL_STMT and any(k.hash in its for k in _kids(x)):
                    ds = _kids(x)
                    if not all(k.hash in its for k in ds): raise Refuse("mixed declaration")
                    parts = []
                    for k in ds:
                        i = [z for z in _kids(k) if z.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
                        if k.type.kind == TK.LVALUEREFERENCE: raise Refuse("reference")
                        parts.append(f"{k.spelling} = {out(i[-1]) if i and u.text(i[-1]).strip() and u.text(i[-1]).strip() != k.spelling else 0}")
                    e = x.extent.end.offset; edits.append((x.extent.start.offset, e, f"int {', '.join(parts)}" + (";" if src[e - 1:e] == b";" else ""))); seen.update(nid(z) for z, _ in _walk(x)); return
                if x.kind == K.MEMBER_REF_EXPR and _kids(x):
                    b = _strip(_kids(x)[0])
                    while b.kind == K.UNEXPOSED_EXPR and len(_kids(b)) == 1: b = _strip(_kids(b)[0])
                    if b.kind == K.CALL_EXPR and b.spelling == "operator->" and _is_it(list(b.get_arguments())[0].type):
                        a = list(b.get_arguments())[0]; edits.append((x.extent.start.offset, x.extent.end.offset - len(x.spelling), f"{deref(a)}.")); seen.update(nid(z) for z, _ in _walk(b)); return
                if x.kind == K.CALL_EXPR and x.referenced is not None:
                    a = list(x.get_arguments()); s = x.spelling
                    r = ranged(x)
                    if r: cut(x, r); return
                    if s in _ALGOS and (r := library(x)): cut(x, r); return
                    if s == "operator*" and len(a) == 1 and _is_it(a[0].type): cut(x, deref(a[0])); return
                    if s == "operator[]" and len(a) == 2 and _is_it(a[0].type): cut(x, f"{where(a[0])}[{out(a[0])} + {num(a[1])}]"); return
                    if s in CMP and len(a) == 2 and all(_is_it(z.type) for z in a):
                        op = s[8:]
                        if cr._cmp_op(src, x) in CMP: op = cr._cmp_op(src, x)[8:]
                        a.sort(key=lambda z: z.extent.start.offset)
                        e0, e1 = ((_ends(u, _core(z)) or ("", ""))[0] == "end" for z in a)      # an iterator is never past the end
                        if e1 and not e0: op = {"!=": "<", "==": ">="}.get(op, op)
                        elif e0 and not e1: op = {"!=": ">", "==": "<="}.get(op, op)
                        cut(x, f"{out(a[0])} {op} {out(a[1])}"); return
                    if s == "operator-" and len(a) == 2 and all(_is_it(z.type) for z in a): cut(x, f"({out(a[0])} - ({out(a[1])}))"); return
                    if s == "distance" and len(a) == 2 and all(_is_it(z.type) for z in a): cut(x, f"({out(a[1])} - ({out(a[0])}))"); return
                    if s in ("operator=", "operator+=", "operator-=") and a and _is_it(a[0].type): cut(x, f"{out(a[0])} {s[8:]} {out(a[1]) if s == 'operator=' else num(a[1])}"); return
                    if s in ("operator++", "operator--") and a and _is_it(a[0].type): cut(x, out(x)); return
                    if s == "advance" and len(a) == 2 and _is_it(a[0].type): cut(x, f"{out(a[0])} += {num(a[1])}"); return
                    g = x.referenced.canonical.hash
                    if g in u.defs and any(_is_it(z.type) for z in a):
                        if g != f.canonical.hash or not params:
                            if any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash in its for z, _ in _walk(x)): raise Refuse("handed on")
                            for k in x.get_children(): visit(k, x)
                            return
                        w = {where(z) for z in a if _is_it(z.type)}
                        if len(w) != 1: raise Refuse("two vectors")
                        t = u.text(x); o = x.extent.start.offset; cut(x, src[o:a[0].extent.start.offset].decode() + w.pop() + ", " + ", ".join(out(z) if _is_it(z.type) else u.text(z) for z in a) + ")"); return
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in its:
                    # handed to the library: `v.begin() + it`
                    q = u.up(x)
                    if q is not None and q.kind == K.CALL_EXPR and q.referenced is not None and not _mine(q.referenced, path) and q.referenced.kind != K.CONSTRUCTOR and not q.spelling.startswith("operator"):
                        cut(x, f"{home[x.referenced.hash]}.begin() + {x.spelling}"); return
                    raise Refuse("use")
                for k in x.get_children(): visit(k, x)
            visit(_body(f), f)
            if params:
                fs = [d for d, _ in _walk(u.tu.cursor) if d.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(d, path) and d.canonical.hash == f.canonical.hash]
                T = {_seq_of_it(q.type) for q in pit}
                if len(T) != 1 or None in T: raise Refuse("element type")
                T = T.pop()
                const = "const " if all("const" in q.type.get_canonical().get_template_argument_type(0).get_pointee().spelling for q in pit) or not re.search(r"(?:\*\s*\w+|\]|\w->\w+)\s*(?:[-+*/%&|^]?=[^=])|swap|sort|reverse|fill", u.text(_body(f))) else ""
                for d in fs:
                    a = list(d.get_arguments()); edits.append((a[0].extent.start.offset, a[0].extent.start.offset, f"{const}{T}& topstack_seq, "))
                    for q, z in zip(a, ps):
                        if z in pit: edits.append((q.extent.start.offset, q.extent.end.offset, f"int {z.spelling}"))
                for c, _ in _walk(u.tu.cursor):
                    if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.canonical.hash != f.canonical.hash or not _mine(c, path) or u.fn(c) is not None and u.fn(c).canonical.hash == f.canonical.hash: continue
                    a = list(c.get_arguments()); w = {(_ends(u, _core(z)) or (0, None))[1] for z in a if _is_it(z.type)}
                    if len(w) != 1 or None in w: raise Refuse("call")
                    w = w.pop(); edits.append((a[0].extent.start.offset, a[0].extent.start.offset, f"{w}, "))
                    for z in a:
                        if _is_it(z.type): edits.append((z.extent.start.offset, z.extent.end.offset, "0" if _ends(u, _core(z))[0] == "begin" else f"static_cast<int>({w}.size())"))
            made = {k: v for k, v in made.items() if (k + "(").encode() not in src}
            if made:
                first = min((g.extent.start.offset for g in u.fns), default=0)
                at = max((m.end() for m in re.finditer(rb"^[ \t]*#[ \t]*include[^\n]*\n", src, re.M) if m.end() <= first), default=0)
                edits.append((at, at, "".join(made.values())))
            _apply(path, src, in_order(edits))
            if not refused(path, src, flags, "iterators"): return 1
        except Refuse as e:
            if DEBUG: print(f"    [iterators] {f.spelling}: {e}", file=sys.stderr)
            continue
    return 0


def _vec_elem_of_it(t):
    c = t.get_canonical(); v = c.get_template_argument_type(1) if c.get_num_template_arguments() > 1 else None
    return _elem_text(v) if v is not None and _is_vec(v) else None


def _seq_of_it(t):
    c = t.get_canonical(); v = c.get_template_argument_type(1) if c.get_num_template_arguments() > 1 else None
    if v is not None and v.get_canonical().spelling.startswith("std::basic_string<char"): return "std::string"
    e = _vec_elem_of_it(t); return f"std::vector<{e}>" if e else None


def _call_args(t):
    """The top-level arguments of the call that is the whole of t, or None."""
    m = re.match(r"[\w:]+\s*\(", t)
    if not m or not t.rstrip().endswith(")"): return None
    return [x.strip() for x in cr._split_top(t[m.end():t.rstrip().rfind(")")])]


def element_loops(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits = u.src, []
    for c, p in _walk(u.tu.cursor):
        if p is None or p.kind != K.COMPOUND_STMT or not _mine(c, path) or c.kind not in (K.CALL_EXPR, K.UNEXPOSED_EXPR): continue
        t = u.text(c).strip(); m = re.match(r"(?:std::)?(ranges::)?(copy|for_each)\s*\(", t)
        if not m: continue
        a = _call_args(t)
        if a is None: continue
        if len(a) == 2: v, rest = a[0], a[1]
        elif len(a) == 3:
            b, e = (re.sub(r"\s", "", z) for z in a[:2])
            mb = re.fullmatch(r"(.+?)\.c?begin\(\)|(?:std::)?c?begin\((.+)\)", b); me = re.fullmatch(r"(.+?)\.c?end\(\)|(?:std::)?c?end\((.+)\)", e)
            if not mb or not me or (mb[1] or mb[2]) != (me[1] or me[2]): continue
            v, rest = mb[1] or mb[2], a[2]
        else: continue
        if not re.fullmatch(r"(?:\w+(?:\.|->))*\w+", v): continue
        lo, hi = _whole(u, c)
        if m[2] == "copy":
            o = re.fullmatch(r"(?:std::)?ostream_iterator\s*<\s*([\w: ]+?)\s*>\s*[({](.*)[)}]", rest, re.S)
            if not o: continue
            os = cr._split_top(o[2]); x = fresh(src, "x"); T = o[1]; amp = "const " if "string" in T else ""
            edits.append((lo, hi, f"for ({amp}{T}{'&' if amp else ''} {x} : {v}) {{ {os[0].strip()} << {x}{' << ' + os[1].strip() if len(os) > 1 else ''}; }}"))
        else:
            o = re.fullmatch(r"\[[^\]]*\]\s*\(\s*([^(),]+?)\s*\)\s*(?:mutable\s*)?(?:->\s*void\s*)?(\{.*\})", rest, re.S)
            if not o or re.search(r"\breturn\b", o[2]): continue
            edits.append((lo, hi, f"for ({o[1]} : {v}) {o[2]}"))
    if not edits: return 0
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "element_loops") else len(edits)


def text_choices(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits = u.src, []
    def pick(e):
        e = _strip(e)
        while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
        if e.kind != K.CONDITIONAL_OPERATOR: return None
        c, a, b = (_strip(z) for z in _kids(e))
        def lit(z):
            while z.kind == K.UNEXPOSED_EXPR and len(_kids(z)) == 1: z = _strip(_kids(z)[0])
            return z.kind == K.STRING_LITERAL or pick(z) is not None
        return (u.text(c), a, b) if lit(a) or lit(b) else None
    for c, p in _walk(u.tu.cursor):
        if p is None or p.kind != K.COMPOUND_STMT or not _mine(c, path): continue
        s = _strip(c); ind = _indent_at(src, c.extent.start.offset)
        if s.kind == K.CALL_EXPR and s.spelling == "operator<<":
            ok, ops = cr._chain_operands(s)
            if not ok or not any(pick(o) for o in ops): continue
            x = s
            while x.kind == K.CALL_EXPR and x.spelling == "operator<<": x = _strip(list(x.get_arguments())[0])
            head = u.text(x); out, run = [], []
            def flush():
                if run: out.append(f"{head} << {' << '.join(run)};"); run.clear()
            def show(o, ind):
                q = pick(o)
                if q is None: return f"{ind}{head} << {u.text(o)};"
                return f"{ind}if ({q[0]}) {{\n{show(q[1], ind + '    ')}\n{ind}}} else {{\n{show(q[2], ind + '    ')}\n{ind}}}"
            for o in ops:
                if pick(o): flush(); out.append(show(o, ind).lstrip())
                else: run.append(u.text(o))
            flush(); edits.append((*_whole(u, c), f"\n{ind}".join(out)))
        elif s.kind == K.CALL_EXPR and s.spelling == "printf":
            a = list(s.get_arguments()); q = [(i, pick(o)) for i, o in enumerate(a) if pick(o)]
            if len(q) != 1 or not all(no_effects(o) for o in a[1:]): continue
            i, (cond, x, y) = q[0]; T = [u.text(o) for o in a]; f = src[s.extent.start.offset:a[0].extent.start.offset].decode()
            one = lambda z: f + ", ".join(T[:i] + [u.text(z)] + T[i + 1:]) + ");"
            edits.append((*_whole(u, c), f"if ({cond}) {{\n{ind}    {one(x)}\n{ind}}} else {{\n{ind}    {one(y)}\n{ind}}}"))
    if not edits: return 0
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "text_choices") else len(edits)


def text_values(path, flags):
    """`return c ? "a" : "b";`, `s += c ? "1" : "0";` and `std::string s = c ? "a" : "b";` choose with an if."""
    done = 0
    while done < 40:
        u = Unit(path, flags)
        if u.errs: return done
        src, edit = u.src, None
        for c, p in _walk(u.tu.cursor):
            if c.kind != K.CONDITIONAL_OPERATOR or not _mine(c, path) or u.fn(c) is None: continue
            ks = _kids(c)
            def lit(z):
                z = _strip(z)
                while z.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(z)) == 1: z = _strip(_kids(z)[0])
                return z.kind == K.STRING_LITERAL or z.kind == K.CONDITIONAL_OPERATOR and any(lit(q) for q in _kids(z)[1:])
            if not (lit(ks[1]) or lit(ks[2])): continue
            st = u.stmt(c)
            if st is None or u.maybe(c, st) or st.kind == K.IF_STMT: continue
            lo, hi = st.extent.start.offset, _semi_end(src, st.extent.end.offset); ind = _indent_at(src, lo); cond = u.text(ks[0])
            x = c; q = u.parent.get(nid(x))
            while q is not None and q.kind in (K.PAREN_EXPR, K.UNEXPOSED_EXPR): x, q = q, u.parent.get(nid(q))
            o0, o1 = x.extent.start.offset, x.extent.end.offset
            if src[o0:o0 + 1] != b"(" and src[o0 - 1:o0] == b"(" and src[o1:o1 + 1] == b")" and False: o0, o1 = o0 - 1, o1 + 1
            if st.kind == K.DECL_STMT:
                v = _kids(st)[0]; T = v.type.get_canonical()
                if len(_kids(st)) != 1 or v.kind != K.VAR_DECL or src[v.location.offset + len(v.spelling):o0].strip() != b"=" or o1 != v.extent.end.offset: continue
                if not re.match(r"(const )?std::basic_string<char", T.spelling):
                    if T.kind != TK.POINTER or T.get_pointee().get_canonical().kind != TK.CHAR_S: continue
                    if any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash == v.hash and (u.up(z) is None or u.up(z).spelling != "operator<<") for z, _ in _walk(u.fn(c))): continue
                new = f"std::string {v.spelling};\n{ind}if ({cond}) {{\n{ind}    {v.spelling} = {u.text(ks[1])};\n{ind}}} else {{\n{ind}    {v.spelling} = {u.text(ks[2])};\n{ind}}}"
            else:
                if not no_effects(ks[0]) or st.kind not in (K.RETURN_STMT, K.CALL_EXPR, K.UNEXPOSED_EXPR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.BINARY_OPERATOR): continue
                if "cout" in u.text(st) or any(z.kind == K.CALL_EXPR and z.referenced is not None and z.referenced.canonical.hash in u.defs and not (o0 <= z.extent.start.offset < o1) for z, _ in _walk(st)): continue
                one = lambda b: src[lo:o0].decode() + u.text(b) + src[o1:hi].decode()
                if st.kind == K.RETURN_STMT: new = f"if ({cond}) {{\n{ind}    {one(ks[1])}\n{ind}}}\n{ind}{one(ks[2])}"
                else: new = f"if ({cond}) {{\n{ind}    {one(ks[1])}\n{ind}}} else {{\n{ind}    {one(ks[2])}\n{ind}}}"
            _apply(path, src, [(lo, hi, new)])
            if refused(path, src, flags, "text_values"): continue
            edit = True; done += 1; break
        if not edit: return done
    return done


def const_vectors(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits, fills = u.src, [], []
    m = next((f for f in u.fns if f.spelling == "main"), None)
    if m is None: return 0
    gs = [c for c in u.tu.cursor.get_children() if c.kind == K.VAR_DECL and _mine(c, path)]
    for v in gs:
        if not _is_vec(v.type) or v.type.kind == TK.LVALUEREFERENCE: continue
        T = _elem_text(v.type); init = src[v.location.offset + len(v.spelling):v.extent.end.offset].decode().strip()
        e = re.fullmatch(r"=?\s*(\{.*\})", init, re.S)
        n = re.fullmatch(r"\((.*)\)", init, re.S); na = cr._split_top(n[1]) if n else []
        if T is None or T.startswith("std::vector") or v.storage_class == cl.StorageClass.EXTERN: continue
        if n and len(na) in (1, 2) and _scalar(v.type.get_canonical().get_template_argument_type(0)) and not re.search(r"begin|end\b", n[1]):
            made = f"{v.spelling}.assign({na[0].strip()}, {na[1].strip() if len(na) == 2 else cr._zero(v.type.get_canonical().get_template_argument_type(0))});"
        elif e and len(cr._split_top(e[1][1:-1])) <= 256: made = f"{v.spelling} = {e[1]};"
        else: continue
        if any(g.hash != v.hash and re.search(rf"\b{v.spelling}\b", u.text(g)) for g in gs): continue
        if any(x.kind == K.VAR_DECL and x.spelling == v.spelling and x.hash != v.hash for x, _ in _walk(m)): continue
        edits.append((v.extent.start.offset, v.extent.end.offset, f"static std::vector<{T}> {v.spelling}")); fills.append(made)
    if not edits: return 0
    b = _body(m).extent.start.offset + 1
    edits.append((b, b, "".join(f"\n    {x}" for x in fills)))
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "const_vectors") else len(fills)


PADDED = """// what std::setw(n) puts in front of a text
static std::string topstack_padded(const std::string& s, int n) {
    std::string t;
    int k = static_cast<int>(s.size());
    while (k < n) { t += ' '; k = k + 1; }
    t += s;
    return t;
}
"""


SHOWN = "std::string topstack_shown(double x, int digits, bool fixed);\n\n"


def shown_numbers(path, flags):
    """V104: what string_streams and strs left of `topstack_shown`: nothing when each call became an append_double, else its body."""
    src = path.read_bytes(); m = re.search(rb"(?:static )?(?:std::string|topstack::Str) topstack_shown\(double x, int digits, bool fixed\);\n*", src)
    if not m: return 0
    calls = src.count(b"topstack_shown(") > 1
    if calls and b"topstack::Str" in m[0]: new = b"static topstack::Str topstack_shown(double x, int digits, bool fixed) {\n    topstack::Str s;\n    s.append_double(x, digits, fixed);\n    return s;\n}\n\n"
    else: new = b"static std::string topstack_shown(double x, int digits, bool fixed) {\n    char b[400];\n    int n = std::snprintf(b, sizeof b, fixed ? \"%.*f\" : \"%.*g\", digits, x);\n    return std::string(b, n);\n}\n\n" if calls else b""
    src2 = src[:m.start()] + new + src[m.end():]
    if calls and b"#include <cstdio>" not in src2: src2 = b"#include <cstdio>\n" + src2
    path.write_bytes(src2)
    return 0 if refused(path, src, flags, "shown_numbers") else 1


# V105: a whole number as a stream shows it after std::hex or std::oct
BASED = """static std::string topstack_{w}(unsigned long long n, bool up) {{
    char d[22] = {{}};
    int k = 22;
    while (k > 0 && (n > 0 || k == 22)) {{
        int r = static_cast<int>(n % {b});
        char c = static_cast<char>('0' + r);
        if (r > 9) {{ if (up) {{ c = static_cast<char>('A' + r - 10); }} else {{ c = static_cast<char>('a' + r - 10); }} }}
        k = k - 1;
        d[k] = c;
        n = n / {b};
    }}
    std::string t;
    while (k < 22) {{ char c = d[k]; t += c; k = k + 1; }}
    return t;
}}
"""
FILLED = """static std::string topstack_filled(const std::string& s, int w, char f) {
    std::string t;
    int k = static_cast<int>(s.size());
    while (k < w) { t += f; k = k + 1; }
    t += s;
    return t;
}
"""
_STATE = re.compile(r"(?:std\s*::\s*)?(?:(hex|oct|dec)|(uppercase|nouppercase)|setfill\s*\(\s*('(?:\\.|[^'\\])+')\s*\))")


def _set(t):
    """(what it sets, to what) of a manipulator that stays in force."""
    m = _STATE.fullmatch(t.strip()); return None if not m else ("base", m[1]) if m[1] else ("up", "true" if m[2] == "uppercase" else "false") if m[2] else ("fill", m[3])


def _states(u, f, v):
    """For each `s << a << b` on the stream v, in order: what std::hex, std::uppercase and std::setfill are when it starts, None where that depends on the way there."""
    chains, home = [], None
    for x, _ in _walk(_body(f)):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
        top = u.up(x); last = None
        while top is not None and top.kind == K.CALL_EXPR and top.spelling == "operator<<": last, top = top, u.up(top)
        if last is None: continue
        ops, y = [], last
        while _strip(y).kind == K.CALL_EXPR and _strip(y).spelling == "operator<<": a = list(_strip(y).get_arguments()); ops.insert(0, u.text(a[1])); y = a[0]
        chains.append((x.extent.start.offset, top is not None and top.extent.start.offset == (home := home or u.parent[nid(u.parent[nid(v)])]).extent.start.offset, [s for s in map(_set, ops) if s]))
    out = {}
    for i, (at, _, _) in enumerate(chains):
        out[at] = {}
        for what, first in (("base", "dec"), ("up", "false"), ("fill", "' '")):
            sure = first; since = -1
            for j in range(i):
                if chains[j][1] and (got := [b for a, b in chains[j][2] if a == what]): sure, since = got[-1], j
            others = {b for j, (_, top, sets) in enumerate(chains) for a, b in sets if a == what and j != since and (j > since and j != i or j == i and not chains[i][1]) and (not chains[i][1] or j < i)}
            out[at][what] = sure if others <= {sure} else None
    return out


def string_streams(path, flags):
    """A local std::ostringstream that only ever has text, characters and whole numbers put in it, and is read
    with str(), is a std::string added to."""
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits, n = u.src, [], 0
    INT = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT)
    for f in u.fns:
        for v, p in _walk(_body(f)):
            if v.kind != K.VAR_DECL or v.type.get_canonical().spelling not in ("std::basic_ostringstream<char>", "std::basic_stringstream<char>") or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
            if src[v.location.offset + len(v.spelling):v.extent.end.offset].strip() not in (b"", b'("")'): continue
            ed = [(*_whole(u, p), f"std::string {v.spelling};")]; ok = True; done = set(); padded = False; real = False
            D, F = f"{v.spelling}_digits", f"{v.spelling}_fixed"; states = _states(u, f, v); helpers = set()
            for x, _ in _walk(_body(f)):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash or x.extent.start.offset in done: continue
                q = u.up(x)
                if q is not None and q.kind == K.MEMBER_REF_EXPR and q.spelling == "str":
                    c = u.up(q)
                    if c is None or c.kind != K.CALL_EXPR: ok = False; break
                    a = [z for z in c.get_arguments() if u.text(z)]
                    if not a: ed.append((c.extent.start.offset, c.extent.end.offset, v.spelling)); continue
                    if u.is_stmt(c) and u.text(a[0]).strip() in ('""', "std::string()"): ed.append((*_whole(u, c), f"{v.spelling}.clear();")); continue
                    ok = False; break
                top = q; ops = []
                while top is not None and top.kind == K.CALL_EXPR and top.spelling == "operator<<" and not u.is_stmt(top): top = u.up(top)
                if top is None or top.kind != K.CALL_EXPR or top.spelling != "operator<<": ok = False; break
                y = top
                while _strip(y).kind == K.CALL_EXPR and _strip(y).spelling == "operator<<":
                    a = list(_strip(y).get_arguments()); ops.insert(0, a[1]); y = a[0]
                if u.text(y).strip() != v.spelling: ok = False; break
                out, wide = [], None; now = states.get(x.extent.start.offset, {"base": "dec", "up": "false", "fill": "' '"})
                def whole(k, t):
                    """A whole number as the stream shows it, None when that is not sure."""
                    if now["base"] == "dec": return f"std::to_string({t})"
                    if now["base"] is None or now["up"] is None: return None
                    helpers.add(now["base"]); U = {TK.INT: "unsigned int", TK.SHORT: "unsigned short"}.get(k.kind); return f"topstack_{now['base']}(static_cast<unsigned long long>({f'static_cast<{U}>({t})' if U else t}), {now['up']})"
                for o in ops:
                    if (s_ := _set(u.text(o))): now[s_[0]] = s_[1]; continue
                    z = _strip(o); w = re.fullmatch(r"(?:std\s*::\s*)?(setw|setfill)\s*\((.*)\)", u.text(o).strip(), re.S)       # V95
                    if w and w[1] == "setw": wide = w[2]; continue
                    if w: ok = False; break
                    q_ = re.fullmatch(r"(?:std\s*::\s*)?(?:(fixed|defaultfloat)|setprecision\s*\(\s*(\w+)\s*\))", u.text(o).strip())                      # V104: numbers with a point
                    if q_ and (q_[1] or no_effects(o) or re.fullmatch(r"\w+", q_[2])): real = True; out.append(f"{F} = {'true' if q_[1] == 'fixed' else 'false'};" if q_[1] else f"{D} = {q_[2]};"); continue
                    while z.kind == K.UNEXPOSED_EXPR and len(_kids(z)) == 1: z = _strip(_kids(z)[0])
                    k = z.type.get_canonical(); s = re.sub(r"^const ", "", k.spelling); t = u.text(o)
                    if wide is not None:
                        x_ = t if s == "std::basic_string<char>" else f"std::string({t})" if z.kind == K.STRING_LITERAL else whole(k, t) if k.kind in INT else f"topstack_shown({t}, {D}, {F})" if k.kind in (TK.DOUBLE, TK.FLOAT) else None
                        real = real or k.kind in (TK.DOUBLE, TK.FLOAT)
                        if x_ is None or now["fill"] is None: ok = False; break
                        if now["fill"] != "' '": helpers.add("fill"); out.append(f"{v.spelling} += topstack_filled({x_}, {wide}, {now['fill']});"); wide = None; continue
                        out.append(f"{v.spelling} += topstack_padded({x_}, {wide});"); wide = None; padded = True; continue
                    if s in ("char", "std::basic_string<char>") or z.kind == K.STRING_LITERAL or k.kind == TK.POINTER and "char" in s: out.append(f"{v.spelling} += {t};")
                    elif k.kind in INT:
                        if (w_ := whole(k, t)) is None: ok = False; break
                        out.append(f"{v.spelling} += {w_};")
                    elif k.kind in (TK.DOUBLE, TK.FLOAT): real = True; out.append(f"{v.spelling} += topstack_shown({t}, {D}, {F});")
                    elif k.kind == TK.BOOL: out.append(f"{v.spelling} += std::to_string(static_cast<int>({t}));")
                    elif t.strip() in ("std::endl", "endl"): out.append(f"{v.spelling} += '\\n';")
                    else: ok = False; break
                if not ok: break
                done.add(x.extent.start.offset); lo, hi = _whole(u, top); ed.append((lo, hi, f"\n{_indent_at(src, lo)}".join(out)))
            if ok and real and (re.search(rf"\b(?:{D}|{F})\b", src.decode(errors="replace"))): ok = False
            if ok:
                if real: ed[0] = (ed[0][0], ed[0][1], ed[0][2] + f" int {D} = 6; bool {F} = false;")
                if real and b"topstack_shown(" not in src:
                    from common_forms import _before_functions
                    o = _before_functions(u.tu, path); edits.append((o, o, SHOWN))
                edits += ed; n += 1
                for h in sorted(helpers):
                    from common_forms import _before_functions
                    text = FILLED if h == "fill" else BASED.format(w=h, b=16 if h == "hex" else 8)
                    if text[:30].encode() not in src: o = _before_functions(u.tu, path); edits.append((o, o, text))
                if padded and b"topstack_padded(" not in src:
                    from common_forms import _before_functions
                    o = _before_functions(u.tu, path); edits.append((o, o, PADDED))
    if not edits: return 0
    if b"#include <string>" not in src: edits.append((0, 0, "#include <string>\n"))
    _apply(path, src, list(dict.fromkeys(edits)))
    return 0 if refused(path, src, flags, "string_streams") else n


_SPEC = re.compile(r"%(?:%|[-+ #0]*(?:\*|\d+)?(?:\.(?:\*|\d+))?(?:hh|h|ll|l|z|j|t|L)?[a-zA-Z])")


def printf_strings(path, flags):
    """`printf("%d: %s\\n", n, s.c_str());` prints the string as a string: the text before it, `std::cout << s;`, the
    text after it. Both go to the same stream (unless the program untied them)."""
    u = Unit(path, flags)
    if u.errs or b"sync_with_stdio" in u.src: return 0
    src, edits = u.src, []
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "printf" or not _mine(c, path) or not u.is_stmt(c): continue
        a = list(c.get_arguments()); f = u.text(a[0]).strip() if a else ""
        if not re.fullmatch(r'(?:"(?:\\.|[^"\\])*"\s*)+', f) or not all(no_effects(x) or u.text(x).rstrip().endswith(".c_str()") for x in a[1:]): continue
        f = re.sub(r'"\s*"', "", f[1:-1].strip() if False else f)[1:-1]
        parts, pos, i, run, hit = [], 0, 1, [], False
        ok = True; seg = 0
        for m in _SPEC.finditer(f):
            if m[0] == "%%": continue
            if "*" in m[0] or i >= len(a): ok = False; break
            t = u.text(a[i]).strip()
            s = re.fullmatch(r"((?:\w+(?:\.|->)|\w+\[[^\[\]]*\]\.?)*\w*(?:\[[^\[\]]*\])?)\.c_str\(\)", t)
            if m[0] == "%s" and s:
                if f[seg:m.start()]: parts.append(f"printf(\"{f[seg:m.start()]}\"{''.join(', ' + r for r in run)});")
                parts.append(f"std::cout << {s[1]};"); run = []; seg = m.end(); hit = True
            else: run.append(t)
            i += 1
        if not ok or not hit or i != len(a): continue
        if f[seg:]: parts.append(f"printf(\"{f[seg:]}\"{''.join(', ' + r for r in run)});")
        lo, hi = _whole(u, c); edits.append((lo, hi, f"\n{_indent_at(src, lo)}".join(parts)))
    if not edits: return 0
    if b"<iostream>" not in src: edits.append((0, 0, "#include <iostream>\n"))
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "printf_strings") else len(edits)


def index_calls(path, flags):
    """`x = a[f(k)];` works out f(k) first: `int i = f(k); x = a[i];`."""
    done = 0
    while done < 60:
        u = Unit(path, flags)
        if u.errs: return done
        src, hit = u.src, False
        for c, p in _walk(u.tu.cursor):
            if not (c.kind == K.ARRAY_SUBSCRIPT_EXPR or c.kind == K.CALL_EXPR and c.spelling == "operator[]" and _is_seq(list(c.get_arguments())[0].type)) or not _mine(c, path) or u.fn(c) is None: continue
            i = _kids(c)[1] if c.kind == K.ARRAY_SUBSCRIPT_EXPR else list(c.get_arguments())[1]
            fs = [x for x, _ in _walk(i) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in u.defs]
            if not fs: continue
            st = u.stmt(c)
            if st is None or u.maybe(c, st): continue
            part = _kids(st)[0] if st.kind == K.IF_STMT else st
            others = [x for x, _ in _walk(part) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in u.defs and not (i.extent.start.offset <= x.extent.start.offset < i.extent.end.offset)]
            if others or st.kind == K.IF_STMT and any(x.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR,) for x, _ in _walk(part)): continue
            t = fresh(src, "i"); o = st.extent.start.offset; ty = "int" if i.type.get_canonical().kind != TK.ULONG or True else "int"
            _apply(path, src, [(o, o, f"int {t} = static_cast<int>({u.text(i)});\n{_indent_at(src, o)}" if _strip(i).type.get_canonical().kind != TK.INT else f"int {t} = {u.text(i)};\n{_indent_at(src, o)}"), (i.extent.start.offset, i.extent.end.offset, t)])
            if refused(path, src, flags, "index_calls"): continue
            hit = True; done += 1; break
        if not hit: return done
    return done


_AS_VECTOR = {"push_front", "erase", "push_back", "emplace_back", "size", "empty", "clear", "front", "back", "begin", "end", "cbegin", "cend", "pop_back", "sort", "reverse", "assign", "resize"}


def _at_place(u, m):
    """The change m of a list keeps no iterator over it: `l.push_front(x);`, `it = l.erase(it);`, `l.erase(l.begin());`, `l.erase(it); break;`"""
    c = u.up(m); f = u.fn(m)
    if c is None or c.kind != K.CALL_EXPR or f is None: return False
    kept = {x.hash: x for x, _ in _walk(f) if x.kind == K.VAR_DECL and re.search(r"_List_(?:const_)?iterator|_Deque_iterator", x.type.get_canonical().spelling) and not x.spelling.startswith("__")}
    v = u.text(_kids(m)[0]).strip(); given = {}                                       # what each of them is set to: one that never saw this list does not matter
    for x, _ in _walk(f):
        if x.kind == K.VAR_DECL and x.hash in kept: given.setdefault(x.hash, []).append(u.text(x))
        if x.kind == K.CALL_EXPR and x.spelling == "operator=":
            l = _core(list(x.get_arguments())[0])
            if l.kind == K.DECL_REF_EXPR and l.referenced is not None and l.referenced.hash in kept: given.setdefault(l.referenced.hash, []).append(u.text(x))
    at = m.extent.start.offset; alive = lambda x: x.location.offset < at and any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == x.hash and y.extent.start.offset > at for y, _ in _walk(f))
    if m.spelling == "push_front" or re.sub(r"\s", "", u.text(u.up(m))).endswith(".begin())"): kept = {h: x for h, x in kept.items() if alive(x)}
    kept = {h: x for h, x in kept.items() if any(re.search(rf"(?<![\w.]){re.escape(v)}\b", t) for t in given[h])}
    if m.spelling == "push_front": return u.is_stmt(c) and not kept
    a = [x for x in c.get_arguments() if u.text(x)]
    if len(a) != 1: return False
    t, p = re.sub(r"\s", "", u.text(a[0])), u.up(c)
    if u.is_stmt(c):
        if re.fullmatch(r"[\w.]+\.begin\(\)", t): return not kept
        ks = _kids(u.up(c)); i = next((i for i, x in enumerate(ks) if x.extent.start.offset <= c.extent.start.offset < x.extent.end.offset), None)
        return re.fullmatch(r"\w+", t) is not None and len(kept) == 1 and i is not None and i + 1 < len(ks) and ks[i + 1].kind in (K.BREAK_STMT, K.RETURN_STMT)
    return re.fullmatch(r"\w+", t) is not None and p is not None and p.kind == K.CALL_EXPR and p.spelling == "operator=" and u.is_stmt(p) and u.text(list(p.get_arguments())[0]).strip() == t and len(kept) == 1


def lists_as_vectors(path, flags):
    """V75: a std::list or std::deque that is only added to at the end, walked, sorted and read is a std::vector. One
    with elements put in or taken out elsewhere stays, and so does one whose iterators or element addresses are kept
    across a change (they stay good in a list, not in a vector)."""
    u = Unit(path, flags)
    if u.errs: return 0
    src = u.src
    pat = re.compile(r"(?<![\w:])(?:std::)?(list|deque)\s*<")
    kind = lambda t: (re.match(r"(?:const )?std::(?:__cxx11::)?(list|deque)<", (t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t).get_canonical().spelling) or [None, None])[1]
    bad, any_ = set(), set()
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL, K.FUNCTION_DECL, K.CXX_METHOD):
            t = c.result_type if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) else c.type; k = kind(t)
            if k: any_.add(k)
            for q in ("list", "deque"):
                if re.search(rf"std::(?:__cxx11::)?{q}<", t.get_canonical().spelling) and k != q and "iterator" not in t.get_canonical().spelling: bad.add(q)      # inside another type
            if c.kind == K.VAR_DECL and re.search(r"_List_(const_)?iterator|_Deque_iterator", c.type.get_canonical().spelling):
                q = "list" if "_List" in c.type.get_canonical().spelling else "deque"; f = u.fn(c)
                if f is None or re.search(r"\.\s*(push_back|emplace_back|pop_back|clear|sort|reverse|assign|resize)\s*\(", u.text(_body(f))) and p.kind == K.DECL_STMT and (u.parent.get(nid(p)) is None or u.parent[nid(p)].kind != K.FOR_STMT): bad.add(q)
            if c.kind == K.VAR_DECL and c.type.kind == TK.LVALUEREFERENCE and p.kind == K.DECL_STMT and _kids(c) and any(kind(x.type) for x, _ in _walk(c) if x.hash != c.hash) and not kind(c.type): bad |= {"list", "deque"}
        if c.kind == K.MEMBER_REF_EXPR and _kids(c) and kind(_kids(c)[0].type):
            q = kind(_kids(c)[0].type)
            if c.spelling not in _AS_VECTOR: bad.add(q)
            if c.spelling in ("push_front", "erase") and not _at_place(u, c): bad.add(q)      # V104: at the front, or `it = l.erase(it);`
            if c.spelling in ("sort", "reverse") and (u.up(c) is None or u.up(c).kind != K.CALL_EXPR or [a for a in u.up(c).get_arguments() if u.text(a)] or not u.is_stmt(u.up(c))): bad.add(q)
        if c.kind in (K.TEMPLATE_REF, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) and c.kind != K.TEMPLATE_REF and kind(c.underlying_typedef_type): bad.add(kind(c.underlying_typedef_type))
        if c.kind == K.UNARY_OPERATOR and u.text(c).startswith("&") and _kids(c) and any(kind(x.type) for x, _ in _walk(c)): bad |= {"list", "deque"}
    go = any_ - bad
    if not go or any(u.templates and re.search(rf"\b{q}\s*<", u.text(t)) for t in u.templates for q in go): return 0
    edits, text = [], src.decode("latin-1")
    code = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|#[^\n]*', lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)
    for m in pat.finditer(code):
        if m[1] in go: edits.append((m.start(), m.end(), "std::vector<"))
    for c, _ in _walk(u.tu.cursor):
        if c.kind == K.CALL_EXPR and _mine(c, path) and c.spelling in ("sort", "reverse") and _kids(c) and _strip(_kids(c)[0]).kind == K.MEMBER_REF_EXPR and kind(_kids(_strip(_kids(c)[0]))[0].type) in go:
            v = u.text(_kids(_strip(_kids(c)[0]))[0]); f = "stable_sort" if c.spelling == "sort" else "reverse"
            edits.append((c.extent.start.offset, c.extent.end.offset, f"std::{f}({v}.begin(), {v}.end())"))
    for c, _ in _walk(u.tu.cursor):
        if c.kind == K.CALL_EXPR and _mine(c, path) and c.spelling == "push_front" and _kids(c) and _strip(_kids(c)[0]).kind == K.MEMBER_REF_EXPR and kind(_kids(_strip(_kids(c)[0]))[0].type) in go:
            o = _kids(_strip(_kids(c)[0]))[0]; q = o.extent.end.offset; k = src.index(b"(", q); edits.append((q, k + 1, f".insert({u.text(o)}.begin(), "))
    edits += [(0, 0, f"#include <{h}>\n") for h in ("vector", "algorithm") if f"#include <{h}>".encode() not in src]
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "lists_as_vectors") else len(go)


def called_ranges(path, flags):
    """A range for over a GrowBuf whose body calls the program's functions counts an index: the checked range for
    keeps to simple bodies."""
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits = u.src, []
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT: continue
        m = re.match(r"for\s*\(\s*(?:const\s+)?((?:\w+::)*\w+(?: \w+)*?)(\s*&\s*|\s+)(\w+)\s*:\s*((?:\w+(?:\.|->))*\w+)\s*\)", u.text(c)); b = _kids(c)[-1]
        r = next((x for x in _kids(c) if "topstack::GrowBuf<" in x.type.get_canonical().spelling), None)
        if not m or r is None or "&" in m[2] or b.kind != K.COMPOUND_STMT or m[1] == "auto": continue
        if not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in u.defs for x, _ in _walk(b)): continue
        if re.search(rf"\b{re.escape(m[4])}\s*\.\s*(push|truncate|clear)\b", u.text(b)): continue
        i = fresh(src, "i"); o = c.extent.start.offset
        edits.append((o, o + len(m[0].encode()), f"int {i} = 0;\n{_indent_at(src, o)}while ({i} < static_cast<int>({m[4]}.size()))"))
        edits.append((b.extent.start.offset + 1, b.extent.start.offset + 1, f" {m[1]} {m[3]} = {m[4]}[{i}]; {i} = {i} + 1;"))
    if not edits: return 0
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "called_ranges") else len(edits) // 2


def pushed_text(path, flags):
    """`v.push("fig")` into a buffer of strings, or of structs with a string in them, names the string first."""
    u = Unit(path, flags)
    if u.errs or b"topstack::Str" not in u.src: return 0
    src, edits, n = u.src, [], 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "push" or not _mine(c, path) or not _kids(c) or "topstack::GrowBuf<" not in " ".join(x.type.get_canonical().spelling for x in _kids(_kids(c)[0])[:1]): continue
        st = u.stmt(c)
        if st is None or u.maybe(c, st): continue
        a = [x for x in c.get_arguments()]
        lits = [x for z in a for x, _ in _walk(z) if x.kind == K.STRING_LITERAL and u.text(x).startswith('"')]
        if not lits: continue
        o = st.extent.start.offset; ind = _indent_at(src, o); pre = ""
        for x in lits:
            lo, hi = x.extent.start.offset, x.extent.end.offset
            m = re.search(rb"static_cast<topstack::Str>\(\s*$|topstack::Str\s*[({]\s*$", src[max(0, lo - 48):lo])
            if m and src[hi:hi + 1] in (b")", b"}"): lo -= len(m[0]); hi += 1
            t = fresh(src, "s"); pre += f"topstack::Str {t} = {u.text(x)};\n{ind}"; edits.append((lo, hi, t)); n += 1
        edits.append((o, o, pre))
    if not edits: return 0
    _apply(path, src, in_order(edits))
    return 0 if refused(path, src, flags, "pushed_text") else n

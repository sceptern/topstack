"""V102: more uses of a two-dimensional vector that flat_matrices (array_rewrites.py) can read: a matrix whose rows all have one length becomes one buffer.

Written first in the words that flat_matrices knows (`m[i][j]`, `m.size()`, `m[i].size()`, `m.assign(r, std::vector<T>(c, x))`):
  a loop over the rows              for (const auto& row : m) f(row[0]);           for (int i = 0; i < (int)m.size(); i++) f(m[i][0]);
  a loop over a row                 for (int x : m[i]) s += x;                     for (int j = 0; j < (int)m[i].size(); j++) { int x = m[i][j]; s += x; }
  a row that is only read by f      f(m[i]);                                       a copy of the row, and f(row)
  a new matrix put in a variable    m = std::vector<std::vector<T>>(r, std::vector<T>(c));     m.assign(r, std::vector<T>(c));
  a matrix made for a call          show(times(a, b));                             std::vector<std::vector<T>> t = times(a, b); show(t);
  the last row, a row copied        m.back()[0];  std::vector<T> t = m[i];  m[i] = m[k];  m[k] = t;
  swapped rows                      std::swap(m[i], m[j]);                         their elements, one by one
Kept only for the matrices that flat_matrices then takes (rows of different lengths have a form of their own, rows.py)."""
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _strip, _apply, _mine, _indent_at, _parse, _semi_end
from array_rewrites import Unit, refused, fresh, no_effects, nid, key, ref, _whole, _vec_of, _elem2, in_order, overlaps

TK = cl.TypeKind
PLACE = r"(?:this->)?\w+(?:(?:\.|->)\w+)*"
GROWS = ("push_back", "emplace_back", "pop_back", "resize", "assign", "clear", "insert", "erase", "swap")


def _matrix(t):
    """The number type T when t is a std::vector<std::vector<T>> (or a reference to one)."""
    c = t.get_canonical()
    if c.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): c = c.get_pointee().get_canonical()
    return _elem2(t) if re.sub(r"^const ", "", c.spelling).startswith("std::vector<std::vector<") else None


def _core(e):
    e = _strip(e)
    while e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
    return e


def _place(u, e):
    """The matrix that the expression e names (its text), if it is a variable or a field."""
    e = _core(e); t = u.text(e).strip()
    return t if e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _matrix(e.type) and re.fullmatch(PLACE, t) else None


def _row(u, e):
    """(matrix, index text) when e is `m[i]`, a row."""
    e = _core(e)
    if e.kind != K.CALL_EXPR or e.spelling != "operator[]": return None
    a = list(e.get_arguments()); m = _place(u, a[0]) if len(a) == 2 else None
    return (m, u.text(a[1]).strip()) if m and no_effects(a[1]) else None


def _names(t): return set(re.findall(r"[A-Za-z_]\w*", t))


def _steady(u, body, words):
    """Code in body declares no variable called like one of words, and assigns none of them (nor changes how many elements one has)."""
    for x, _ in _walk(body):
        if x.kind in (K.VAR_DECL, K.PARM_DECL) and x.spelling in words: return False
        t = None
        if x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or x.kind == K.BINARY_OPERATOR and u.op(x) == "=" or x.kind == K.UNARY_OPERATOR and re.match(r"\+\+|--|&|.*(?:\+\+|--)$", u.text(x), re.S): t = u.text(_kids(x)[0])
        elif x.kind == K.CALL_EXPR and x.spelling == "operator=": t = u.text(list(x.get_arguments())[0])
        elif x.kind == K.CALL_EXPR and x.spelling in GROWS and _kids(x) and _kids(_strip(_kids(x)[0])): t = u.text(_kids(_strip(_kids(x)[0]))[0])
        if t is not None and re.fullmatch(PLACE, t.strip()) and _names(t) & words: return False
        if t is not None and x.kind == K.CALL_EXPR and re.match(PLACE, t.strip()) and re.match(PLACE, t.strip())[0].split(".")[0].split("->")[0] in words: return False
    return True


def _statement(u, body):
    """(offset after the opening brace, offset of the end) of a loop's body, and what to put around it when it has no braces."""
    if body.kind == K.COMPOUND_STMT: return body.extent.start.offset + 1, body.extent.end.offset, ""
    return body.extent.start.offset, _semi_end(u.src, body.extent.end.offset), " }"


def _range_for(u, c, only):
    ks = _kids(c); x = next((k for k in ks if k.kind == K.VAR_DECL), None); body = ks[-1]
    r = next((k for k in ks if k.kind != K.VAR_DECL and k.hash != body.hash), None)
    if x is None or r is None or u.up(c) is None or u.up(c).kind not in (K.COMPOUND_STMT, K.CXX_FOR_RANGE_STMT, K.FOR_STMT, K.WHILE_STMT, K.IF_STMT): return None
    m, w = _place(u, r), _row(u, r)
    if m is None and w is None or (m or w[0]) not in only: return None
    byref = x.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE); const = byref and x.type.get_pointee().get_canonical().is_const_qualified()
    i = fresh(u.src, "i"); a = c.extent.start.offset; o, e, close = _statement(u, body); ind = _indent_at(u.src, a)
    uses = [y for y, _ in _walk(body) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == x.hash]
    if any(u.src[y.extent.start.offset:y.extent.end.offset] != x.spelling.encode() for y in uses): return None
    if m is not None:                                                          # over the rows
        if not _vec_of(x.type) or not _steady(u, body, _names(m)): return None
        for y in uses:
            p = u.up(y)
            if p is None: return None
            if p.kind == K.MEMBER_REF_EXPR and p.spelling in GROWS: return None
            if p.kind == K.CALL_EXPR and p.spelling == "operator=" and list(p.get_arguments()) and _strip(list(p.get_arguments())[0]).hash == y.hash: return None
            if not byref and p.kind == K.CALL_EXPR and p.spelling == "operator[]":              # the loop's own copy: only read
                q = u.up(p)
                if q is None or q.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) or q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _strip(_kids(q)[0]).hash == p.hash: return None
        return [(a, o, f"for (int {i} = 0; {i} < static_cast<int>({m}.size()); {i}++) {{" + (" " if close else ""))] + [(y.extent.start.offset, y.extent.end.offset, f"{m}[{i}]") for y in uses] + ([(e, e, close)] if close else [])
    M, k = w; T = _matrix(_core(list(_core(r).get_arguments())[0]).type)
    if not _steady(u, body, _names(M) | _names(k)): return None
    head = f"for (int {i} = 0; {i} < static_cast<int>({M}[{k}].size()); {i}++) {{"
    if byref and not const: return [(a, o, head + (" " if close else ""))] + [(y.extent.start.offset, y.extent.end.offset, f"{M}[{k}][{i}]") for y in uses] + ([(e, e, close)] if close else [])
    return [(a, o, f"{head} {T} {x.spelling} = {M}[{k}][{i}];" + (" " if close else ""))] + ([(e, e, close)] if close else [])


def _copy_of(u, v):
    """The matrix that the local v is a copied row of, when nothing changes how long v is."""
    if v.kind != K.VAR_DECL or not _vec_of(v.type) or v.type.kind == TK.LVALUEREFERENCE: return None
    m = re.search(rf"//\s*a row of ({PLACE})\s*$", u.src[v.extent.end.offset:u.src.find(b"\n", v.extent.end.offset)].decode(errors="replace"))
    for x, _ in _walk(u.fn(v)):
        if x.kind == K.CALL_EXPR and x.spelling in (*GROWS, "operator=") and x.extent.start.offset > v.extent.end.offset and re.match(rf"{v.spelling}\s*(?:\.|=[^=])", u.text(x)) and not (x.spelling == "push_back" and u.src.find(b"\n", v.extent.end.offset) < x.extent.start.offset < u.src.find(b"\n", u.src.find(b"\n", v.extent.end.offset) + 1)): return None
    return m[1] if m else None


def _decl(u, d, only):
    """`std::vector<T> t = m[i];`: a new vector with the row's elements."""
    p = u.parent.get(nid(d)); init = [x for x in _kids(d) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
    if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or not init or not _vec_of(d.type) or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT: return None
    e = _core(init[-1])
    while e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(_kids(e)) == 1: e = _core(_kids(e)[0])
    w = _row(u, e)
    if not w or w[0] not in only: return None
    if d.type.kind == TK.LVALUEREFERENCE:                                       # `const auto& row = m[i];`: the row itself, while m and i stay
        f = u.fn(d); rest = u.up(p)
        if not _steady(u, rest, _names(w[0]) | _names(w[1])) and any(x.kind == K.CALL_EXPR and x.spelling in GROWS for x, _ in _walk(rest)): return None
        uses = [y for y, _ in _walk(rest) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == d.hash]
        words = _names(w[1])
        for x, _ in _walk(rest):
            if x.extent.start.offset > p.extent.end.offset and x.kind in (K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.BINARY_OPERATOR) and _kids(x) and (x.kind != K.BINARY_OPERATOR or u.op(x) == "=") and (x.kind != K.UNARY_OPERATOR or re.match(r"\+\+|--|&|.*(?:\+\+|--)$", u.text(x), re.S)) \
                    and u.text(_kids(x)[0]).strip() in words: return None
        return [(*_whole(u, p), "")] + [(y.extent.start.offset, y.extent.end.offset, f"{w[0]}[{w[1]}]") for y in uses]
    T = _vec_of(d.type); j = fresh(u.src, "j"); ind = _indent_at(u.src, p.extent.start.offset)
    return [(*_whole(u, p), f"std::vector<{T}> {d.spelling};      // a row of {w[0]}\n{ind}for (int {j} = 0; {j} < static_cast<int>({w[0]}[{w[1]}].size()); {j}++) {{ {d.spelling}.push_back({w[0]}[{w[1]}][{j}]); }}")]


def _call(u, c, only):
    a = list(c.get_arguments()); f = c.referenced
    if c.spelling == "operator=" and len(a) == 2 and u.is_stmt(c) and (m := _place(u, a[0])) in only and m:
        z = re.fullmatch(r"(?:std::)?vector\s*<\s*(?:std::)?vector\s*<[^<>]*>\s*>\s*\((.*)\)", u.text(a[1]).strip(), re.S)
        z = z or re.fullmatch(r"\{(.*)\}", u.text(a[1]).strip(), re.S)                        # `m = {n, std::vector<T>(k)};`: n rows
        b = cr._split_top(z[1]) if z else []
        if z and len(b) == 2 and not re.match(r"\s*(?:std::)?vector\s*<", b[1]): b = []
        if len(b) == 2 and not _names(m) & _names(z[1]): return [(*_whole(u, c), f"{m}.assign({z[1]});")]
    if c.spelling in ("back", "front") and not a and _kids(c) and _strip(_kids(c)[0]).kind == K.MEMBER_REF_EXPR and _kids(_strip(_kids(c)[0])) and (m := _place(u, _kids(_strip(_kids(c)[0]))[0])) in only and m:
        p = u.up(c)
        return None if p is not None and p.kind == K.MEMBER_REF_EXPR and p.spelling in GROWS else [(c.extent.start.offset, c.extent.end.offset, f"{m}[0]" if c.spelling == "front" else f"{m}[static_cast<int>({m}.size()) - 1]")]
    if c.spelling == "operator=" and len(a) == 2 and u.is_stmt(c) and (x := _row(u, a[0])) and x[0] in only:      # rows of one matrix are of one length
        y = _row(u, a[1]); r = _core(a[1]); j = fresh(u.src, "j"); src = None
        if y and y[0] == x[0]: src = f"{y[0]}[{y[1]}][{j}]"
        elif r.kind == K.DECL_REF_EXPR and r.referenced is not None and _copy_of(u, r.referenced) == x[0]: src = f"{r.spelling}[{j}]"
        if src: return [(*_whole(u, c), f"for (int {j} = 0; {j} < static_cast<int>({x[0]}[{x[1]}].size()); {j}++) {{ {x[0]}[{x[1]}][{j}] = {src}; }}")]
    if c.spelling == "swap" and len(a) == 2 and u.is_stmt(c) and (x := _row(u, a[0])) and (y := _row(u, a[1])) and x[0] == y[0] and x[0] in only:
        T = _matrix(_core(list(_core(a[0]).get_arguments())[0]).type); j, t = fresh(u.src, "j"), fresh(u.src, "t")
        return [(*_whole(u, c), f"for (int {j} = 0; {j} < static_cast<int>({x[0]}[{x[1]}].size()); {j}++) {{ {T} {t} = {x[0]}[{x[1]}][{j}]; {x[0]}[{x[1]}][{j}] = {y[0]}[{y[1]}][{j}]; {y[0]}[{y[1]}][{j}] = {t}; }}")]
    if f is None or f.canonical.hash not in u.defs: return None
    st = u.stmt(c)
    if st is None: return None
    s0 = st.extent.start.offset; ind = _indent_at(u.src, s0)
    for x, q in zip(a, f.get_arguments()):
        w = _row(u, x)
        if w and w[0] in only and _vec_of(q.type) and (q.type.kind != TK.LVALUEREFERENCE or q.type.get_pointee().get_canonical().is_const_qualified()) and not u.maybe(c, st):
            if not _steady(u, st, _names(w[1])): return None
            T = _matrix(_core(list(_core(x).get_arguments())[0]).type); r, j = fresh(u.src, "row"), fresh(u.src, "j")
            return [(s0, s0, f"std::vector<{T}> {r};\n{ind}for (int {j} = 0; {j} < static_cast<int>({w[0]}[{w[1]}].size()); {j}++) {{ {r}.push_back({w[0]}[{w[1]}][{j}]); }}\n{ind}"), (x.extent.start.offset, x.extent.end.offset, r)]
        z = _core(x)
        while z.kind == K.CALL_EXPR and z.referenced is not None and z.referenced.kind == K.CONSTRUCTOR and len(_kids(z)) == 1: z = _core(_kids(z)[0])
        if _matrix(z.type) and z.kind == K.CALL_EXPR and z.referenced is not None and z.referenced.canonical.hash in u.defs and not u.maybe(c, st) and all(no_effects(y) for y in a if y.hash != x.hash):
            t = fresh(u.src, "m"); return [(s0, s0, f"std::vector<std::vector<{_matrix(z.type)}>> {t} = {u.text(z)};\n{ind}"), (x.extent.start.offset, x.extent.end.offset, t)]
    return None


def _normal(path, flags, only):
    """The uses of the matrices called one of `only`, in flat_matrices' words."""
    n = 0; skip = set()
    while n < 200:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, _ in _walk(u.tu.cursor):
            if not _mine(c, path) or c.kind not in (K.CXX_FOR_RANGE_STMT, K.CALL_EXPR, K.VAR_DECL) or (c.kind.value, c.extent.start.offset, c.extent.end.offset) in skip or u.fn(c) is None: continue
            hit = _range_for(u, c, only) if c.kind == K.CXX_FOR_RANGE_STMT else _decl(u, c, only) if c.kind == K.VAR_DECL else _call(u, c, only)
            if hit: break
        if not hit: return n
        _apply(path, u.src, in_order(hit))
        if refused(path, u.src, flags, "matrix_uses"): skip.add((c.kind.value, c.extent.start.offset, c.extent.end.offset)); continue
        n += 1; skip.clear() if False else None
    return n


def _all(path, flags):
    """The texts under which the program names its matrices."""
    u = Unit(path, flags)
    if u.errs: return set()
    return {t for c, _ in _walk(u.tu.cursor) if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _mine(c, path) and (t := _place(u, c))}


def matrix_uses(rule):
    """flat_matrices after the uses are in its words; what it does not take goes back to what was written."""
    def flat(path, flags):
        first = path.read_bytes(); k = rule(path, flags)
        if not re.search(rb"vector\s*<\s*(?:std::)?vector", path.read_bytes()): return k
        was = path.read_bytes(); names = _all(path, flags)
        for _ in range(4):
            if not names: break
            path.write_bytes(was)
            if not _normal(path, flags, names): break
            j = rule(path, flags)
            stay = _all(path, flags) & names
            if j and not stay: return k + j
            if stay == names or not j: names = names - stay if j else set(); continue
            names -= stay
        path.write_bytes(was)
        return k
    flat.__name__ = rule.__name__
    return flat

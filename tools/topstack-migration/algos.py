"""V78: the algorithms that take a lambda, over a whole vector or string, are the loops they stand for.

    int c = std::count_if(v.begin(), v.end(), [&](int x) { return x > k; });      int n = 0; for (int x : v) { if (x > k) { n++; } }  int c = n;
    std::for_each(v.begin(), v.end(), [&](int x) { s += x; });                    for (int x : v) { s += x; }
    std::transform(v.begin(), v.end(), v.begin(), [](int x) { return x * x; });   for (int i = 0; i < n; i++) { int x = v[i]; v[i] = x * x; }
    v.erase(std::remove_if(v.begin(), v.end(), f), v.end());                      the items f does not name move down, and the rest is cut off

A lambda of one `return` (or, for for_each, of statements without one), that takes its item by value or const reference."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine
from array_rewrites import Unit, _whole, fresh, refused, _range, no_effects

TK = cl.TypeKind
NAMES = ("count_if", "any_of", "all_of", "none_of", "for_each", "transform", "accumulate", "erase", "count")


def _lambda(u, e):
    """([parameter names], [their types], body text) of a lambda with parameters by value or const reference."""
    f = next((k for k, _ in _walk(e) if k.kind == K.LAMBDA_EXPR), None)
    if f is None: return None
    m = re.match(r"\[[^\]]*\]\s*\(([^()]*)\)\s*(?:mutable\s*)?(?:->\s*[\w: ]+)?\s*\{(.*)\}\s*$", u.text(f), re.S)
    ps = [k for k in _kids(f) if k.kind == K.PARM_DECL]
    if not m or not ps or re.search(r"\bstatic\b", m[2]): return None      # (`static_cast` is fine)
    for p in ps:
        t = p.type.get_canonical()
        if t.kind == TK.LVALUEREFERENCE and not t.get_pointee().is_const_qualified(): return None
    return [p.spelling for p in ps], [_type(p) for p in ps], m[2].strip()


def _type(p):
    t = p.type
    if t.get_canonical().kind == TK.LVALUEREFERENCE: t = t.get_canonical().get_pointee()
    s = re.sub(r"\bconst\b\s*", "", t.spelling if "auto" not in t.spelling else t.get_canonical().spelling).strip()
    return "std::string" if s.startswith("std::basic_string<char") else s


def _ret(b):
    m = re.fullmatch(r"return\s+(.*?)\s*;", b, re.S)
    return m[1] if m and ";" not in m[1] else None


def algos(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags)
        if u.errs or not re.search(rb"\b(?:count_if|any_of|all_of|none_of|for_each|transform|accumulate|remove_if|remove)\s*\(", u.src): return n
        hit = None
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling not in NAMES or not _mine(c, path) or c.extent.start.offset in skip or c.referenced is None or _mine(c.referenced, path) or u.fn(c) is None: continue
            hit = _one(u, c)
            if hit: break
            skip.add(c.extent.start.offset)
        if not hit: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "algos"): skip.add(c.extent.start.offset); continue
        n += 1
    return n


def _one(u, c):
    a = list(c.get_arguments()); w = c.spelling; st = u.stmt(c)
    if st is None or u.maybe(c, st): return None
    ind = _indent_at(u.src, st.extent.start.offset); s0 = st.extent.start.offset
    x0, x1 = c.extent.start.offset, c.extent.end.offset
    if w == "erase":
        if len(a) != 2 or not u.is_stmt(c): return None
        r = next((k for k, _ in _walk(a[0]) if k.kind == K.CALL_EXPR and k.spelling in ("remove_if", "remove")), None)
        b = list(r.get_arguments()) if r is not None else []
        g = _range(u, b[0], b[1]) if len(b) == 3 else None
        if g is None or g[1] is not None or re.sub(r"\s", "", u.text(a[1])) not in (f"{g[0]}.end()", f"{g[0]}.cend()"): return None
        v = g[0]; k, i = fresh(u.src, "k"), fresh(u.src, "i")
        if r.spelling == "remove":
            if not no_effects(b[2]): return None
            test, T = f"{v}[{i}] == {u.text(b[2])}", None
        else:
            L = _lambda(u, b[2]); e = _ret(L[2]) if L else None; m = re.fullmatch(r"(.*;)\s*return\s+([^;]*?)\s*;", L[2], re.S) if L and e is None else None
            if m and not re.search(r"\breturn\b", m[1]): e = m[2]                # V100: statements, and the answer last
            if e is None or len(L[0]) != 1: return None
            test, T, pre = e, L, m[1] + " " if m else ""
        N = f"static_cast<int>({v}.size())"
        head = f"{T[1][0]} {T[0][0]} = {v}[{i}]; {pre}" if T else ""
        return [(*_whole(u, c), f"int {k} = 0;\n{ind}for (int {i} = 0; {i} < {N}; {i}++) {{ {head}if (!({test})) {{ if ({k} != {i}) {{ {v}[{k}] = {v}[{i}]; }} {k}++; }} }}\n{ind}while ({N} > {k}) {{ {v}.pop_back(); }}")]
    g = _range(u, a[0], a[1]) if len(a) >= 3 else None
    if g is None or g[1] is not None: return None
    v = g[0]
    if w == "count": return None
    if w == "accumulate":
        if len(a) != 4: return None
        L = _lambda(u, a[3]); e = _ret(L[2]) if L else None
        if e is None or len(L[0]) != 2 or not no_effects(a[2]): return None
        r = fresh(u.src, "a"); T = c.type.get_canonical().spelling
        if T.startswith("std::basic_string"): T = "std::string"
        return [(s0, s0, f"{T} {r} = {u.text(a[2])};\n{ind}for (const {L[1][1]}& {L[0][1]}_{r} : {v}) {{ {L[1][1]} {L[0][1]} = {L[0][1]}_{r}; {L[1][0]} {L[0][0]} = {r}; {r} = {e}; }}\n{ind}"), (x0, x1, r)]
    if w == "transform":
        if len(a) != 4 or not u.is_stmt(c) or re.sub(r"\s", "", u.text(a[2])) != f"{v}.begin()": return None
        L = _lambda(u, a[3]); e = _ret(L[2]) if L else None
        if e is None or len(L[0]) != 1: return None
        i = fresh(u.src, "i"); return [(*_whole(u, c), f"for (int {i} = 0; {i} < static_cast<int>({v}.size()); {i}++) {{ {L[1][0]} {L[0][0]} = {v}[{i}]; {v}[{i}] = {e}; }}")]
    if len(a) != 3: return None
    L = _lambda(u, a[2])
    if L is None or len(L[0]) != 1: return None
    x, T, b = L[0][0], L[1][0], L[2]; small = not (T == "std::string" or re.search(r"[A-Z]", T)); it = f"{T} {x}" if small else f"const {T}& {x}"
    if w == "for_each":
        if not u.is_stmt(c) or re.search(r"\breturn\b", b): return None
        return [(*_whole(u, c), f"for ({it} : {v}) {{ {b} }}")]
    e = _ret(b)
    if e is None: return None
    r = fresh(u.src, "r")
    if w == "count_if": t = f"int {r} = 0;\n{ind}for ({it} : {v}) {{ if ({e}) {{ {r}++; }} }}\n{ind}"
    else:
        first = "true" if w in ("all_of", "none_of") else "false"; cond = f"!({e})" if w == "all_of" else e
        t = f"bool {r} = {first};\n{ind}for ({it} : {v}) {{ if ({cond}) {{ {r} = {'false' if first == 'true' else 'true'}; break; }} }}\n{ind}"
    return [(s0, s0, t), (x0, x1, r)]

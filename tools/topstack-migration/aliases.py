"""V104: what a function was given must stay what it was, also when the program changes the original while the function runs.

    std::vector<int> all;                                    the rules after this one hand a vector over by reference when the function doesn't change its copy;
    int total(std::vector<int> v) { all.clear(); .. v .. }   here `total(all)` would see the change, so the copy is written out: total(const std::vector<int>& v_in) { std::vector<int> v = v_in; .. }

`meanwhile` answers the question for one argument of one call: may something else change it before the function is done?"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip
from array_rewrites import Unit, fresh, refused

TK = cl.TypeKind
HOLDS = re.compile(r"^std::(?:__cxx11::)?(?:vector|map|set|unordered_map|unordered_set|multimap|multiset|deque|list)<")


def _root(e):
    """The variable or field that the argument e is, or is in; None for something made for the call."""
    e = _strip(e)
    while True:
        if e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CXX_STATIC_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) and len(_kids(e)) >= 1: e = _strip(_kids(e)[-1]); continue
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(_kids(e)) == 1: e = _strip(_kids(e)[0]); continue
        if e.kind == K.CALL_EXPR and e.spelling in ("operator[]", "at", "front", "back", "operator*", "operator->") and _kids(e): e = _strip(_kids(e)[0]); continue
        if e.kind == K.ARRAY_SUBSCRIPT_EXPR or e.kind == K.UNARY_OPERATOR: e = _strip(_kids(e)[0]); continue
        if e.kind == K.MEMBER_REF_EXPR and e.referenced is not None and e.referenced.kind == K.CXX_METHOD:
            if not _kids(e): return None
            e = _strip(_kids(e)[0]); continue
        if e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): return e
        return None


READS = ("size", "length", "empty", "count", "contains", "find", "c_str", "data", "substr", "compare", "cbegin", "cend", "crbegin", "crend", "capacity", "max_size", "lower_bound", "upper_bound", "find_first_of", "find_first_not_of", "find_last_of", "find_last_not_of", "rfind", "str", "good")


def _read_only(u, x):
    """The variable x, or what is in it, is only read here."""
    c, p = x, u.up(x); first = lambda p: _kids(p)[0].extent.start.offset <= x.extent.start.offset and x.extent.end.offset <= _kids(p)[0].extent.end.offset
    while p is not None:
        if p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CXX_STATIC_CAST_EXPR): c, p = p, u.up(p); continue
        if p.kind == K.MEMBER_REF_EXPR:
            r = p.referenced
            if r is not None and r.kind == K.CXX_METHOD:
                if r.is_const_method() or r.spelling in READS: return True
                if r.spelling in ("at", "front", "back", "top"): c, p = p, u.up(p); continue
                return False
            c, p = p, u.up(p); continue
        if p.kind == K.ARRAY_SUBSCRIPT_EXPR:
            if not first(p): return True         # it is the index
            c, p = p, u.up(p); continue
        if p.kind == K.CALL_EXPR:
            a = list(p.get_arguments()); r = p.referenced
            if r is not None and r.kind == K.CONSTRUCTOR and not _mine(r, u.path): return True                             # copied
            if p.spelling in ("at", "front", "back", "top") and c.kind == K.MEMBER_REF_EXPR: c, p = p, u.up(p); continue
            i = next((i for i, z in enumerate(a) if z.extent.start.offset <= x.extent.start.offset and x.extent.end.offset <= z.extent.end.offset), None)
            if p.spelling == "operator[]": 
                if i == 0: c, p = p, u.up(p); continue
                return True
            if r is None or i is None: return False
            ps = list(r.get_arguments()); j = i - 1 if r.kind == K.CXX_METHOD and p.spelling.startswith("operator") else i
            if r.kind == K.CXX_METHOD and p.spelling.startswith("operator") and i == 0: return r.is_const_method()
            if not 0 <= j < len(ps): return False
            q = ps[j].type.get_canonical(); return q.kind not in (TK.LVALUEREFERENCE, TK.POINTER, TK.RVALUEREFERENCE) or q.get_pointee().is_const_qualified()
        if p.kind == K.BINARY_OPERATOR: return not (u.op(p) == "=" and first(p))
        if p.kind == K.COMPOUND_ASSIGNMENT_OPERATOR: return not first(p)
        if p.kind == K.UNARY_OPERATOR: return re.match(r"\+\+|--|&", u.text(p).strip()) is None and re.search(r"(?:\+\+|--)$", u.text(p).strip()) is None
        if p.kind == K.VAR_DECL: return p.type.kind not in (TK.LVALUEREFERENCE, TK.POINTER, TK.RVALUEREFERENCE) or p.type.get_pointee().is_const_qualified()
        if p.kind == K.CXX_FOR_RANGE_STMT:
            v = next((k for k in _kids(p) if k.kind == K.VAR_DECL), None); return v is not None and (v.type.kind != TK.LVALUEREFERENCE or v.type.get_pointee().is_const_qualified())
        return p.kind in (K.RETURN_STMT, K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.CONDITIONAL_OPERATOR, K.DO_STMT, K.COMPOUND_STMT, K.SWITCH_STMT, K.CASE_STMT) and (p.kind != K.RETURN_STMT or u.fn(x) is None or u.fn(x).result_type.kind != TK.LVALUEREFERENCE)
    return False


def _reach(u, f, memo):
    """(the variables and fields that f and everything it calls may change, does it call something that can't be seen?)"""
    h = f.canonical.hash
    if h in memo: return memo[h]
    names, blind, todo, seen = set(), False, [f], set()
    while todo:
        g = todo.pop(); k = g.canonical.hash
        if k in seen: continue
        seen.add(k); d = u.defs.get(k)
        if d is None:
            if g.kind == K.CXX_METHOD and _mine(g, u.path): blind = True                 # a pure virtual method
            continue
        for x, _ in _walk(d):
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.FIELD_DECL) and x.referenced.canonical.hash not in names and not _read_only(u, x): names.add(x.referenced.canonical.hash)
            if x.kind == K.CALL_EXPR:
                r = x.referenced
                if r is None or r.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) or r.kind == K.CXX_METHOD and r.is_virtual_method() or x.spelling == "operator()" and not _mine(r, u.path): blind = True
                elif _mine(r, u.path): todo.append(r)
    memo[h] = (names, blind); return memo[h]


def meanwhile(u, c, k, f, memo):
    """May the k-th argument of the call c change while the function f runs?"""
    a = list(c.get_arguments())
    if k >= len(a): return False
    r = _root(a[k])
    if r is None or r.referenced is None: return False
    d = r.referenced; t = d.type
    if t.is_const_qualified() and t.kind not in (TK.LVALUEREFERENCE, TK.POINTER): return False
    names, blind = _reach(u, f, memo); own = d.kind == K.FIELD_DECL or d.semantic_parent is not None and d.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) or d.storage_class == cl.StorageClass.STATIC
    if own and (blind or d.canonical.hash in names): return True
    if d.kind == K.PARM_DECL and t.kind == TK.LVALUEREFERENCE and (blind or names): 
        g = u.fn(c)                                                                      # it stands for something of the caller's: a global of its type that f names
        T = re.sub(r"^const ", "", t.get_pointee().get_canonical().spelling)
        if g is not None and any(v.canonical.hash in names and re.sub(r"^const ", "", v.type.get_canonical().spelling) == T for v in u.tu.cursor.get_children() if v.kind == K.VAR_DECL and _mine(v, u.path)): return True
    ps = list(f.get_arguments())
    for i, x in enumerate(a):                                                            # the same variable once more, as something the function may change
        if i == k or i >= len(ps): continue
        q = ps[i].type; s = _root(x)
        lam = next((z for z, _ in _walk(x) if z.kind == K.LAMBDA_EXPR), None)
        if lam is not None and any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash == d.hash for z, _ in _walk(lam)): return True
        if s is not None and s.referenced is not None and s.referenced.hash == d.hash and q.kind in (TK.LVALUEREFERENCE, TK.POINTER) and not q.get_pointee().is_const_qualified(): return True
    return False


def alias_copies(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None; memo = {}
        if u.errs: return n
        calls = {}
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path) and c.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD): calls.setdefault(c.referenced.canonical.hash, []).append(c)
        for f in u.fns:
            if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.is_virtual_method() or f.spelling.startswith("operator"): continue
            for k, q in enumerate(f.get_arguments()):
                t = q.type.get_canonical(); key = (f.canonical.hash, k)
                if key in skip or t.kind != TK.RECORD or not HOLDS.match(re.sub(r"^const ", "", t.spelling)) or not q.spelling or not any(meanwhile(u, c, k, f, memo) for c in calls.get(f.canonical.hash, [])): continue
                skip.add(key); v = fresh(u.src, q.spelling + "_in"); body = next((x for x in _kids(f) if x.kind == K.COMPOUND_STMT), None); ed = []
                if body is None: continue
                for d, _ in _walk(u.tu.cursor):
                    if d.kind == f.kind and _mine(d, path) and d.canonical.hash == f.canonical.hash:
                        p = list(d.get_arguments())[k]; m = re.fullmatch(rf"((?:const\s+)?)(.*?)(\s*\b{q.spelling})?", u.text(p), re.S)
                        if p.spelling and p.spelling != q.spelling or "=" in u.text(p) or not m: ed = None; break
                        ed.append((p.extent.start.offset, p.extent.end.offset, f"const {m[2].strip()}&" + (f" {v}" if m[3] else "")))
                        if d.hash == f.hash: a = body.extent.start.offset + 1; ed.append((a, a, f"\n    {m[1]}{m[2].strip()} {q.spelling} = {v};"))
                if ed: hit = ed; break
            if hit: break
        if hit is None: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "alias_copies"): continue
        n += 1
    return n

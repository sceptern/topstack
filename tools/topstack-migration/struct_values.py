"""V78: a struct used as a value. The checked code passes and returns structs that are named variables, so:

    f(v[i])                    S t = v[i]; f(t)            (also v.back(), o.field, S{...} and g(), by value or const reference)
    for (S x : v) f(x);        for (int i = 0; i < n; ++i) { S x = v[i]; f(x); }
    S q = S{a, b};             S q{a, b};
    return S{a, b};            S t{a, b}; return t;
    v.push_back(g(3));         S t = g(3); v.push_back(t);
    S x = v[n - 1];            int k = n - 1; S x = v[k];

struct_uses then copies them field by field."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _indent_at, _mine, _stmt_lists, _conditional_part, _has_block
from array_rewrites import Unit, _svec, _plain_struct, _whole, fresh, refused

TK = cl.TypeKind


def _peel(e):
    e = _strip(e)
    while True:
        k = _kids(e)
        if e.kind == K.UNEXPOSED_EXPR and k: e = _strip(k[0]); continue
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(k) == 1: e = _strip(k[0]); continue
        return e


def _name(t): return t.get_canonical().get_declaration().spelling


def _lit(u, e, S):
    """`S{a, b}` or `{a, b}`: the text between the braces."""
    m = re.fullmatch(rf"(?:struct\s+)?(?:(?:\w+::)*{re.escape(S)}\s*)?\{{(.*)\}}", u.text(e).strip(), re.S)
    if m: return m[1].strip()
    m = re.fullmatch(r"(?:\w+::)*\w+\s*\((.*)\)", u.text(e).strip(), re.S)                   # `S(a, b)` of a struct with no constructor
    return m[1].strip() if m and _peel(e).kind != K.DECL_REF_EXPR and e.type.get_canonical().kind == TK.RECORD and len(_split(m[1])) > 1 and not _calls(e) else None


def _calls(e):
    """e is the call of a function, not of a type."""
    e = _strip(e)
    while e.kind == K.UNEXPOSED_EXPR and _kids(e): e = _strip(_kids(e)[0])
    return e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD)


def struct_values(path, flags):
    done = 0
    while done < 200:
        u = Unit(path, flags)
        if u.errs: return done
        src, edit = u.src, _find(u, path)
        if edit is None: return done
        _apply(path, src, edit)
        if refused(path, src, flags, "struct_values"): return done
        done += 1
    return done


def _find(u, path):
    src = u.src
    for blk, stmts in _stmt_lists(u.tu, path):
        for st in stmts:
            ind = _indent_at(src, st.extent.start.offset); at = st.extent.start.offset
            if st.kind == K.CXX_FOR_RANGE_STMT:
                ks = _kids(st); v = next((k for k in ks if k.kind == K.VAR_DECL), None); body = ks[-1]
                m = re.match(r"for\s*\(\s*(?:const\s+)?(?:struct\s+)?([\w:]+)\s*(&?)\s*(\w+)\s*:\s*(\w+)\s*\)", u.text(st))
                r = next((k for k in ks if k.kind == K.DECL_REF_EXPR or k.kind == K.UNEXPOSED_EXPR and _svec(k.type)), None)
                if not m or v is None or r is None or not _svec(r.type) or body.kind != K.COMPOUND_STMT or not _plain_struct(_svec(r.type)): continue
                if m[2] and not v.type.get_canonical().get_pointee().is_const_qualified(): continue
                whole = [x for x, _ in _walk(body) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash and (u.up(x) is None or u.up(x).kind != K.MEMBER_REF_EXPR)]
                sets = any(x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and re.match(rf"\(*(?:\+\+|--)?{m[3]}\.\w+\s*(?:=(?!=)|[-+*/%&|^]=|<<=|>>=|\+\+|--)|(?:\+\+|--){m[3]}\.", u.text(x)) for x, _ in _walk(body))
                if not whole and not sets or re.search(rf"\b{m[4]}\s*(\.\s*(push_back|clear|resize|erase|insert)|=)", u.text(body)): continue
                i, n, S = fresh(src, "e"), fresh(src, "n"), _name(_svec(r.type))
                return [(at, body.extent.start.offset + 1, f"int {n} = static_cast<int>({m[4]}.size());\n{ind}for (int {i} = 0; {i} < {n}; ++{i}) {{\n{ind}    {S} {m[3]} = {m[4]}[{i}];")]
            m = re.fullmatch(r"(const\s+)?auto\s*(&{0,2})\s*\[([\w\s,]+)\]\s*(?:=\s*(.+?)|[({]\s*(.+?)\s*[)}])\s*;?", u.text(st).strip(), re.S) if st.kind == K.DECL_STMT else None
            if m and (not m[2] or m[1]):                                       # auto [a, b] = f(x);
                e = next((x for x, _ in _walk(st) if x.kind.is_expression() and x.type.get_canonical().kind == TK.RECORD and (_plain_struct(x.type) or x.type.get_canonical().is_const_qualified() and _plain_struct(x.type))), None)
                fs = _plain_struct(e.type) if e is not None else None; ns = [x.strip() for x in m[3].split(",")]
                if fs and len(fs) == len(ns):
                    t, S = fresh(src, "t"), _name(e.type); fts = {k.spelling: k.type.spelling for k in _kids(e.type.get_canonical().get_declaration()) if k.kind == K.FIELD_DECL}
                    return [(*_whole(u, st), f"{S} {t} = {m[4] or m[5]};\n{ind}" + " ".join(f"{fts[f]} {n} = {t}.{f};" for (f, _), n in zip(fs, ns)))]
            if st.kind == K.DECL_STMT and len(_kids(st)) == 1 and _kids(st)[0].kind == K.VAR_DECL:
                v = _kids(st)[0]; t = v.type.get_canonical(); fs = _plain_struct(v.type) if t.kind == TK.RECORD else None
                init = [k for k in _kids(v) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
                if fs and init:
                    e = _peel(init[-1]); x = _elem(u, e); S = _name(v.type); body = _lit(u, init[-1], S) if "=" in src[v.location.offset:init[-1].extent.start.offset].decode(errors="replace") else None
                    if x and not re.fullmatch(r"\w+", x[1]) and not x[1].isdigit():
                        k = fresh(src, "k"); return [(at, at, f"int {k} = static_cast<int>({x[1]});\n{ind}"), (*x[2], k) if x[2] else (init[-1].extent.start.offset, init[-1].extent.end.offset, f"{x[0]}[{k}]")]
                    if body is not None and body not in ("", "0") and len(_split(body)) == len(fs) and "{" not in body: return [(*_whole(u, st), f"{S} {v.spelling}{{{body}}};")]
            if st.kind == K.RETURN_STMT and _kids(st):
                e = _kids(st)[0]; f = u.fn(st)
                if f is not None and f.result_type.get_canonical().kind == TK.RECORD and (fs := _plain_struct(f.result_type)):
                    S = _name(f.result_type); body = _lit(u, e, S); x = _elem(u, _peel(e))
                    if body and len(_split(body)) == len(fs) and "{" not in body: t = fresh(src, "t"); return [(*_whole(u, st), f"{S} {t}{{{body}}};\n{ind}return {t};")]
                    if x: t = fresh(src, "t"); return [(*_whole(u, st), f"{S} {t} = {x[0]}[{x[1]}];\n{ind}return {t};")]
            if st.kind == K.IF_STMT: scan = _kids(st)[0]
            elif st.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT) or _has_block(st): continue
            else: scan = st
            up = {}
            for x, p in _walk(scan): up[x.hash] = p
            for x, _ in _walk(scan):                                           # f(3).first
                if x.kind == K.MEMBER_REF_EXPR and _kids(x) and x.referenced is not None and x.referenced.kind == K.FIELD_DECL:
                    e = _peel(_kids(x)[0])
                    if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.FUNCTION_DECL and _mine(e.referenced, path) and e.type.get_canonical().kind == TK.RECORD and _plain_struct(e.type) and not _conditional_part(e, scan, up):
                        t = fresh(src, "t"); return [(at, at, f"{_name(e.type)} {t} = {u.text(e)};\n{ind}"), (e.extent.start.offset, e.extent.end.offset, t)]
            for x, _ in _walk(scan):
                if x.kind != K.CALL_EXPR or x.referenced is None: continue
                if x.spelling.startswith("operator"): continue                      # `a[i] = t` is one, and a[i] there is where it writes
                own = x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(x.referenced, path); push = x.spelling == "push_back" and _kids(x)
                if not own and not push: continue
                ps = list(x.referenced.get_arguments())
                for i, a in enumerate(x.get_arguments()):
                    pt = ps[i].type.get_canonical() if i < len(ps) else None
                    if own and (pt is None or not (pt.kind == TK.RECORD or pt.kind == TK.LVALUEREFERENCE and pt.get_pointee().is_const_qualified() and pt.get_pointee().get_canonical().kind == TK.RECORD)): continue
                    at_ = a.type.get_canonical()
                    if at_.kind != TK.RECORD or not (fs := _plain_struct(a.type)): continue
                    e = _peel(a); S = _name(a.type)
                    if e.kind == K.DECL_REF_EXPR or _conditional_part(x, scan, up): continue
                    y = _elem(u, e); body = _lit(u, a, S)
                    if push and body and not re.search(r"\{", u.text(a)) and len(_split(body)) == len(fs): return [(a.extent.start.offset, a.extent.end.offset, f"{S}{{{body}}}")]
                    if push and (y or body is not None): continue                         # struct_uses writes these in place
                    # the arguments before it are read first: only what has no effect may stay behind
                    if any(z.kind == K.CALL_EXPR and z.hash != e.hash and z.referenced is not None and z.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(z.referenced, path) for q in list(x.get_arguments())[:i] for z, _ in _walk(q)): continue
                    t = fresh(src, "t")
                    if y: dec = f"{S} {t} = {y[0]}[{y[1]}];"
                    elif body and len(_split(body)) == len(fs) and "{" not in body: dec = f"{S} {t}{{{body}}};"
                    elif e.kind == K.CALL_EXPR and e.referenced is not None and _mine(e.referenced, path) and e.referenced.kind == K.FUNCTION_DECL: dec = f"{S} {t} = {u.text(a)};"
                    elif e.kind == K.MEMBER_REF_EXPR and "->" not in u.text(a): dec = f"{S} {t}{{{', '.join(u.text(a) + '.' + f for f, _ in fs)}}};"
                    else: continue
                    return [(at, at, dec + "\n" + ind), (a.extent.start.offset, a.extent.end.offset, t)]
    return None


def _elem(u, e):
    """`v[i]` or `v.back()` of a vector of plain structs: (v, i, where i is written)."""
    if e.kind != K.CALL_EXPR or not _kids(e): return None
    if e.spelling == "operator[]":
        a = list(e.get_arguments())
        if len(a) == 2 and _svec(_strip(a[0]).type): return u.text(a[0]), u.text(a[1]).strip(), (a[1].extent.start.offset, a[1].extent.end.offset)
    if e.spelling in ("back", "front"):
        r = _strip(_kids(e)[0]); o = _strip(_kids(r)[0]) if r.kind == K.MEMBER_REF_EXPR and _kids(r) else None
        if o is not None and _svec(o.type): t = u.text(o); return t, "0" if e.spelling == "front" else f"{t}.size() - 1", None
    return None


def _split(t):
    from certify_rewrites import _split_top
    return [x for x in (_split_top(t) or []) if x.strip()]


def const_struct_params(path, flags):
    """`int f(const S& s)` of a plain struct takes it by value: `int f(S s)`. Only where nothing the function can reach is an S it changes, so
    that a copy and the original cannot differ while it runs."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for f in u.fns:
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD): continue
        ps = list(f.get_arguments()); S = None
        for p in ps:
            t = p.type.get_canonical()
            if t.kind != TK.LVALUEREFERENCE or not t.get_pointee().is_const_qualified() or t.get_pointee().get_canonical().kind != TK.RECORD or not _plain_struct(t.get_pointee()): continue
            S = _name(t.get_pointee())
            if any(q.hash != p.hash and re.search(rf"\b{re.escape(S)}\b", q.type.get_canonical().spelling) and q.type.get_canonical().kind in (TK.LVALUEREFERENCE, TK.POINTER)
                   and not q.type.get_canonical().get_pointee().is_const_qualified() for q in ps): continue
            if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and x.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)
                   and re.search(rf"\b{re.escape(S)}\b", x.type.get_canonical().spelling) for x, _ in _walk(f)): continue
            if any(x.kind == K.UNARY_OPERATOR and re.fullmatch(rf"&\s*{re.escape(p.spelling)}", u.text(x)) for x, _ in _walk(f)): continue
            i = ps.index(p)
            for d, _ in _walk(u.tu.cursor):
                if d.kind == f.kind and d.canonical.hash == f.canonical.hash and _mine(d, path):
                    q = list(d.get_arguments())[i]; edits.append((q.extent.start.offset, q.extent.end.offset, f"{S} {q.spelling}".strip()))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    if refused(path, u.src, flags, "const_struct_params"): return 0
    return len(set(edits))


def struct_arrays(path, flags):
    """`S a[3] = {{1, 2}, ...};` and `S a[N];`, and the `S* a` / `S a[]` parameters they go to, become vectors of S: used only as `a[i]`, or handed on."""
    u = Unit(path, flags)
    if u.errs: return 0
    uses, calls = {}, {}
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL): uses.setdefault(x.referenced.hash, []).append(x)
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL: calls.setdefault(x.referenced.canonical.hash, []).append(x)
    fns = {f.canonical.hash: f for f in u.fns if f.kind == K.FUNCTION_DECL}
    owner = {p.hash: (f, i) for f in fns.values() for i, p in enumerate(f.get_arguments())}

    def elem(d):
        t = d.type.get_canonical()
        e = t.element_type if t.kind == TK.CONSTANTARRAY else t.get_pointee() if t.kind == TK.POINTER else t.element_type if t.kind == TK.INCOMPLETEARRAY else None
        return e if e is not None and e.get_canonical().kind == TK.RECORD and _plain_struct(e) else None

    def up(x):
        p = u.up(x)
        while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): x, p = p, u.up(p)
        return x, p
    n = 0
    for v, par in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or u.fn(v) is None or v.type.get_canonical().kind != TK.CONSTANTARRAY or not elem(v) or par is None or par.kind != K.DECL_STMT or len(_kids(par)) != 1: continue
        if u.up(par) is None or u.up(par).kind != K.COMPOUND_STMT or v.storage_class == cl.StorageClass.STATIC: continue
        group, todo, ok = {v.hash: v}, [v], True; S = _name(elem(v))
        while todo and ok:
            d = todo.pop()
            for x in uses.get(d.hash, []):
                y, p = up(x)
                if p is not None and p.kind == K.ARRAY_SUBSCRIPT_EXPR and _kids(p)[0].extent.start.offset <= x.extent.start.offset < _kids(p)[0].extent.end.offset:
                    q = up(p)[1]
                    if q is not None and q.kind == K.UNARY_OPERATOR and u.text(q).startswith("&"): ok = False; break
                    continue
                if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.canonical.hash in fns:
                    i = next((i for i, a in enumerate(p.get_arguments()) if a.extent.start.offset <= x.extent.start.offset < a.extent.end.offset), None)
                    q = list(fns[p.referenced.canonical.hash].get_arguments())[i] if i is not None else None
                    if q is None or not elem(q) or _name(elem(q)) != S: ok = False; break
                    if q.hash not in group: group[q.hash] = q; todo.append(q)
                    continue
                ok = False; break
            if ok and d.kind == K.PARM_DECL:                           # everyone who calls it hands it one of these
                f, i = owner[d.hash]
                for c in calls.get(f.canonical.hash, []):
                    a = _peel(list(c.get_arguments())[i]); r = a.referenced if a.kind == K.DECL_REF_EXPR else None
                    if r is None or not elem(r): ok = False; break
                    if r.kind == K.VAR_DECL and (r.type.get_canonical().kind != TK.CONSTANTARRAY or u.fn(r) is None): ok = False; break
                    if r.hash not in group: group[r.hash] = r; todo.append(r)
        if not ok: continue
        edits = []
        for d in group.values():
            if d.kind == K.PARM_DECL:
                f, i = owner[d.hash]
                for g, _ in _walk(u.tu.cursor):
                    if g.kind == K.FUNCTION_DECL and g.canonical.hash == f.canonical.hash and _mine(g, path):
                        q = list(g.get_arguments())[i]; edits.append((q.extent.start.offset, q.extent.end.offset, f"std::vector<{S}>& {q.spelling}".strip()))
                continue
            ds = u.up(d); N = d.type.get_canonical().element_count; il = next((k for k in _kids(d) if k.kind == K.INIT_LIST_EXPR), None); fs = _plain_struct(elem(d))
            if ds is None or ds.kind != K.DECL_STMT or len(_kids(ds)) != 1: edits = None; break
            ind = _indent_at(u.src, ds.extent.start.offset)
            if il is None: new = f"std::vector<{S}> {d.spelling}({N});"
            else:
                es = [_lit(u, k, S) for k in _kids(il)]
                if N > 64 or any(e is None or "{" in e or len(_split(e)) != len(fs) for e in es): edits = None; break
                es += [", ".join("0" for _ in fs)] * (N - len(es)); new = f"std::vector<{S}> {d.spelling};" + "".join(f"\n{ind}{d.spelling}.push_back({S}{{{e}}});" for e in es)
            edits.append((*_whole(u, ds), new))
        if not edits: continue
        if b"#include <vector>" not in u.src: edits.append((0, 0, "#include <vector>\n"))
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "struct_arrays"): return n
        return n + 1 + struct_arrays(path, flags)
    return n

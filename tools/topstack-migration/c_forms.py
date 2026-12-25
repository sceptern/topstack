"""V78: more forms of C programs.

    T x = {.a = 1, .c = 2};                                T x = {1, 0, 2};
    void f(int n, int** out) { *out = malloc(n * sizeof(int)); (*out)[i] = 1; }  int* r; f(n, &r); r[0]; free(r);
                                                           void f(int n, std::vector<int>& out) { out.assign(n, 0); out[i] = 1; }  std::vector<int> r; f(n, r); r[0];"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip
from array_rewrites import Unit, _whole, refused, _el

TK = cl.TypeKind


def named_inits(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"[{,]\s*\.\s*\w+\s*=", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.INIT_LIST_EXPR or not _mine(c, path) or c.extent.start.offset in skip: continue
            t = u.text(c); r = c.type.get_canonical()
            if not re.match(r"\{\s*\.", t) or r.kind != TK.RECORD: continue
            parts, d, cur, q = [], 0, "", None
            for ch in t[1:-1]:
                if q: cur += ch; q = None if ch == q else q; continue
                if ch in "\"'": q = ch
                d += (ch in "({[") - (ch in ")}]")
                if ch == "," and d == 0: parts.append(cur); cur = ""
                else: cur += ch
            if cur.strip(): parts.append(cur)
            vals = {}
            for p in parts:
                m = re.fullmatch(r"\s*(?:/\*.*?\*/\s*)?\.\s*(\w+)\s*=\s*(.*?)\s*", p, re.S)
                if not m: vals = None; break
                vals[m[1]] = m[2]
            dec = r.get_declaration(); dec = dec.get_definition() or dec
            fs = [k for k in _kids(dec) if k.kind == K.FIELD_DECL]
            if vals is None or not set(vals) <= {f.spelling for f in fs} or any(k.kind == K.UNION_DECL for k in _kids(dec)): skip.add(c.extent.start.offset); continue
            out = []
            for f in fs:
                k = f.type.get_canonical().kind
                out.append(vals.get(f.spelling) or ("nullptr" if k == TK.POINTER else "0.0" if k in (TK.DOUBLE, TK.FLOAT) else "false" if k == TK.BOOL else "0" if k not in (TK.RECORD, TK.CONSTANTARRAY) else "{}"))
            hit = (c.extent.start.offset, c.extent.end.offset, "{" + ", ".join(out) + "}"); break
        if hit is None: return n
        _apply(path, u.src, [hit])
        if refused(path, u.src, flags, "named_inits"): skip.add(hit[0]); continue
        n += 1
    return n


ALLOC = r"(?:\(\s*[\w\s]+(?:\*\s*)+\)\s*|static_cast<[^>]*>\(\s*)?(?:std\s*::\s*)?(malloc|calloc)\s*\((.*)\)\s*\)?"


def _count(t, el):
    """n of malloc(n * sizeof(T)) or calloc(n, sizeof(T))."""
    m = re.fullmatch(ALLOC, t.strip(), re.S)
    if m:
        a = m[2].strip(); a = a[:-1].strip() if t.strip().startswith("static_cast") and a.count(")") > a.count("(") else a
        S = r"sizeof\s*\(?\s*[\w\s*]+?\s*\)?"
        z = re.fullmatch(rf"(.+?)\s*\*\s*{S}", a, re.S) or re.fullmatch(rf"{S}\s*\*\s*(.+)", a, re.S) if m[1] == "malloc" else re.fullmatch(rf"(.+?)\s*,\s*{S}", a, re.S)
        return z and z[1]
    m = re.fullmatch(rf"new\s+(?:struct\s+)?{re.escape(el).replace(re.escape('*'), chr(92) + 's*' + chr(92) + '*')}\s*\[(.*)\]\s*(?:\(\s*\))?", t.strip(), re.S)
    return m and m[1]


def out_arrays(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\*\s*\*", u.src): return n
        for f in u.fns:
            for i, p in enumerate(f.get_arguments()):
                t = p.type.get_canonical()
                if t.kind != TK.POINTER or t.get_pointee().kind != TK.POINTER or not _el(t.get_pointee().get_pointee()) or t.get_pointee().get_pointee().is_const_qualified() or (f.spelling, i) in skip or f.spelling == "main": continue
                hit = (f.spelling, i); edits = _out(u, f, i, p, path); break
            if hit: break
        if hit is None: return n
        if not edits: skip.add(hit); continue
        text = "" if b"<vector>" in u.src else "#include <vector>\n"
        _apply(path, u.src, sorted(set(edits + ([(0, 0, text)] if text else []))))
        if refused(path, u.src, flags, "out_arrays"): skip.add(hit); continue
        n += 1
    return n


def _out(u, f, i, p, path):
    T = p.type.get_canonical().get_pointee().get_pointee().spelling; edits = []; made = 0
    for d, _ in _walk(u.tu.cursor):
        if d.kind == K.FUNCTION_DECL and _mine(d, path) and d.canonical.hash == f.canonical.hash:
            q = list(d.get_arguments())[i]; edits.append((q.extent.start.offset, q.extent.end.offset, f"std::vector<{T}>& {q.spelling}"))
    for x, _ in _walk(f):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != p.hash: continue
        s = u.up(x)
        if s is None or s.kind != K.UNARY_OPERATOR or not u.text(s).startswith("*"): return None
        w = u.up(s)
        if w is None: return None
        if w.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(w)[0]).hash == s.hash:
            k = _kids(w)[0]; edits.append((k.extent.start.offset, k.extent.end.offset, p.spelling)); continue
        if w.kind == K.BINARY_OPERATOR and u.op(w) == "=" and _strip(_kids(w)[0]).hash == s.hash and u.is_stmt(w):
            c = _count(u.text(_kids(w)[1]), T)
            if not c: return None
            edits.append((w.extent.start.offset, w.extent.end.offset, f"{p.spelling}.assign({c}, 0)")); made += 1; continue
        return None
    if made != 1: return None
    vs = {}
    for x, _ in _walk(u.tu.cursor):
        if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical.hash != f.canonical.hash: continue
        a = _strip(list(x.get_arguments())[i]); v = _strip(_kids(a)[0]) if a.kind == K.UNARY_OPERATOR and u.text(a).startswith("&") else None
        if v is None or v.kind != K.DECL_REF_EXPR or v.referenced is None or v.referenced.kind != K.VAR_DECL or u.fn(v.referenced) is None: return None
        vs[v.referenced.hash] = v.referenced; edits.append((a.extent.start.offset, a.extent.end.offset, v.spelling))
    if not vs: return None
    took = {a for a, _, _ in edits}
    for v in vs.values():
        st = u.up(v)
        if st is None or st.kind != K.DECL_STMT or len(_kids(st)) != 1 or not re.fullmatch(r"[\w\s]+\*\s*\w+\s*(?:=\s*(?:NULL|nullptr|0))?", u.text(v).strip()): return None
        edits.append((*_whole(u, st), f"std::vector<{T}> {v.spelling};"))
        for x, _ in _walk(u.fn(v)):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
            w = u.up(x)
            if w is None: return None
            if w.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(w)[0]).hash == x.hash: continue
            if w.kind == K.UNARY_OPERATOR and w.extent.start.offset in took: continue
            if w.kind == K.CALL_EXPR and w.spelling == "free" and u.is_stmt(w) or w.kind == K.CXX_DELETE_EXPR and u.is_stmt(w): edits.append((*_whole(u, w), "")); continue
            return None
    return edits


def struct_buffers(path, flags):
    """A struct that owns an array of numbers, `int* data;` made with malloc, grown with realloc, and freed, or `int items[MAX];` in a struct handed about by
    pointer, holds a std::vector: `v->data = realloc(v->data, n * sizeof(int));` is `v->data.resize(n);`. The other rules make a GrowBuf of it."""
    n = 0; skip = set()
    while n < 30:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f, S in _walk(u.tu.cursor):
            if f.kind != K.FIELD_DECL or not _mine(f, path) or S is None or S.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not S.spelling or (S.spelling, f.spelling) in skip: continue
            t = f.type.get_canonical(); fixed = t.kind == TK.CONSTANTARRAY
            ptrs = t.kind == TK.POINTER and t.get_pointee().get_canonical().kind == TK.POINTER and t.get_pointee().get_canonical().get_pointee().get_canonical().kind == TK.RECORD          # struct node** lists;
            if not (ptrs or t.kind == TK.POINTER and _el(t.get_pointee()) and not t.get_pointee().is_const_qualified() or fixed and _el(t.element_type)): continue
            if not ptrs and (t.get_pointee() if not fixed else t.element_type).get_canonical().kind in (TK.CHAR_S, TK.POINTER): continue                # (a C string, a pointer: other rules)
            hit = (S.spelling, f.spelling); edits = _buffer(u, f, S, path, fixed); break
        if hit is None: return n
        if not edits: skip.add(hit); continue
        if b"<vector>" not in u.src: edits.append((0, 0, "#include <vector>\n"))
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "struct_buffers"): skip.add(hit); continue
        n += 1
    return n


def _buffer(u, f, S, path, fixed):
    src = u.src; t = f.type.get_canonical(); T = (t.element_type if fixed else t.get_pointee()).get_canonical().spelling.replace("(anonymous namespace)::", "").replace(" *", "*"); null = "nullptr" if T.endswith("*") else "0"; h = S.canonical.hash; name = f.spelling
    if any(k.kind == K.FIELD_DECL and k.hash != f.hash and k.extent.start.offset == f.extent.start.offset for k in _kids(S)): return None
    if re.search(rb"(?:alloc|memset|memcpy|memmove)\s*\([^;]*(?:sizeof\s*\(?\s*(?:struct\s+)?%s\b(?!\s*\*)|sizeof\s*\(?\s*\*)" % S.spelling.encode(), src): return None
    rec = lambda t: t.get_canonical().kind == TK.RECORD and t.get_canonical().get_declaration().canonical.hash == h
    edits = [(f.extent.start.offset, f.extent.end.offset, f"std::vector<{T}> {name}")]; at = [k.hash for k in _kids(S) if k.kind == K.FIELD_DECL].index(f.hash); byptr = made = False; grown = set()
    size = t.element_count if fixed else 0
    if fixed and size > 100000: return None
    for x, p in _walk(u.tu.cursor):
        if not _mine(x, path): continue
        if x.kind == K.PARM_DECL:
            if rec(x.type): return None                                                  # by value: what the function writes would be seen through a pointer, not here
            q = x.type.get_canonical()
            if q.kind in (TK.POINTER, TK.LVALUEREFERENCE) and rec(q.get_pointee()): byptr = True
        if x.kind == K.VAR_DECL and x.type.get_canonical().kind == TK.CONSTANTARRAY and rec(x.type.get_canonical().element_type) or x.kind == K.FIELD_DECL and x.type.get_canonical().kind != TK.POINTER and (rec(x.type) or x.type.get_canonical().kind == TK.CONSTANTARRAY and rec(x.type.get_canonical().element_type)): return None
        if x.kind == K.BINARY_OPERATOR and u.op(x) == "=" and rec(x.type): return None
        if x.kind == K.VAR_DECL and rec(x.type):
            v = src[x.location.offset + len(x.spelling):x.extent.end.offset].decode(errors="replace").strip(); st = p
            if st is None or st.kind != K.DECL_STMT and v == "" and fixed or st.kind == K.DECL_STMT and len(_kids(st)) != 1: return None
            il = next((z for z in _kids(x) if z.kind == K.INIT_LIST_EXPR), None)
            if v and il is None: return None
            if il is not None:
                ks = _kids(il)
                if len(ks) > at: edits.append((ks[at].extent.start.offset, ks[at].extent.end.offset, "{}"))
                elif not re.fullmatch(r"\{\s*(?:0)?\s*\}", u.text(il).strip()): return None
                if re.fullmatch(r"\{\s*0\s*\}", u.text(il).strip()): edits = [e for e in edits if e[0] != (ks[0].extent.start.offset if ks else -1)] + [(il.extent.start.offset, il.extent.end.offset, "{}")]
            if fixed:
                if st.kind != K.DECL_STMT: return None
                e = _whole(u, st)[1]; edits.append((e, e, f" {x.spelling}.{name}.assign({size}, 0);")); made += 1
        if (x.kind == K.CXX_NEW_EXPR or x.kind == K.CALL_EXPR and x.spelling == "heap_new") and x.type.get_canonical().kind == TK.POINTER and rec(x.type.get_canonical().get_pointee()):
            if "[" in u.text(x): return None
            if fixed:
                st = u.up(x); w = u.stmt(x)
                if st is None or w is None or st.kind != K.VAR_DECL: return None
                e = _whole(u, w)[1]; edits.append((e, e, f" {st.spelling}->{name}.assign({size}, 0);")); made += 1
        if x.kind not in (K.MEMBER_REF_EXPR, K.MEMBER_REF) or x.referenced is None or x.referenced.canonical.hash != f.canonical.hash: continue
        if x.kind == K.MEMBER_REF: return None
        q = u.up(x); me = u.text(x)
        if q is None: return None
        if q.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(q)[0]).hash == x.hash: continue
        if fixed: return None
        if q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _strip(_kids(q)[0]).hash == x.hash and u.is_stmt(q):
            r = u.text(_kids(q)[1]).strip()
            if r in ("NULL", "0", "nullptr"): new = f"{me}.clear()"
            else:
                m = re.fullmatch(r"(?:\(\s*[\w\s]+(?:\*\s*)+\)\s*)?realloc\s*\(\s*(.+?)\s*,\s*(.*)\)", r, re.S)
                if m and m[1].replace(" ", "") == me.replace(" ", ""): c = _count(f"malloc({m[2]})", T); new = c and f"{me}.resize({c})"
                else: c = _count(r, T); new = c and (f"{me}.assign({c}, 0)" if null == "0" else f"for (int topstack_n{name} = 0; topstack_n{name} < static_cast<int>({c}); topstack_n{name}++) {{ {me}.push_back(nullptr); }}"); made += 1
                if not c: return None
            edits.append((q.extent.start.offset, q.extent.end.offset, new)); grown.add(re.sub(r"^\(\s*[\w\s]+(?:\*\s*)+\)\s*", "", r)); continue
        if q.kind == K.CALL_EXPR and q.spelling == "realloc" and u.text(q) in grown: continue          # (part of the assignment above)
        if q.kind == K.CALL_EXPR and q.spelling == "free" and u.is_stmt(q) or q.kind == K.CXX_DELETE_EXPR and u.is_stmt(q): edits.append((q.extent.start.offset, q.extent.end.offset, f"{me}.clear()")); continue
        if q.kind == K.UNARY_OPERATOR and u.text(q).startswith("!"): edits.append((q.extent.start.offset, q.extent.end.offset, f"{me}.empty()")); continue
        if q.kind == K.BINARY_OPERATOR and u.op(q) in ("==", "!=") and any(u.text(z).strip() in ("NULL", "0", "nullptr") for z in _kids(q)): edits.append((q.extent.start.offset, q.extent.end.offset, ("" if u.op(q) == "==" else "!") + f"{me}.empty()")); continue
        return None
    if not made or fixed and not byptr: return None
    return edits


def split_objects(path, flags):
    """A function that calls itself with the same object, `void heapify(Heap& h, int i) { ... heapify(h, s); }`, takes the parts of it that it uses, which the checker
    can follow through the recursion: a number that it does not change by value, an array by reference."""
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f in u.fns:
            if f.kind != K.FUNCTION_DECL or f.spelling in skip or not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash for x, _ in _walk(f)): continue
            for i, p in enumerate(f.get_arguments()):
                t = p.type.get_canonical()
                if t.kind != TK.LVALUEREFERENCE or t.get_pointee().get_canonical().kind != TK.RECORD or not _mine(t.get_pointee().get_canonical().get_declaration(), path): continue
                hit = f.spelling; edits = _split(u, f, i, p, path); break
            if hit: break
        if hit is None: return n
        if not edits: skip.add(hit); continue
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "split_objects"): skip.add(hit)
        else: n += 1
    return n


def _split(u, f, i, p, path):
    used, edits = [], []; mine = lambda x: x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash
    decls = [d for d, _ in _walk(u.tu.cursor) if d.kind == K.FUNCTION_DECL and _mine(d, path) and d.canonical.hash == f.canonical.hash]
    for x, _ in _walk(f):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != p.hash: continue
        q = u.up(x)
        if q is None: return None
        if q.kind == K.CALL_EXPR and mine(q) and list(q.get_arguments())[i].extent.start.offset == x.extent.start.offset: continue
        if q.kind != K.MEMBER_REF_EXPR or q.referenced is None or q.referenced.kind != K.FIELD_DECL: return None
        g = q.referenced
        if g.hash not in [z.hash for z in used]: used.append(g)
        w = u.up(q); scalar = _el(g.type) and g.type.get_canonical().kind != TK.POINTER
        if not scalar and not g.type.get_canonical().spelling.startswith("std::vector<"): return None
        if scalar and w is not None and (w.kind == K.UNARY_OPERATOR and re.search(r"\+\+|--|^&", u.text(w)) or w.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and _kids(w)[0].extent.start.offset == q.extent.start.offset
                                         or w.kind == K.BINARY_OPERATOR and u.op(w) == "=" and _kids(w)[0].extent.start.offset == q.extent.start.offset): return None
        edits.append((q.extent.start.offset, q.extent.end.offset, f"{p.spelling}_{g.spelling}"))
    if not used: return None
    ty = lambda g: g.type.spelling + (" " if _el(g.type) else "& ")
    for d in decls:
        q = list(d.get_arguments())[i]; edits.append((q.extent.start.offset, q.extent.end.offset, ", ".join(ty(g) + (p.spelling + "_" + g.spelling) for g in used)))
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.CALL_EXPR and mine(x):
            a = list(x.get_arguments())[i]; o = u.text(a).strip()
            if not re.fullmatch(r"\w+(?:\.\w+)*|\*\w+", o): return None
            inside = f.extent.start.offset <= x.extent.start.offset < f.extent.end.offset
            edits.append((a.extent.start.offset, a.extent.end.offset, ", ".join(f"{p.spelling}_{g.spelling}" if inside else f"{o[1:]}->{g.spelling}" if o.startswith("*") else f"{o}.{g.spelling}" for g in used)))
        elif x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash and (u.up(x) is None or u.up(x).kind != K.CALL_EXPR): return None
    return edits


def struct_matrices(path, flags):
    """`double** data;` in a struct, a row at a time from malloc, every row as long: one array, and how long a row is.

        m->data = malloc(r * sizeof(double*));  for (i...) m->data[i] = malloc(c * sizeof(double));  m->data[i][j]
        m->data_cols = c;  m->data = malloc((r) * (c) * sizeof(double));                             m->data[(i) * m->data_cols + (j)]"""
    n = 0; skip = set()
    while n < 10:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\*\s*\*", u.src): return n
        for f, S in _walk(u.tu.cursor):
            if f.kind != K.FIELD_DECL or not _mine(f, path) or S is None or S.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not S.spelling or (S.spelling, f.spelling) in skip: continue
            t = f.type.get_canonical()
            if t.kind != TK.POINTER or t.get_pointee().get_canonical().kind != TK.POINTER or not _el(t.get_pointee().get_canonical().get_pointee()) or t.get_pointee().get_canonical().get_pointee().get_canonical().kind == TK.POINTER: continue
            hit = (S.spelling, f.spelling); edits = _rows(u, f, S, path); break
        if hit is None: return n
        if not edits: skip.add(hit); continue
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "struct_matrices"): skip.add(hit); continue
        n += 1
    return n


def _rows(u, f, S, path):
    name = f.spelling; T = f.type.get_canonical().get_pointee().get_canonical().get_pointee().spelling; edits = []; whole, rows = [], []
    if any(k.kind == K.FIELD_DECL and k.hash != f.hash and k.extent.start.offset == f.extent.start.offset for k in _kids(S)) or re.search(rb"\b%s_cols\b" % name.encode(), u.src): return None
    e = f.extent.end.offset; edits.append((f.extent.start.offset, e, f"{T}* {name}; int {name}_cols"))
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.INIT_LIST_EXPR and x.type.get_canonical().get_declaration().canonical.hash == S.canonical.hash and _kids(x): return None
        if x.kind != K.MEMBER_REF_EXPR or x.referenced is None or x.referenced.canonical.hash != f.canonical.hash or not _mine(x, path): continue
        me = u.text(x); own = me[:-len(name)]; q = u.up(x)
        if q is None: return None
        if q.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(q)[0]).hash == x.hash:
            i = u.text(_kids(q)[1]); w = u.up(q)
            if w is None: return None
            if w.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(w)[0]).hash == q.hash:
                edits.append((w.extent.start.offset, w.extent.end.offset, None, x, i, _kids(w)[1], own)); continue
            if w.kind == K.BINARY_OPERATOR and u.op(w) == "=" and _strip(_kids(w)[0]).hash == q.hash:
                c = _count(u.text(_kids(w)[1]), T)
                if not c: return None
                rows.append((w, c, own, x)); continue
            if w.kind == K.CALL_EXPR and w.spelling == "free" or w.kind == K.CXX_DELETE_EXPR:
                z = u.up(w); edits.append((*_whole(u, w if z.kind != K.FOR_STMT else z), "")); continue
            return None
        if q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _strip(_kids(q)[0]).hash == x.hash and u.is_stmt(q):
            c = _count(u.text(_kids(q)[1]), T + " *") or _count(u.text(_kids(q)[1]), T + "*")
            if not c: return None
            whole.append((q, c, own)); continue
        if q.kind == K.CALL_EXPR and q.spelling == "free" and u.is_stmt(q) or q.kind == K.CXX_DELETE_EXPR and u.is_stmt(q): continue
        return None
    if len(whole) != 1 or len(rows) != 1 or whole[0][2] != rows[0][2] or u.fn(whole[0][0]).hash != u.fn(rows[0][0]).hash: return None
    (q, r, own), (w, c, _, _) = whole[0], rows[0]
    L = u.up(w)
    while L is not None and L.kind == K.COMPOUND_STMT and len(_kids(L)) == 1: L = u.up(L)
    m = L is not None and L.kind == K.FOR_STMT and re.match(r"for\s*\(\s*(?:int\s+|size_t\s+|unsigned\s+)?(\w+)\s*=\s*0\s*;\s*\1\s*<\s*(.+?)\s*;\s*(?:\1\s*\+\+|\+\+\s*\1)\s*\)", u.text(L))
    only = m and (u.up(w).kind == K.FOR_STMT or len(_kids(u.up(w))) == 1)
    if not m or re.search(rf"\b{m[1]}\b", c) or not (m[2].replace(" ", "") == r.replace(" ", "") or m[2].replace(" ", "").split("->")[-1] in ("rows", "n", "size", "m", "row")): return None
    edits.append((q.extent.start.offset, q.extent.end.offset, f"{own}{name}_cols = {c}; {own}{name} = ({T}*)calloc(({r}) * ({c}), sizeof({T}))"))
    edits.append((*_whole(u, L), "") if only else (*_whole(u, w), ""))
    out = []
    for z in edits:
        if len(z) == 3: out.append(z)
        else:
            a, b, _, x, i, j, own = z
            out.append((a, b, f"{own}{name}[({i}) * {own}{name}_cols + ({u.text(j)})]"))
    if any(a <= c0 and d0 <= b and (a, b) != (c0, d0) and t != "" for a, b, t in out for c0, d0, _ in out): return None
    return out


def scalar_aliases(path, flags):
    """`using integer = unsigned long long;` and `typedef unsigned char byte;` at file scope: each use says the type."""
    src = path.read_bytes(); u = Unit(path, flags); names, edits = {}, []
    if u.errs: return 0
    for c in u.tu.cursor.get_children():
        if c.kind not in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) or not _mine(c, path) or not _el(c.underlying_typedef_type) or c.underlying_typedef_type.get_canonical().kind == TK.POINTER: continue
        t = u.text(c).strip().rstrip(";"); m = re.fullmatch(r"typedef\s+([\w:\s]+?)\s+(\w+)\s*", t) or None
        if m: T, X = m[1], m[2]
        else:
            m = re.fullmatch(r"using\s+(\w+)\s*=\s*([\w:\s]+?)\s*", t)
            if not m: continue
            X, T = m[1], m[2]
        names[X] = T; edits.append((*_whole(u, c), ""))
    if not names or any(c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL, K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path) and c.spelling in names for c, _ in _walk(u.tu.cursor)): return 0
    base = list(edits)
    for t in u.tu.cursor.get_tokens():
        o = t.extent.start.offset
        if t.kind == cl.TokenKind.IDENTIFIER and t.spelling in names and not any(a <= o < b for a, b, _ in base): edits.append((o, t.extent.end.offset, names[t.spelling]))
    _apply(path, src, sorted(set(edits)))
    return 0 if refused(path, src, flags, "scalar_aliases") else len(names)


def read_heads(path, flags):
    """`int length(node** head)` that only ever reads `*head`, and hands head on only to functions that do the same, takes `node* head`."""
    u = Unit(path, flags); cand = {}
    if u.errs or not re.search(rb"\*\s*\*", u.src): return 0
    for f in u.fns:
        if f.kind != K.FUNCTION_DECL or f.spelling == "main": continue
        for i, p in enumerate(f.get_arguments()):
            t = p.type.get_canonical()
            if t.kind == TK.POINTER and t.get_pointee().kind == TK.POINTER and t.get_pointee().get_pointee().get_canonical().kind == TK.RECORD: cand[p.hash] = (f, i, p)
    where = {(f.canonical.hash, i): h for h, (f, i, p) in cand.items()}; uses = {h: [] for h in cand}; bad = set(); to = {h: set() for h in cand}
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.CALL_EXPR and x.referenced is not None:
            for i, a in enumerate(x.get_arguments()):
                h = where.get((x.referenced.canonical.hash, i))
                if h is None: continue
                e = _strip(a)
                if e.kind == K.UNARY_OPERATOR and u.text(e).startswith("&") and _strip(_kids(e)[0]).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): uses[h].append((e.extent.start.offset, e.extent.end.offset, u.text(_kids(e)[0])))
                elif e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in cand: to[e.referenced.hash].add(h); to[h].add(e.referenced.hash)
                else: bad.add(h)
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash not in cand: continue
        h = x.referenced.hash; q = u.up(x)
        if q is not None and q.kind == K.CALL_EXPR and q.referenced is not None and any(where.get((q.referenced.canonical.hash, i)) is not None and _strip(a).extent.start.offset == x.extent.start.offset for i, a in enumerate(q.get_arguments())): continue
        if q is None or q.kind != K.UNARY_OPERATOR or not u.text(q).startswith("*"): bad.add(h); continue
        w = u.up(q)
        if w is not None and (w.kind == K.BINARY_OPERATOR and u.op(w) == "=" and _strip(_kids(w)[0]).hash == q.hash or w.kind == K.UNARY_OPERATOR and u.text(w).startswith("&")): bad.add(h); continue
        a, b = q.extent.start.offset, q.extent.end.offset
        if u.src[a - 1:a] == b"(" and u.src[b:b + 1] == b")" and re.match(rb"\)\s*->", u.src[b:]): a -= 1; b += 1
        uses[h].append((a, b, x.spelling))
    grew = True
    while grew:
        grew = False
        for h in cand:
            if h in bad and to[h] - bad: bad |= to[h]; grew = True
    good = [h for h in cand if h not in bad]
    if not good: return 0
    edits = []
    for h in good:
        f, i, p = cand[h]; edits += uses[h]; T = p.type.get_canonical().get_pointee().get_pointee().spelling.replace("(anonymous namespace)::", "")
        for d, _ in _walk(u.tu.cursor):
            if d.kind == K.FUNCTION_DECL and _mine(d, path) and d.canonical.hash == f.canonical.hash:
                q = list(d.get_arguments())[i]; edits.append((q.extent.start.offset, q.extent.end.offset, f"{T}* {q.spelling}"))
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "read_heads") else len(good)

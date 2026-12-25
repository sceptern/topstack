"""V78: a pointer to a link, `T** c`, becomes the node that holds the link.

    T** c = &head;                      T* c_at = nullptr; T* c_v = head;
    while (*c) c = &(*c)->next;    ->   while (c_v) { c_at = c_v; c_v = c_at->next; }
    *c = n;                             c_v = n; if (c_at == nullptr) { head = c_v; } else { c_at->next = c_v; }

`c_at` is null while c is the address of where it started (a variable, `*p` of a `T** p` parameter, or a field of an
object); `c_v` is what `*c` would give. c may move over several fields of one struct (a tree's `left` and `right`): `c_f` says
which. Kept as written where c is used in any other way, or where the function writes one of these fields, or the start, other than through c
while `*c` is read: then `c_v` might be out of date."""
import re
import clang.cindex as cl
from certify_rewrites import K, _parse, _bodies, _walk, _kids, _txt, _apply, _semi_end, _body, _binop, _mine, _indent_at

TK = cl.TypeKind


def _ty(t): return t.spelling.replace("(anonymous namespace)::", "").replace("struct ", "")


def _peel(x):
    while x.kind in (K.PAREN_EXPR, K.UNEXPOSED_EXPR) and len(_kids(x)) == 1: x = _kids(x)[0]
    return x


def _addr(x, src):
    """`&e`: e, or None."""
    x = _peel(x)
    return _peel(_kids(x)[0]) if x.kind == K.UNARY_OPERATOR and _txt(src, x).startswith("&") and len(_kids(x)) == 1 else None


def _field(e, src):
    """`o->f` or `o.f`: (o, '->' or '.', f), or None."""
    if e.kind != K.MEMBER_REF_EXPR or len(_kids(e)) != 1: return None
    o = _kids(e)[0]; t = src[o.extent.end.offset:e.extent.end.offset].decode(errors="replace").strip()
    m = re.fullmatch(r"(->|\.)\s*(\w+)", t)
    return (_peel(o), m[1], m[2]) if m else None


def _one(fn, d, src, up):
    """The edits for the variable d (`T** c`) of fn, or None."""
    n = d.spelling; T = d.type.get_canonical().get_pointee().get_pointee(); rec = T.get_canonical().get_declaration()
    if rec is None or rec.kind not in (K.STRUCT_DECL, K.CLASS_DECL): return None
    body = _body(fn); hh = d.hash
    ref = lambda x: x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == hh
    uses = [x for x, _ in _walk(fn) if ref(x)]
    if any(x.kind == K.LAMBDA_EXPR for x, _ in _walk(body)): return None

    def parent(x):
        p = up.get(x.hash)
        while p is not None and p.kind in (K.PAREN_EXPR, K.UNEXPOSED_EXPR): x, p = p, up.get(p.hash)
        return x, p
    def deref(x):
        """x is c and stands in `*c`: the `*c` expression, or None."""
        _, p = parent(x)
        return p if p is not None and p.kind == K.UNARY_OPERATOR and _txt(src, p).startswith("*") else None
    def stmt(x):
        """x, up through parentheses, is a statement of its own."""
        y, p = parent(x)
        return p is not None and (p.kind == K.COMPOUND_STMT or p.kind in (K.IF_STMT, K.WHILE_STMT, K.FOR_STMT) and _kids(p)[0].hash != y.hash and (p.kind != K.FOR_STMT or _kids(p)[-1].hash == y.hash))
    at, v, fv = f"{n}_at", f"{n}_v", f"{n}_f"
    names = {x.spelling for x, _ in _walk(fn)}
    while {at, v, fv} & names: at, v, fv = at + "_", v + "_", fv + "_"
    reads, moves, writes = [], [], []
    for x in uses:
        dr = deref(x)
        if dr is None:
            y, p = parent(x)
            if p is not None and p.kind == K.BINARY_OPERATOR and _binop(p, src) == "=" and _peel(_kids(p)[0]).hash == x.hash and stmt(p): moves.append(p); continue
            return None
        y, p = parent(dr)
        if p is not None and p.kind == K.BINARY_OPERATOR and _binop(p, src) == "=" and _peel(_kids(p)[0]).hash == dr.hash:
            if not stmt(p): return None
            writes.append(p)
        elif p is not None and p.kind == K.UNARY_OPERATOR and _txt(src, p).startswith("&"): return None
        else: reads.append(dr)
    # what c is set to
    init = [k for k in _kids(d) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
    if len(init) > 1: return None
    fields, start = [], []

    def target(e):
        """('start', text) | ('move', o expression, field) | None"""
        a = _addr(e, src); e = _peel(e)
        if a is None:
            if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.kind == K.PARM_DECL and e.type.get_canonical().spelling == d.type.get_canonical().spelling: return ("start", f"*{e.spelling}", e.referenced)
            return None
        if a.kind == K.DECL_REF_EXPR and a.referenced is not None and a.referenced.kind in (K.VAR_DECL, K.PARM_DECL): return ("start", a.spelling, a.referenced)
        f = _field(a, src)
        if f is None: return None
        o, op, name = f; ot = o.type.get_canonical(); ot = ot.get_pointee().get_canonical() if ot.kind == TK.POINTER else ot
        if op == "->" and ot.get_declaration().hash == rec.hash: return ("move", o, name)
        if o.kind in (K.DECL_REF_EXPR, K.CXX_THIS_EXPR): return ("start", _txt(src, a), o.referenced if o.kind == K.DECL_REF_EXPR else None)
        return None
    goals = []
    for m, e in [(None, i) for i in init] + [(m, _kids(m)[1]) for m in moves]:
        e = _peel(e)
        if e.kind == K.CONDITIONAL_OPERATOR and m is not None:
            c0, a, b = _kids(e); g = (target(a), target(b)); goals.append((m, c0, g))
            if None in g or any(z[0] != "move" for z in g): return None
            for z in g: fields.append(z[2])
        else:
            g = target(e)
            if g is None: return None
            goals.append((m, None, g))
            (start.append(g) if g[0] == "start" else fields.append(g[2]))
    if not init: goals.insert(0, (None, None, None))
    if len({s[1] for s in start}) > 1 or not goals[1:] and not init: return None
    fs = list(dict.fromkeys(fields)); base = start[0][1] if start else None
    # is c_v up to date? no other write of the start or of these fields, no call that could make one, while *c is read
    inside = lambda x, zs: any(z.extent.start.offset <= x.extent.start.offset and x.extent.end.offset <= z.extent.end.offset for z in zs)
    if start and start[0][2] is not None and base != start[0][2].spelling:        # `*p` or `o->f`: p and o stay what they are
        for x, _ in _walk(body):
            if x.kind == K.BINARY_OPERATOR and _binop(x, src) == "=":
                l = _peel(_kids(x)[0])
                if l.kind == K.DECL_REF_EXPR and l.referenced is not None and l.referenced.hash == start[0][2].hash: return None
    held = {_peel(z[1]).referenced.hash for m, c0, g in goals if g for z in (g if isinstance(g[0], tuple) else (g,)) if z[0] == "move" and _peel(z[1]).kind == K.DECL_REF_EXPR}

    def fresh(o):
        """o is a local that starts as a new object and is never set again, and c does not stand on it."""
        d1 = o.referenced if o.kind == K.DECL_REF_EXPR else None
        if d1 is None or d1.kind != K.VAR_DECL or d1.hash in held or not _kids(d1): return False
        if not re.search(r"\bnew\b|\bheap_new<|\b(?:malloc|calloc)\s*\(", _txt(src, _kids(d1)[-1])): return False
        return not any(z.kind == K.BINARY_OPERATOR and _binop(z, src) == "=" and _peel(_kids(z)[0]).kind == K.DECL_REF_EXPR and _peel(_kids(z)[0]).referenced is not None
                       and _peel(_kids(z)[0]).referenced.hash == d1.hash for z, _ in _walk(body))
    if reads:
        for x, _ in _walk(body):
            if x.extent.start.offset < d.extent.end.offset or inside(x, writes): continue
            if x.kind == K.BINARY_OPERATOR and _binop(x, src) == "=":
                l = _peel(_kids(x)[0]); lt = _txt(src, l); f = _field(l, src)
                if base and re.sub(r"\s", "", lt).strip("()") == re.sub(r"\s", "", base): return None
                if f and f[2] in fs and not deref_of(f[0], ref, src) and not fresh(f[0]): return None
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and any(
                    a.type.get_canonical().kind == TK.POINTER and a.type.get_canonical().get_pointee().get_canonical().get_declaration().hash == rec.hash for a in x.get_arguments()):
                q = x.referenced.get_definition()
                if q is None or any(_field(_peel(_kids(z)[0]), src) and _field(_peel(_kids(z)[0]), src)[2] in fs for z, _ in _walk(q) if z.kind == K.BINARY_OPERATOR and _binop(z, src) == "="): return None

    def loose(x):
        p = parent(x)[1]
        return p is not None and p.kind == K.COMPOUND_STMT
    def sub(a, b):
        """The text from a to b with every `*c` in it read from c_v."""
        t = src[a:b]; out = []
        for r in reads:
            s, e = r.extent.start.offset, r.extent.end.offset
            if a <= s and e <= b:
                p = up.get(r.hash)
                if p is not None and p.kind == K.PAREN_EXPR and a <= p.extent.start.offset and p.extent.end.offset <= b: s, e = p.extent.start.offset, p.extent.end.offset
                out.append((s - a, e - a))
        for s, e in sorted(set(out), reverse=True): t = t[:s] + v.encode() + t[e:]
        return t.decode(errors="replace")
    ty = _ty(T).rstrip(" *"); many = len(fs) > 1; edits = []

    def go(g):
        if g[0] == "start": return f"{at} = nullptr; {v} = {base};" + (f" {fv} = 0;" if many else "")
        o = sub(g[1].extent.start.offset, g[1].extent.end.offset)
        return f"{at} = {o}; {v} = {at}->{g[2]};" + (f" {fv} = {fs.index(g[2])};" if many else "")
    for m, c0, g in goals:
        if m is None:
            ds = up.get(d.hash)
            if ds is None or ds.kind != K.DECL_STMT or len(_kids(ds)) != 1: return None
            p = up.get(ds.hash); s0, s1 = ds.extent.start.offset, ds.extent.end.offset
            decl = f"{ty}* {at} = nullptr; {ty}* {v} = {base if g and g[0] == 'start' else 'nullptr'};" + (f" int {fv} = 0;" if many else "")
            if g and g[0] == "move": decl += " " + go(g)
            if p is None or p.kind == K.FOR_STMT: return None
            edits.append((s0, _semi_end(src, s1), decl)); continue
        t = go(g) if c0 is None else f"if ({sub(c0.extent.start.offset, c0.extent.end.offset)}) {{ {go(g[0])} }} else {{ {go(g[1])} }}"
        edits.append((m.extent.start.offset, _semi_end(src, m.extent.end.offset), t if loose(m) else "{ " + t + " }"))
    for w in writes:
        r = _kids(w)[1]; val = sub(r.extent.start.offset, r.extent.end.offset); st = []
        for i, f in enumerate(fs): st.append(f"{at}->{f} = {v};")
        if not fs: put = f"{base} = {v};"
        else:
            inner = st[-1]
            for i in range(len(fs) - 2, -1, -1): inner = f"if ({fv} == {i}) {{ {st[i]} }} else {{ {inner} }}"
            put = f"if ({at} == nullptr) {{ {base} = {v}; }} else {{ {inner} }}" if base else inner
        edits.append((w.extent.start.offset, _semi_end(src, w.extent.end.offset), f"{v} = {val}; {put}" if loose(w) else "{ " + f"{v} = {val}; {put}" + " }"))
    done = [(a, b) for a, b, _ in edits]
    for r in reads:
        s, e = r.extent.start.offset, r.extent.end.offset; p = up.get(r.hash)
        if any(a <= s and e <= b for a, b in done): continue
        if p is not None and p.kind == K.PAREN_EXPR: s, e = p.extent.start.offset, p.extent.end.offset
        # the brackets of `while (*c)` belong to the statement: clang gives them no node
        edits.append((s, e, v))
    return edits


def deref_of(o, ref, src):
    """o is `*c`."""
    o = _peel(o)
    return o.kind == K.UNARY_OPERATOR and _txt(src, o).startswith("*") and ref(_peel(_kids(o)[0]))


def link_pointers(path, flags):
    done = 0; skip = set()
    while done < 60:
        tu, errs = _parse(path, flags)
        if errs: return done
        src = path.read_bytes(); hit = None
        for fn in _bodies(tu, path):
            up = {}
            for x, p in _walk(fn): up[x.hash] = p
            for x, _ in _walk(_body(fn)):
                t = x.type.get_canonical() if x.kind == K.VAR_DECL else None
                if t is None or t.kind != TK.POINTER or t.get_pointee().get_canonical().kind != TK.POINTER or (fn.spelling, x.spelling, x.extent.start.line) in skip: continue
                e = _one(fn, x, src, up)
                if e: hit = (fn.spelling, x.spelling, x.extent.start.line), e; break
                skip.add((fn.spelling, x.spelling, x.extent.start.line))
            if hit: break
        if hit is None: return done
        _apply(path, src, sorted(hit[1]))
        errs = _parse(path, flags)[1]
        if errs:
            import array_rewrites
            if array_rewrites.DEBUG: print("    [links]", hit[0], errs[0] if isinstance(errs, list) else errs)
            path.write_bytes(src); skip.add(hit[0]); continue
        done += 1
    return done


def valued_ref_params(path, flags):
    """V78: `bool add(T*& p, int k)`, which re-points the caller's pointer and also returns a number, hands the number back through a last parameter:

        return add(p->left, k);      bool r = false; add(p->left, k, r); return r;

    so that the rules for `void add(T*& p, ...)` take it from there."""
    import certify_rewrites as cr
    from array_rewrites import Unit, refused, fresh, _el, brace_all
    n = 0; braced = False; skip = set(); first = path.read_bytes()
    while n < 12:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f in u.fns:
            if f.kind != K.FUNCTION_DECL or f.spelling in skip or not _el(f.result_type) or f.result_type.get_canonical().kind in (cl.TypeKind.POINTER, cl.TypeKind.RECORD): continue
            ps = list(f.get_arguments())
            if not any(p.type.get_canonical().kind == cl.TypeKind.LVALUEREFERENCE and p.type.get_canonical().get_pointee().get_canonical().kind == cl.TypeKind.POINTER for p in ps): continue
            if not braced:
                for g in (cr.brace_bodies, cr.brace_ifs, brace_all): g(path, flags)
                braced = True; hit = "again"; break
            ty = f.result_type.spelling; r = fresh(u.src, "r"); h = u.src[f.extent.start.offset:cr._body(f).extent.start.offset].decode(errors="replace")
            at = f.location.offset - f.extent.start.offset; i = h.index("(", at); d = 1; j = i + 1
            while d: d += {"(": 1, ")": -1}.get(h[j], 0); j += 1
            edits = [(f.extent.start.offset, f.location.offset, re.sub(r"\S[\s\S]*$", "", h[:at]) + ("static " if "static" in h[:at] else "") + "void "), (f.extent.start.offset + j - 1, f.extent.start.offset + j - 1, f", {ty}& {r}")]
            ok = len([1 for x, _ in _walk(u.tu.cursor) if x.kind == K.FUNCTION_DECL and x.spelling == f.spelling and _mine(x, path)]) == 1; inner = {}
            for x, _ in _walk(u.tu.cursor):
                if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical.hash != f.canonical.hash: continue
                st = u.stmt(x); a = list(x.get_arguments())
                if st is None or u.maybe(x, st) or st.hash in inner or not a: ok = False; break
                inner[st.hash] = x; v = fresh(u.src, f"r{len(inner)}_"); ind = _indent_at(u.src, st.extent.start.offset); s, e = x.extent.start.offset, x.extent.end.offset
                call = u.src[s:e - 1].decode(errors="replace") + f", {v});"; z = "false" if f.result_type.get_canonical().kind == cl.TypeKind.BOOL else "0"
                if st.kind == K.RETURN_STMT and u.fn(x).hash == f.hash:
                    t = u.src[st.extent.start.offset + 6:s].decode(errors="replace") + v + u.src[e:st.extent.end.offset].decode(errors="replace")
                    edits.append((st.extent.start.offset, st.extent.end.offset, f"{ty} {v} = {z}; {call} {r} = {t.strip()}; return")); continue
                if u.is_stmt(x): edits.append((s, e + len(re.match(rb"\s*;?", u.src[e:])[0]), f"{ty} {v} = {z}; {call}")); continue
                edits += [(st.extent.start.offset, st.extent.start.offset, f"{ty} {v} = {z}; {call}\n{ind}"), (s, e, v)]
            for x, p in _walk(cr._body(f)):
                if x.kind == K.LAMBDA_EXPR: ok = False
                if x.kind != K.RETURN_STMT or x.hash in inner: continue
                if p.kind != K.COMPOUND_STMT: ok = False; break
                edits.append((x.extent.start.offset, x.extent.end.offset, f"{r} = {u.src[x.extent.start.offset + 6:x.extent.end.offset].decode(errors='replace').strip()}; return"))
            if not ok or not inner: skip.add(f.spelling); continue
            hit = f.spelling; break
        if hit is None:
            if not n and braced: path.write_bytes(first)
            return n
        if hit == "again": continue
        _apply(path, u.src, sorted(edits))
        if refused(path, u.src, flags, "valued_ref_params"): skip.add(hit); continue
        n += 1
    return n

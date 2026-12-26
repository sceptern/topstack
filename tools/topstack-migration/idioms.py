"""V74: standard containers that have an everyday TopStack form of their own.

  heap_queues   a local `std::priority_queue` of numbers or of pointers to the file's structs becomes a
                GrowBuf kept as a heap, with a push and a pop made for its comparison. They move elements
                exactly as libstdc++ does, so equal ones come out in the same order.
  queue_reads   `p->f = q.front();` reads the element into a variable first, the form ptr_bufs takes
"""
import re
import clang.cindex as cl
from certify_rewrites import K, ROOT, _parse, _fns, _bodies, _walk, _kids, _strip, _txt, _apply, _semi_end, _indent_at, _body, _mine, _tmp, _return_for
from c_rewrites import NUM, zero

TK = cl.TypeKind


def _pq(t):
    """(element type, comparison's text or None) of a std::priority_queue type."""
    c = t.get_canonical()
    if c.get_declaration().spelling != "priority_queue" or c.get_num_template_arguments() < 1: return None
    return c.get_template_argument_type(0), (c.get_template_argument_type(2) if c.get_num_template_arguments() > 2 else None)


def _less(tu, path, src, et, cmp, a, b):
    """C++ text for comp(a, b), or None: std::less, std::greater, or a struct of the file whose
    operator() is one return of an expression over its two parameters."""
    d = cmp.get_canonical().get_declaration() if cmp is not None else None
    if d is not None and d.spelling in ("less", "greater") and et.get_canonical().kind == TK.RECORD:
        if d.spelling == "greater": a, b = b, a
        S = et.get_canonical().get_declaration()
        if S.spelling.startswith("topstack_pair_"): return f"{a}.first < {b}.first || (!({b}.first < {a}.first) && {a}.second < {b}.second)"
        want = "operator<" if d.spelling == "less" else "operator>"
        if want == "operator>": a, b = b, a
        return _written_less(tu, path, src, S, want, a, b)
    if d is None or d.spelling == "less": return f"{a} < {b}" if et.get_canonical().kind != TK.POINTER else None
    if d.spelling == "greater": return f"{a} > {b}" if et.get_canonical().kind != TK.POINTER else None
    if not _mine(d, path): return None
    d = d.get_definition()
    ops = [m for m in _kids(d) if m.kind == K.CXX_METHOD and m.spelling == "operator()"] if d is not None else []
    if len(ops) != 1 or any(m.kind == K.FIELD_DECL for m in _kids(d)): return None
    ps = list(ops[0].get_arguments()); body = _body(ops[0]); st = _kids(body) if body is not None else []
    if len(ps) != 2 or len(st) != 1 or st[0].kind != K.RETURN_STMT or not _kids(st[0]): return None
    e = _kids(st[0])[0]; base = e.extent.start.offset; t = src[base:e.extent.end.offset]
    if any(x.kind in (K.CALL_EXPR, K.LAMBDA_EXPR) for x, _ in _walk(e)): return None
    subs = sorted(((x.extent.start.offset - base, x.extent.end.offset - base, a if x.referenced.hash == ps[0].hash else b) for x, _ in _walk(e)
                   if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in (ps[0].hash, ps[1].hash)), reverse=True)
    if any(x.kind == K.DECL_REF_EXPR and (x.referenced is None or x.referenced.hash not in (ps[0].hash, ps[1].hash)) for x, _ in _walk(e)): return None
    for s, z, n in subs: t = t[:s] + n.encode() + t[z:]
    return t.decode(errors="replace")


def _plain_fields(t):
    d = t.get_canonical().get_declaration(); d = d.get_definition() or d
    fs = [k for k in _kids(d) if k.kind == K.FIELD_DECL]
    if not fs or any(k.kind in (K.CXX_BASE_SPECIFIER, K.DESTRUCTOR, K.CONSTRUCTOR) for k in _kids(d)): return None
    return [k.spelling for k in fs] if all(k.type.get_canonical().kind in NUM or k.type.get_canonical().kind == TK.BOOL or k.type.get_canonical().spelling == "topstack::Str" for k in fs) else None


def _written_less(tu, path, src, S, want, a, b):
    """The struct's own comparison, `bool operator<(const S& o) const { return time > o.time; }` or one of two parameters, as an expression over a and b."""
    for f, _ in _walk(tu.cursor):
        if f.spelling != want or f.kind not in (K.CXX_METHOD, K.FUNCTION_DECL) or not _mine(f, path) or _body(f) is None: continue
        ps = list(f.get_arguments()); own = f.kind == K.CXX_METHOD; st = _kids(_body(f))
        if own and f.semantic_parent.spelling != S.spelling or len(ps) + own != 2 or len(st) != 1 or st[0].kind != K.RETURN_STMT: continue
        if not own and S.spelling not in ps[0].type.spelling: continue
        e = _kids(st[0])[0]; base = e.extent.start.offset; t = src[base:e.extent.end.offset]; subs = []
        for x, _ in _walk(e):
            s, z = x.extent.start.offset - base, x.extent.end.offset - base
            if x.kind in (K.CALL_EXPR, K.LAMBDA_EXPR): return None
            if x.kind == K.CXX_THIS_EXPR and t[s:z] == b"this": return None
            if x.kind == K.DECL_REF_EXPR:
                n = next((i for i, p in enumerate(ps) if x.referenced is not None and x.referenced.hash == p.hash), None)
                if n is None: return None
                subs.append((s, z, b if own or n == 1 else a))
            if own and x.kind == K.MEMBER_REF_EXPR and re.fullmatch(rb"\w+", t[s:z]): subs.append((s, s, a + "."))
        for s, z, n in sorted(set(subs), reverse=True): t = t[:s] + n.encode() + t[z:]
        return t.decode()
    return None


HEAP2 = None                                             # HEAP where the buffer's size is the queue's (made below)


def struct_heap(f, T, fs, less):
    """HEAP for a struct: certified code copies a buffer's struct field by field."""
    t = HEAP2.format(f=f, T=T, E=T, p="", mk="@MK@", less=less, null="").replace("@MK@", T + "{" + ", ".join("x." + k for k in fs) + "}")
    t = re.sub(rf"(?m)^(\s*){T} (\w+) = (h\[[^\]]+\]);", lambda m: f"{m[1]}{T} {m[2]}{{{', '.join(f'{m[3]}.{k}' for k in fs)}}};", t)
    return re.sub(r"(?m)^(\s*)(h\[\w+\]) = (\w+);", lambda m: m[1] + " ".join(f"{m[2]}.{k} = {m[3]}.{k};" for k in fs), t)


HEAP = """// (was std::priority_queue: a heap of the first `n` elements, moved as libstdc++ moves them)
static bool {f}_less({T} a, {T} b) {{
{null}    return {less};
}}
static void {f}_up(topstack::GrowBuf<{E}>& h, int hole, {T} x) {{
    int i = hole;
    while (i > 0) {{
        int up = (i - 1) / 2;
        {T} a = h[up]{p};
        bool lower = {f}_less(a, x);
        if (!lower) {{ break; }}
        h[i]{p} = a;
        i = up;
    }}
    h[i]{p} = x;
}}
static void {f}_push(topstack::GrowBuf<{E}>& h, int n, {T} x) {{
    if (n >= static_cast<int>(h.size())) {{
        if (!h.push({mk})) std::abort();
    }}
    {f}_up(h, n, x);
}}
static {T} {f}_top(topstack::GrowBuf<{E}>& h) {{
    {T} x = h[0]{p};
    return x;
}}
static void {f}_pop(topstack::GrowBuf<{E}>& h, int n) {{
    int len = n - 1;
    if (len < 1) return;
    {T} x = h[len]{p};
    int hole = 0;
    int c = 0;
    while (c < (len - 1) / 2) {{
        c = 2 * c + 2;
        {T} r = h[c]{p};
        {T} l = h[c - 1]{p};
        bool lower = {f}_less(r, l);
        if (lower) {{ c = c - 1; }}
        {T} up = h[c]{p};
        h[hole]{p} = up;
        hole = c;
    }}
    if (len % 2 == 0 && c == (len - 2) / 2) {{
        c = 2 * c + 1;
        {T} last = h[c]{p};
        h[hole]{p} = last;
        hole = c;
    }}
    {f}_up(h, hole, x);
}}

"""
HEAP2 = (HEAP.replace("a heap of the first `n` elements, moved", "a heap, its elements moved")
         .replace("""static void {f}_push(topstack::GrowBuf<{E}>& h, int n, {T} x) {{
    if (n >= static_cast<int>(h.size())) {{
        if (!h.push({mk})) std::abort();
    }}
    {f}_up(h, n, x);""", """static void {f}_push(topstack::GrowBuf<{E}>& h, {T} x) {{
    int n = static_cast<int>(h.size());
    if (!h.push({mk})) std::abort();
    {f}_up(h, n, x);""")
         .replace("""static void {f}_pop(topstack::GrowBuf<{E}>& h, int n) {{
    int len = n - 1;
    if (len < 1) return;""", """static void {f}_pop(topstack::GrowBuf<{E}>& h) {{
    int len = static_cast<int>(h.size()) - 1;
    if (len < 1) {{ h.clear(); return; }}""")
         .replace("""    {f}_up(h, hole, x);
}}

""", """    {f}_up(h, hole, x);
    h.truncate(h.size() - 1);
}}

"""))


def heap_queues(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fns = _bodies(tu, path)
    for f in fns:
        ret = _return_for(f)
        if ret is None: continue
        up = {x.hash: p for x, p in _walk(f)}
        def real(x):
            p = up.get(x.hash)
            while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): x, p = p, up.get(p.hash)
            return x, p
        for v, par in _walk(f):
            if v.kind != K.VAR_DECL or par is None or par.kind != K.DECL_STMT or len(_kids(par)) != 1: continue
            q = _pq(v.type)
            if q is None or re.search(r"[({]", _txt(src, v).split(v.spelling)[-1]): continue
            et, cmp = q; ck = et.get_canonical()
            isptr = ck.kind == TK.POINTER
            if isptr:
                rec = ck.get_pointee().get_canonical().get_declaration()
                if ck.get_pointee().get_canonical().kind != TK.RECORD or not _mine(rec, path): continue
                T, E, p, mk = f"{rec.spelling}*", f"topstack_{rec.spelling}_ref", ".p", f"topstack_{rec.spelling}_ref{{x}}"
            elif ck.kind in NUM: T = E = NUM[ck.kind]; p, mk = "", "x"
            elif ck.kind == TK.RECORD and _mine(ck.get_declaration(), path) and _plain_fields(ck): T = E = ck.get_declaration().spelling; p, mk = "", "x"      # V85
            else: continue
            less = _less(tu, path, src, et, cmp, "a", "b")
            if less is None: continue
            name = v.spelling; fn = f"topstack_{name}"; k = 2
            while re.search(rf"\b{fn}_(push|up|n)\b".encode(), src): fn = f"topstack_{name}{k}"; k += 1
            cnt, edits, ok = f"{fn}_n", [], True
            own_size = not isptr                              # V85: of numbers and structs, the buffer holds the queue and nothing else, so its size needs no count beside it
            for x, pp in _walk(f):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
                _, m = real(x)
                if m is None or m.kind != K.MEMBER_REF_EXPR: ok = False; break
                call = up.get(m.hash)
                if call is None or call.kind != K.CALL_EXPR: ok = False; break
                _, st = real(call); s, e = call.extent.start.offset, call.extent.end.offset; ind = _indent_at(src, s)
                stmt = st is not None and st.kind == K.COMPOUND_STMT; a = list(call.get_arguments())
                if m.spelling == "push" and stmt and len(a) == 1:
                    t = _txt(src, a[0]); pre = ""
                    if not re.fullmatch(r"\w+", t): n = _tmp("e"); z = re.sub(rf"^{re.escape(T)}\s*(?=\{{)", "", t); pre = f"{T} {n}{z};\n{ind}" if ck.kind == TK.RECORD and z.startswith("{") else f"{T} {n} = {t};\n{ind}"; t = n
                    edits.append((s, _semi_end(src, e), f"{pre}{fn}_push({name}, {t});" if own_size else f"{pre}{fn}_push({name}, {cnt}, {t});\n{ind}{cnt} = {cnt} + 1;"))
                elif m.spelling == "pop" and stmt:
                    edits.append((s, _semi_end(src, e), f"{fn}_pop({name});" if own_size else f"{fn}_pop({name}, {cnt});\n{ind}{cnt} = {cnt} - 1;"))
                elif m.spelling == "top":                      # in a statement that starts by running it
                    y, w = call, st
                    while w is not None and w.kind not in (K.COMPOUND_STMT, K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.DO_STMT):
                        y, w = w, up.get(w.hash)
                    if w is None or w.kind != K.COMPOUND_STMT: ok = False; break
                    if y.kind == K.DECL_STMT and st is not None and st.kind == K.VAR_DECL: edits.append((s, e, f"{fn}_top({name})"))
                    else:
                        n = _tmp("e"); o = y.extent.start.offset
                        edits += [(o, o, f"{T} {n} = {fn}_top({name});\n{_indent_at(src, o)}"), (s, e, n)]
                elif m.spelling == "empty": edits.append((s, e, f"({name}.size() == 0)" if own_size else f"({cnt} <= 0)"))
                elif m.spelling == "size": edits.append((s, e, f"static_cast<int>({name}.size())" if own_size else cnt))
                else: ok = False; break
            if not ok: continue
            o, e = par.extent.start.offset, _semi_end(src, par.extent.end.offset)
            edits.append((o, e, f"topstack::GrowBuf<{E}> {name};" + ("" if own_size else f"\n{_indent_at(src, o)}int {cnt} = 0;")))
            pre = ""
            if isptr and f"struct {E} ".encode() not in src:              # right after the struct: other passes use it too
                d = rec.get_definition() or rec; o = _semi_end(src, d.extent.end.offset)
                edits.append((o, o, f"\nstruct {E} {{ {T} p = nullptr; }};\n"))
            if ck.kind == TK.RECORD: pre += struct_heap(fn, T, _plain_fields(ck), less)
            else: pre += (HEAP2 if own_size else HEAP).format(f=fn, T=T, E=E, p=p, mk=mk, less=less, null="    if (a == nullptr || b == nullptr) return false;\n" if isptr else "")
            at, q0 = f.extent.start.offset, f.lexical_parent
            while q0 is not None and q0.kind in (K.CLASS_DECL, K.STRUCT_DECL): at, q0 = q0.extent.start.offset, q0.lexical_parent      # V85: a method's: before its class
            ls = src.rfind(b"\n", 0, at) + 1; edits.append((ls, ls, pre))
            if b"topstack/grow_buf.hpp" not in src: edits.append((0, 0, "#include <topstack/grow_buf.hpp>\n"))
            _apply(path, src, edits)
            if _parse(path, flags)[1]: path.write_bytes(src); return 0
            return 1 + heap_queues(path, flags)
    return 0


def queue_reads(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _bodies(tu, path):
        up = {x.hash: p for x, p in _walk(f)}
        for x, p in _walk(f):
            if x.kind != K.CALL_EXPR or x.spelling not in ("front", "top", "back") or list(x.get_arguments()): continue
            t = x.type.get_canonical(); t = t.get_pointee().get_canonical() if t.kind == TK.LVALUEREFERENCE else t
            if t.kind != TK.POINTER: continue
            y = p
            while y is not None and y.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): y = up.get(y.hash)
            if y is None: continue
            if y.kind == K.BINARY_OPERATOR and up.get(y.hash) is not None and up[y.hash].kind == K.COMPOUND_STMT:
                l = _strip(_kids(y)[0])
                if l.kind != K.MEMBER_REF_EXPR or _strip(_kids(y)[1]).hash != x.hash and _kids(y)[1].extent != x.extent: continue
                st = y
            else:                                         # V75: `q.top()->f`, `f(q.front())`: named just before its statement
                if y.kind == K.VAR_DECL: continue
                st, z = y, x; ok = True
                while st is not None:
                    q = up.get(st.hash)
                    if st.kind in (K.CONDITIONAL_OPERATOR, K.LAMBDA_EXPR) or st.kind == K.BINARY_OPERATOR and re.search(r"&&|\|\|", _txt(src, st)): ok = False; break
                    if q is None or q.kind == K.COMPOUND_STMT: break
                    if q.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.SWITCH_STMT, K.CASE_STMT) or q.kind == K.IF_STMT and _kids(q)[0].hash != st.hash: ok = False; break
                    st = q
                if not ok or st is None or up.get(st.hash) is None: continue
                body = _txt(src, _kids(st)[0]) if st.kind == K.IF_STMT else _txt(src, st)
                q0 = _strip(_kids(_strip(_kids(x)[0]))[0]) if _kids(x) and _kids(_strip(_kids(x)[0])) else None
                if q0 is None or q0.kind != K.DECL_REF_EXPR or re.search(rf"\b{q0.spelling}\s*\.\s*(push|pop|emplace|clear)", body): continue
            n = _tmp("e"); o = st.extent.start.offset
            edits += [(o, o, f"{re.sub(r' *const$', '', t.spelling)} {n} = {_txt(src, x)};\n{_indent_at(src, o)}"), (x.extent.start.offset, x.extent.end.offset, n)]
    if edits: _apply(path, src, edits)
    return len(edits) // 2


def plain_queues(path, flags):
    """A local std::deque or std::list of pointers used only as a queue (push_back, front, pop_front,
    empty, size, clear at the end) becomes a std::queue, which ptr_bufs then takes."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    names = {"push_back": "push", "pop_front": "pop", "front": "front", "empty": "empty", "size": "size"}
    for f in _bodies(tu, path):
        up = {x.hash: p for x, p in _walk(f)}
        for v, par in _walk(f):
            if v.kind != K.VAR_DECL or par is None or par.kind != K.DECL_STMT or len(_kids(par)) != 1: continue
            c = v.type.get_canonical(); t = _txt(src, v)
            if c.get_declaration().spelling not in ("deque", "list") or c.get_num_template_arguments() < 1 or c.get_template_argument_type(0).get_canonical().kind != TK.POINTER: continue
            m = re.match(r"(?:std::)?(?:deque|list)\s*<\s*([\w:]+\s*\*)\s*>\s*\w+$", t)
            if not m: continue
            ed, ok = [], True
            for x, p in _walk(f):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
                while p is not None and p.kind == K.UNEXPOSED_EXPR: p = up.get(p.hash)
                if p is None or p.kind != K.MEMBER_REF_EXPR or p.spelling not in names or up.get(p.hash) is None or up[p.hash].kind != K.CALL_EXPR: ok = False; break
                e = p.extent.end.offset; ed.append((e - len(p.spelling), e, names[p.spelling]))
            if not ok or not ed: continue
            edits += ed + [(v.extent.start.offset, v.location.offset, f"std::queue<{m[1]}> ")]; n += 1
    if not edits: return 0
    if b"#include <queue>" not in src: edits.append((0, 0, "#include <queue>\n"))
    _apply(path, src, edits)
    return n


def pointer_choices(path, flags):
    """`return !a ? b : !b ? a : r;` of a pointer becomes ifs that return."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _bodies(tu, path):
        if f.result_type.get_canonical().kind != TK.POINTER: continue
        for r, p in _walk(f):
            if r.kind != K.RETURN_STMT or p is None or p.kind != K.COMPOUND_STMT or not _kids(r): continue
            e = _strip(_kids(r)[0])
            if e.kind != K.CONDITIONAL_OPERATOR: continue
            ind = _indent_at(src, r.extent.start.offset)
            def out(e, ind):
                e = _strip(e)
                if e.kind != K.CONDITIONAL_OPERATOR: return f"{ind}return {_txt(src, e)};"
                c, a, b = _kids(e)
                return f"{ind}if ({_txt(src, c)}) {{\n{out(a, ind + '    ')}\n{ind}}}\n{out(b, ind)}"
            edits.append((r.extent.start.offset, _semi_end(src, r.extent.end.offset), out(e, ind).lstrip()))
    if edits: _apply(path, src, edits)
    return len(edits)


def call_fields(path, flags):
    """`cout << f(a)->data;`: the pointer f gives goes into a variable first."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; mine = {f.canonical.hash for f in _bodies(tu, path)}
    from certify_rewrites import _stmt_lists, _has_block
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.IF_STMT, K.SWITCH_STMT, K.CASE_STMT, K.DEFAULT_STMT) or _has_block(st): continue
            hits = [x for x, p in _walk(st) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in mine
                    and x.type.get_canonical().kind == TK.POINTER and p is not None]
            hits = [x for x in hits if any(m.kind == K.MEMBER_REF_EXPR and _kids(m) and _strip(_kids(m)[0]).hash == x.hash for m, _ in _walk(st))]
            own = [c for c, _ in _walk(st) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in mine]
            # one call only, and not behind && || or ?:
            if len(hits) != 1 or len(own) != 1 or any(z.kind in (K.CONDITIONAL_OPERATOR, K.LAMBDA_EXPR) or z.kind == K.BINARY_OPERATOR and re.search(r"&&|\|\|", _txt(src, z)) for z, _ in _walk(st)): continue
            x = hits[0]; n = _tmp("f"); o = st.extent.start.offset
            edits += [(o, o, f"{x.type.get_canonical().spelling} {n} = {_txt(src, x)};\n{_indent_at(src, o)}"), (x.extent.start.offset, x.extent.end.offset, n)]
    if edits: _apply(path, src, edits)
    return len(edits) // 2

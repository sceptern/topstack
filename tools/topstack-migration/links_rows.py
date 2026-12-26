"""V78: rows that grow in turns, `std::vector<std::vector<T>> adj` with `adj[u].push_back(v)`: a graph's neighbour lists, buckets.

A GrowBuf of GrowBufs is not a form the checker takes, and could hold 62 rows. The items of all rows go into one vector, each with the number of
the next one of its row; a row is where it starts, where it ends and how many it has:

    std::vector<std::vector<int>> adj(n);        std::vector<topstack_item_int> adj_items; std::vector<topstack_row_int> adj_rows; topstack_rows_size_int(adj_rows, n);
    adj[u].push_back(v);                         topstack_rows_push_int(adj_items, adj_rows, u, v);
    for (int w : adj[u]) { ... }                 for (int e = adj_rows[u].first; e >= 0 && e < size; e = adj_items[e].next) { int w = adj_items[e].item; ... }
    for (size_t i = 0; i < adj[u].size(); i++)   the same, with i beside e, where adj[u][i] is all that i is used for in it
    adj[u].size()  adj[u].empty()                adj_rows[u].count   (adj_rows[u].count == 0)

Everything else that can be done to such a table (erase, sort a row, copy a row, hand one on) keeps it as it was."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine, _scalar
from array_rewrites import Unit, _whole, fresh, nid, refused

TK = cl.TypeKind
TEXT = """struct topstack_item_@ {{ {T} item = {Z}; int next = -1; }};
struct topstack_row_@ {{ int first = -1; int last = -1; int count = 0; }};
// rows that grow in turns: every item is in one vector, and says which one follows it in its row
static void topstack_rows_size_@(std::vector<topstack_row_@>& rows, int n) {{
    while (static_cast<int>(rows.size()) < n) {{ rows.push_back(topstack_row_@{{-1, -1, 0}}); }}
}}
static void topstack_rows_push_@(std::vector<topstack_item_@>& items, std::vector<topstack_row_@>& rows, int i, {T} x) {{
    int k = static_cast<int>(items.size());
    items.push_back(topstack_item_@{{x, -1}});
    int p = rows[i].last;
    if (p >= 0 && p < k) {{ items[p].next = k; }} else {{ rows[i].first = k; }}
    rows[i].last = k;
    rows[i].count = rows[i].count + 1;
}}
"""


REMOVE = """// takes every x out of row i
static void topstack_rows_remove_@(std::vector<topstack_item_@>& items, std::vector<topstack_row_@>& rows, int i, {T} x) {{
    int size = static_cast<int>(items.size()); int prev = -1; int e = rows[i].first;
    while (e >= 0 && e < size) {{
        int after = items[e].next; {T} v = items[e].item;
        if (v == x) {{
            if (prev >= 0 && prev < size) {{ items[prev].next = after; }} else {{ rows[i].first = after; }}
            int l = rows[i].last;
            if (l == e) {{ rows[i].last = prev; }}
            rows[i].count = rows[i].count - 1;
        }} else {{ prev = e; }}
        e = after;
    }}
}}
"""


def _rr(t):
    """T of std::vector<std::vector<T>> or a reference to one."""
    t = t.get_canonical()
    if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
    if not re.match(r"(const )?std::vector<std::vector<", t.spelling): return None
    e = t.get_template_argument_type(0).get_canonical().get_template_argument_type(0).get_canonical()
    if e.kind == TK.RECORD:                                              # V85: a pair, or a struct of the file with nothing but numbers
        d = e.get_declaration(); d = d.get_definition() or d
        return d.spelling if not d.spelling.startswith("basic_") and "/usr" not in str(d.location.file) and _kids(d) and all(k.kind == K.FIELD_DECL and _scalar(k.type) for k in _kids(d)) and d.kind == K.STRUCT_DECL else None
    return e.spelling if _scalar(e) and e.kind != TK.BOOL else None


def link_rows(path, flags):
    n, tried = 0, set()
    while True:                                            # V85: tables of different items, one kind after another
        got = _link_rows(path, flags, tried)
        if got is None: return n
        n += got


def _link_rows(path, flags, tried):
    src0 = path.read_bytes()
    if not re.search(rb"vector\s*<\s*(?:std::)?vector\s*<", src0): return None
    u = Unit(path, flags)
    if u.errs or u.templates and any(_mine(t, path) and "vector" in u.text(t) for t in u.templates): return None
    decls = [(c, p) for c, p in _walk(u.tu.cursor) if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(c, path) and _rr(c.type)]
    if not decls: return None
    Ts = {_rr(c.type) for c, _ in decls}
    Ts = sorted(Ts - tried - {_rr(f.result_type) for f in u.fns})
    if not Ts: return None
    T = Ts[0]; tried.add(T); decls = [d for d in decls if _rr(d[0].type) == T]
    N = T.replace(" ", "_"); hs = {c.hash for c, _ in decls}; edits, done, grows = [], set(), False
    It, Ro = f"std::vector<topstack_item_{N}>", f"std::vector<topstack_row_{N}>"

    S = next((c for c, _ in _walk(u.tu.cursor) if c.kind == K.STRUCT_DECL and c.spelling == T and c.is_definition()), None)
    fs = [k.spelling for k in _kids(S) if k.kind == K.FIELD_DECL] if S is not None else None
    def item(q, e): return f" = {q}_items[{e}].item" if not fs else "{" + ", ".join(f"{q}_items[{e}].{k}" for k in fs) + "}"

    def row(x):
        """x is adj in `adj[i]`: (that call, i's text)."""
        c = u.up(x)
        if c is not None and c.kind == K.CALL_EXPR and c.spelling == "operator[]" and list(c.get_arguments())[0].extent.start.offset <= x.extent.start.offset < list(c.get_arguments())[0].extent.end.offset:
            return c, u.text(list(c.get_arguments())[1])
        if c is not None and c.kind == K.MEMBER_REF_EXPR and c.spelling == "at" and u.up(c) is not None and u.up(c).kind == K.CALL_EXPR: return u.up(c), u.text(list(u.up(c).get_arguments())[0])
        return None

    def walk_row(st, body, q, i, var, count):
        """The loop over row i of q, its item named by var ('T x')."""
        e = fresh(u.src, "e"); ind = _indent_at(u.src, st.extent.start.offset); more = f"int {count} = 0; " if count else ""
        if body.kind != K.COMPOUND_STMT: a, z, b0, b1 = body.extent.start.offset, _whole(u, body)[1], " {", " }"
        else: a, z, b0, b1 = body.extent.start.offset + 1, body.extent.end.offset, "{", ""
        edits.append((st.extent.start.offset, a, f"int {e} = {q}_rows[{i}].first;\n{ind}" + (more + f"\n{ind}" if more else "") + f"while ({e} >= 0 && {e} < static_cast<int>({q}_items.size())) {b0} {var}{item(q, e)}; {e} = {q}_items[{e}].next;"))
        if b1: edits.append((z, z, b1))
        return True

    for c, p in decls:
        if c.kind == K.PARM_DECL:
            if c.type.kind != TK.LVALUEREFERENCE: return 0
            edits.append((c.extent.start.offset, c.extent.end.offset, f"{It}& {c.spelling}_items, {Ro}& {c.spelling}_rows")); continue
        t = u.src[c.location.offset + len(c.spelling):c.extent.end.offset].decode(errors="replace").strip(); m = re.fullmatch(r"\(\s*([^(){},]+(?:\([^()]*\))?[^(){},]*)\s*\)", t)
        if t and not m: return 0
        if c.kind == K.FIELD_DECL:
            if t: return 0
            edits.append((c.extent.start.offset, c.extent.end.offset, f"{It} {c.spelling}_items; {Ro} {c.spelling}_rows")); continue
        if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or u.fn(c) is None: return 0
        ind = _indent_at(u.src, p.extent.start.offset); edits.append((*_whole(u, p), f"{It} {c.spelling}_items; {Ro} {c.spelling}_rows;" + (f"\n{ind}topstack_rows_size_{N}({c.spelling}_rows, static_cast<int>({m[1]}));" if m else "")))
    for f, _ in _walk(u.tu.cursor):                                      # `Graph(int n) : V(n), adj(n) {}`
        if f.kind != K.CONSTRUCTOR or not f.is_definition() or not _mine(f, path): continue
        mine = {k.spelling for k in _kids(f.semantic_parent) if k.hash in hs}; b = next((k for k in _kids(f) if k.kind == K.COMPOUND_STMT), None)
        if not mine or b is None: continue
        a0 = f.extent.start.offset; h = u.src[a0:b.extent.start.offset].decode(errors="replace")
        for name in mine:
            m = re.search(rf"([:,])\s*{name}\s*\(\s*([^(){{}},]+(?:\([^()]*\))?[^(){{}},]*)\s*\)\s*(,?)", h)
            if not m:
                if re.search(rf"[:,]\s*{name}\s*[({{]", h): return 0
                continue
            edits.append((a0 + len(h[:m.start()].encode()), a0 + len(h[:m.end()].encode()), m[1] + " " if m[3] else ""))
            edits.append((b.extent.start.offset + 1, b.extent.start.offset + 1, f" topstack_rows_size_{N}({name}_rows, static_cast<int>({m[2].strip()}));"))
    drops = False
    for c, _ in _walk(u.tu.cursor):                                      # adj[i].erase(std::remove(adj[i].begin(), adj[i].end(), x), adj[i].end());
        if c.kind != K.CALL_EXPR or c.spelling != "erase" or not _mine(c, path) or not u.is_stmt(c): continue
        m = re.fullmatch(r"(\w+(?:(?:\.|->)\w+)*)\[(.+?)\]\.erase\(\s*(?:std::)?remove\(\1\[\2\]\.begin\(\),\s*\1\[\2\]\.end\(\),\s*(.+)\),\s*\1\[\2\]\.end\(\)\s*\)", u.text(c).strip(), re.S)
        if m and any(z.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and z.referenced is not None and z.referenced.hash in hs for z, _ in _walk(c)):
            edits.append((c.extent.start.offset, c.extent.end.offset, f"topstack_rows_remove_{N}({m[1]}_items, {m[1]}_rows, {m[2]}, {m[3]})")); done.add((c.extent.start.offset, c.extent.end.offset)); drops = True
    for x, p in _walk(u.tu.cursor):
        if x.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or x.referenced is None or x.referenced.hash not in hs or not _mine(x, path): continue
        q = u.text(x)
        if not re.fullmatch(r"(?:\w+\s*(?:->|\.)\s*)*\w+", q): return 0
        if any(a <= x.extent.start.offset < b for a, b in done): continue
        up = u.up(x)
        if up is not None and up.kind == K.CONSTRUCTOR: return 0
        r = row(x)
        if r is None:
            c = u.up(up) if up is not None and up.kind == K.MEMBER_REF_EXPR else None
            if up is not None and up.kind == K.CALL_EXPR and up.referenced is not None and _mine(up.referenced, path): edits.append((x.extent.start.offset, x.extent.end.offset, f"{q}_items, {q}_rows")); continue          # handed on whole
            if c is None or c.kind != K.CALL_EXPR: return 0
            if up.spelling == "size": edits.append((c.extent.start.offset, c.extent.end.offset, f"{q}_rows.size()"))
            elif up.spelling == "resize" and u.is_stmt(c) and len(list(c.get_arguments())) == 1: edits.append((c.extent.start.offset, c.extent.end.offset, f"topstack_rows_size_{N}({q}_rows, static_cast<int>({u.text(list(c.get_arguments())[0])}))"))
            else: return 0
            continue
        c, i = r; m = u.up(c)
        if m is not None and m.kind == K.CXX_FOR_RANGE_STMT:
            v = next(k for k in _kids(m) if k.kind == K.VAR_DECL)
            if v.type.get_canonical().kind == TK.LVALUEREFERENCE and not v.type.get_canonical().get_pointee().is_const_qualified(): return 0
            body = _kids(m)[-1]
            if re.search(rf"\b{re.escape(q)}\s*\[[^\]]*\]\s*\.\s*push_back", u.text(body)): return 0
            walk_row(m, body, q, i, f"{T} {v.spelling}", None); continue
        f = u.up(m) if m is not None and m.kind == K.MEMBER_REF_EXPR else None
        if f is not None and f.kind == K.CALL_EXPR:
            a = [u.text(z) for z in f.get_arguments()]; s, e = f.extent.start.offset, f.extent.end.offset
            if m.spelling in ("push_back", "emplace_back") and len(a) == 1 and u.is_stmt(f): edits.append((s, e, f"topstack_rows_push_{N}({q}_items, {q}_rows, {i}, {a[0]})")); grows = True; continue
            if m.spelling == "empty": edits.append((s, e, f"({q}_rows[{i}].count == 0)")); continue
            if m.spelling == "size":
                z = f; L = None
                while (z := u.parent.get(nid(z))) is not None and z.kind != K.COMPOUND_STMT:
                    if z.kind == K.FOR_STMT: L = z; break
                if L is not None:
                    t = u.text(L); h = re.match(r"for\s*\(\s*(?:[\w:]+(?:\s+\w+)*?)\s+(\w+)\s*=\s*0\s*;\s*\1\s*(?:<|!=)\s*(?:\(\s*int\s*\)\s*|static_cast<int>\(\s*)?" + re.escape(q) + r"\s*\[\s*" + re.escape(i) + r"\s*\]\s*\.\s*size\(\)\s*\)?\s*;\s*(?:\+\+\s*\1|\1\s*\+\+)\s*\)", t)
                    if h and s < L.extent.start.offset + len(t[:h.end()].encode()):
                        k, body = h[1], _kids(L)[-1]; b = u.text(body); at_ = re.compile(rf"\b{re.escape(q)}\s*\[\s*{re.escape(i)}\s*\]\s*\[\s*{k}\s*\]")
                        rest = at_.sub("", b)
                        if not re.search(rf"\b{k}\b", rest) and not re.search(rf"\b{re.escape(q)}\s*\[[^\]]*\]\s*\.\s*push_back|=\s*{re.escape(q)}\b", b) and not re.search(rf"{at_.pattern}\s*(?:=(?!=)|[-+*/%]=|\+\+|--)", b) and at_.search(b):
                            w = fresh(u.src, "w"); walk_row(L, body, q, i, f"{T} {w}", None); b0 = body.extent.start.offset
                            for y in at_.finditer(b): edits.append((b0 + len(b[:y.start()].encode()), b0 + len(b[:y.end()].encode()), w))
                            for y in at_.finditer(b): done.add((b0 + len(b[:y.start()].encode()), b0 + len(b[:y.end()].encode())))
                            done.add((s, e)); continue
                edits.append((s, e, f"{q}_rows[{i}].count")); continue
        return 0
    if not grows: return 0
    ms = [m.end() for m in re.finditer(rb"^[ \t]*#[^\n]*\n", u.src, re.M)]; at = ms[-1] if ms else 0
    text = (TEXT + (REMOVE if drops else "")).format(T=T, Z="0.0" if T in ("double", "float") else "0").replace("@", N)
    if fs:
        if drops: return 0
        at = _whole(u, S)[1] if hasattr(S, "extent") else at; at = u.src.index(b";", S.extent.end.offset) + 1
        fd = " ".join(f"{k.type.spelling} {k.spelling} = {'0.0' if k.type.get_canonical().spelling in ('double', 'float') else 'false' if k.type.get_canonical().spelling == 'bool' else '0'};" for k in _kids(S) if k.kind == K.FIELD_DECL)
        text = text.replace(f"{T} item = 0;", fd).replace("{x, -1}", "{" + ", ".join("x." + k for k in fs) + ", -1}")
    edits.append((at, at, "\n" + text))
    es = sorted(set(edits))
    if any(a[1] > b[0] for a, b in zip(es, es[1:])): return 0
    _apply(path, u.src, es)
    if refused(path, src0, flags, "link_rows"): return 0
    return len(decls)

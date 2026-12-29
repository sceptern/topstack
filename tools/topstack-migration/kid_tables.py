"""V78: a node with a table of pointers to nodes, `TrieNode* children[26]`: a trie, a B-tree, a skip list.

An array of pointers is not a field the checked code has, and as part of a shared buffer every use of it would need an index test. Most of such a
table is null, so it becomes a list of the entries that are not:

    struct TrieNode { TrieNode* children[26]; bool end; };      struct topstack_kid_TrieNode { int at; TrieNode* to; topstack_kid_TrieNode* next; };
                                                                struct TrieNode { topstack_kid_TrieNode* children; bool end; };
    p->children[i]                                              topstack_get_TrieNode(p->children, i)
    p->children[i] = q;                                         an entry's `to` is q, or a new entry goes in front of the list

Where the table points to its own struct the entries are of that struct too, with fields of their own at its end: the checked code has no two structs
that point to each other. A read follows no index, so an i out of range reads null. Kept as it was where the array is used in any other way, or where nodes are copied."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip, _indent_at
from array_rewrites import Unit, _whole, fresh, refused

TK = cl.TypeKind
TEXT = """// what {S}::{f}[at] was: an entry for each that is not null
struct {E} {{ int at = 0; {T}* to = nullptr; {E}* next = nullptr; }};
"""
FUNCS = """static {T}* {G}({E}* first, int at) {{
    {E}* k = first;
    while (k != nullptr) {{
        if (k->at == at) {{ return k->to; }}
        k = k->next;
    }}
    return nullptr;
}}
static void {P}({S}* n, int at, {T}* to) {{
    if (n == nullptr) {{ std::abort(); }}
    {E}* k = n->{f};
    while (k != nullptr) {{
        if (k->at == at) {{ k->to = to; return; }}
        k = k->next;
    }}
    if (to != nullptr) {{ {E}* e = topstack::heap_new<{E}>({E}{{at, to, n->{f}}}); n->{f} = e; }}
}}
"""
SELF = """static {T}* {G}({S}* first, int at) {{
    {S}* k = first;
    while (k != nullptr) {{
        if (k->{f}_at == at) {{ return k->{f}_to; }}
        k = k->{f}_next;
    }}
    return nullptr;
}}
static void {P}({S}* n, int at, {T}* to) {{
    if (n == nullptr) {{ std::abort(); }}
    {S}* k = n->{f};
    while (k != nullptr) {{
        if (k->{f}_at == at) {{ k->{f}_to = to; return; }}
        k = k->{f}_next;
    }}
    if (to != nullptr) {{
        {S}* e = topstack::heap_new<{S}>();
        e->{f}_at = at; e->{f}_to = to; {S}* was = n->{f}; e->{f}_next = was; n->{f} = e;
    }}
}}
"""


CLEAR = """static void {C}({X}* first, int at) {{
    {X}* k = first;
    while (k != nullptr) {{
        if (k->{at} == at) {{ k->{to} = nullptr; return; }}
        k = k->{next};
    }}
}}
"""


def _target(t):
    t = t.get_canonical()
    if t.kind == TK.CONSTANTARRAY: t = t.element_type.get_canonical()
    elif re.match(r"std::array<", t.spelling): t = t.get_template_argument_type(0).get_canonical()
    else: return None
    return t.get_pointee().get_canonical() if t.kind == TK.POINTER and t.get_pointee().get_canonical().kind == TK.RECORD else None


def kid_tables(path, flags):
    n = 0; skip = set()
    while n < 6:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f, s in _walk(u.tu.cursor):
            if f.kind != K.FIELD_DECL or not _mine(f, path) or s is None or s.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not s.spelling or (s.spelling, f.spelling) in skip: continue
            T = _target(f.type)
            if T is None or not _mine(T.get_declaration(), path): continue
            hit = _table(u, f, s, T.get_declaration().spelling, path)
            if hit: break
            skip.add((s.spelling, f.spelling))
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "kid_tables"): skip.add((s.spelling, f.spelling)); continue
        n += 1
    return n


def _table(u, f, s, T, path):
    src, S, name = u.src, s.spelling, f.spelling
    E, G, P, C = (f"topstack_{x}_{S}_{name}" for x in ("kid", "get", "put", "clear"))
    for v, _ in _walk(u.tu.cursor):                             # nodes that are copied share nothing: their lists would
        if v.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and _mine(v, path) and v.type.get_canonical().get_declaration().hash == s.hash and v.type.get_canonical().kind == TK.RECORD and (v.kind != K.VAR_DECL or "=" in u.text(v)): return None
    a, b = f.extent.start.offset, f.extent.end.offset; own = T == S
    cs = [k for k in _kids(s) if k.kind == K.CONSTRUCTOR]
    if own and (cs and not any(not list(k.get_arguments()) for k in cs) or re.search(rb"\b%s_(?:at|to|next)\b" % name.encode(), src)): return None
    if any(k.kind == K.FIELD_DECL and k.hash != f.hash and k.extent.start.offset == a for k in _kids(s)): return None        # Node *kid[2], *up;
    acc = {cl.AccessSpecifier.PRIVATE: "private", cl.AccessSpecifier.PROTECTED: "protected"}.get(f.access_specifier)
    edits = [(a, b + (1 if acc and src[b:b + 1] == b";" else 0), ("public: " if acc else "") + f"{S if own else E}* {name} = nullptr" + (f"; {acc}:" if acc else ""))]; used = 0; cleared = False
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.MEMBER_REF and x.referenced is not None and x.referenced.hash == f.hash: return None                   # : children{}
        if x.kind != K.MEMBER_REF_EXPR or x.referenced is None or x.referenced.canonical.hash != f.canonical.hash or not _mine(x, path): continue
        q = u.up(x); ks = _kids(q) if q is not None else []
        if q is None or not (q.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(ks[0]).hash == x.hash or q.kind == K.CALL_EXPR and q.spelling == "operator[]" and _strip(list(q.get_arguments())[0]).hash == x.hash): return None
        i = ks[1] if q.kind == K.ARRAY_SUBSCRIPT_EXPR else list(q.get_arguments())[1]
        t = u.text(x); m = re.fullmatch(r"(.*?)\s*(->|\.)\s*" + name, t, re.S); used += 1
        if m: base = m[1] if m[2] == "->" else f"&{m[1]}"
        elif t == name: base = "this"
        else: return None
        w = u.up(q)
        if any(z.kind == K.MEMBER_REF_EXPR and z.referenced is not None and z.referenced.canonical.hash == f.canonical.hash for z, _ in _walk(i)): return None
        if w is not None and w.kind == K.BINARY_OPERATOR and u.op(w) == "=" and _kids(w)[0].extent.start.offset == q.extent.start.offset:
            if not u.is_stmt(w) and u.up(w).kind not in (K.IF_STMT, K.FOR_STMT, K.WHILE_STMT): return None
            if u.fn(x).kind == K.CONSTRUCTOR and u.text(_kids(w)[1]).strip() in ("NULL", "0", "nullptr"):      # a new node has none
                z = u.up(w); out = w
                if z is not None and z.kind == K.COMPOUND_STMT and len(_kids(z)) == 1 and u.up(z).kind == K.FOR_STMT: out = u.up(z)
                elif z is not None and z.kind == K.FOR_STMT: out = z
                edits.append((*_whole(u, out), "")); continue
            r = _kids(w)[1]; v = u.text(r).strip(); v = "nullptr" if v in ("NULL", "0") else v
            if v == "nullptr": cleared = True; edits.append((w.extent.start.offset, r.extent.end.offset, f"{C}({t}, {u.text(i)})")); continue
            edits += [(w.extent.start.offset, r.extent.start.offset, f"{P}({base}, {u.text(i)}, "), (r.extent.end.offset, r.extent.end.offset, ")")]
            continue
        if w is not None and (w.kind == K.UNARY_OPERATOR and u.text(w)[:1] == "&" or w.kind == K.COMPOUND_ASSIGNMENT_OPERATOR): return None
        edits.append((q.extent.start.offset, q.extent.end.offset, f"{G}({t}, {u.text(i)})"))
    if not used: return None
    top = s
    while top.semantic_parent is not None and top.semantic_parent.kind in (K.STRUCT_DECL, K.CLASS_DECL): return None
    A = dict(S=S, T=T, E=E, G=G, P=P, f=name); at = s.extent.start.offset; e = s.extent.end.offset; e += len(re.match(rb"\s*[^;{}]*;", src[e:])[0])
    pre = f"struct {S};\n" + (f"struct {T};\n" if T != S else "")
    inline = any(k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for k in _kids(s))
    protos = f"static {T}* {G}({E}* first, int at);\nstatic void {P}({S}* n, int at, {T}* to);\n" if inline else ""
    kw = "class" if s.kind == K.CLASS_DECL else "struct"; pre = pre.replace(f"struct {S};", f"{kw} {S};")
    clear = CLEAR.format(C=C, X=S if own else E, at=f"{name}_at" if own else "at", to=f"{name}_to" if own else "to", next=f"{name}_next" if own else "next") if cleared else ""
    if cleared and inline: protos += f"static void {C}({E}* first, int at);\n"
    if own:
        z = s.extent.end.offset - 1; protos = protos.replace(E, S)
        edits += [(at, at, (pre if inline else "") + protos), (z, z, f"    // {name}[i] was a table: an entry for each that is not null, in a list\n    {'public: ' if kw == 'class' else ''}int {name}_at = 0; {S}* {name}_to = nullptr; {S}* {name}_next = nullptr;\n"), (e, e, "\n" + SELF.format(**A) + clear)]
    else: edits += [(at, at, pre + TEXT.format(**A) + protos), (e, e, "\n" + FUNCS.format(**A) + clear)]
    if b"<topstack/heap_pool.hpp>" not in src: edits.append((0, 0, "#include <topstack/heap_pool.hpp>\n#include <topstack/stack.hpp>\n"))
    if b"<cstdlib>" not in src: edits.append((0, 0, "#include <cstdlib>\n"))
    return sorted(set(edits))


def hoist_gets(path, flags):
    """A table read inside an expression or a test gets a pointer of its own first."""
    n = 0; skip = set()
    while n < 200:
        u = Unit(path, flags); hit = None
        if u.errs or b"topstack_get_" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or not c.spelling.startswith("topstack_get_") or not _mine(c, path) or c.type.kind == cl.TypeKind.VOID or c.extent.start.offset in skip: continue
            if any(x.kind == K.CALL_EXPR and x.spelling.startswith("topstack_get_") for a in c.get_arguments() for x, _ in _walk(a)): continue
            q = u.up(c); st = u.stmt(c)
            if q is None or q.kind == K.VAR_DECL or q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and u.is_stmt(q) and _kids(q)[1].extent.start.offset == c.extent.start.offset and _strip(_kids(q)[0]).kind == K.DECL_REF_EXPR: continue
            if st is None or u.maybe(c, st): continue
            t = fresh(u.src, "kid"); T = c.type.spelling; ind = _indent_at(u.src, st.extent.start.offset)
            hit = [(st.extent.start.offset, st.extent.start.offset, f"{T} {t} = {u.text(c)};\n{ind}"), (c.extent.start.offset, c.extent.end.offset, t)]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "hoist_gets"): skip.add(c.extent.start.offset); continue
        n += 1
    return n

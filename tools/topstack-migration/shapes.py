"""V77: what each function and each type of a program looks like, and which TopStack feature suits it.

report() reads the program as it was written and says, for every struct and function, what it is: nodes of a list or a tree, records
in arrays, an arena, a loop over arrays, text, or raw bytes. It decides nothing by itself; the passes that turn a piece into its
TopStack form look at the same facts. place_nodes() is the one choice made here: a node type that the program never frees one at a
time goes on the Scope's own stack (topstack::make), which is quicker than HeapPool (topstack::heap_new) and lives as long.
"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _semi_end, _mine, _parse, _txt
from array_rewrites import Unit

TK = cl.TypeKind


def _pointee(t):
    t = t.get_canonical()
    return t.get_pointee().get_canonical() if t.kind in (TK.POINTER, TK.LVALUEREFERENCE) else None


def report(path, flags):
    """[(what, name, shape, feature)] for the types and functions of the file."""
    import arenas
    u = Unit(path, flags)
    if u.errs: return []
    out, node, done = [], {}, set()
    types, allocs = arenas.find(u)
    freed = {_pointee(_strip(_kids(c)[0]).type).get_declaration().canonical.hash for c, _ in _walk(u.tu.cursor)
             if c.kind == K.CXX_DELETE_EXPR and _mine(c, path) and _kids(c) and _pointee(_strip(_kids(c)[0]).type) is not None}
    freed |= {_pointee(_strip(a).type).get_declaration().canonical.hash for c, _ in _walk(u.tu.cursor) if c.kind == K.CALL_EXPR and c.spelling == "free" and _mine(c, path)
              for a in list(c.get_arguments())[:1] if _pointee(_strip(a).type) is not None}
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path): continue
        h = c.canonical.hash; links = 0
        if h in done: continue
        done.add(h)
        for f in _kids(c):
            if f.kind != K.FIELD_DECL: continue
            t = f.type.get_canonical(); k = 1
            while t.kind == TK.CONSTANTARRAY: k *= max(1, t.element_count); t = t.element_type.get_canonical()
            if t.kind == TK.POINTER and t.get_pointee().get_canonical().get_declaration().canonical.hash == h: links += k
        name = c.spelling or c.type.spelling
        if h in types: out.append(("type", name, "arena", "Scope"))
        elif links:
            node[h] = name
            out.append(("type", name, "list node" if links == 1 else "tree or graph node", "heap_new, freed one at a time" if h in freed else "make"))
    return out


OWNER = {}                               # method -> its class: the verifier answers for a class as a whole
ROLE = {"makes nodes": 0, "frees nodes": 1, "relinks nodes": 2, "searches nodes": 3, "walks nodes": 4, "sorts": 5, "grid": 6, "graph rows": 7, "stack or queue": 8, "fills an array": 9, "reads arrays": 10, "text": 11}
SUITS = {"makes nodes": "make or heap_new", "frees nodes": "heap_delete, or left to the Scope", "relinks nodes": "plain links inside one Scope", "searches nodes": "plain links inside one Scope",
         "walks nodes": "plain links inside one Scope", "sorts": "GrowBuf", "grid": "one GrowBuf, row * columns + column", "graph rows": "two GrowBufs: the links, and where each row starts", "stack or queue": "GrowBuf",
         "fills an array": "GrowBuf", "reads arrays": "GrowBuf", "text": "Str"}


def roles(path, flags):
    """V78: {function: [role, ...]}: what each function does with nodes, arrays and text, the most telling first. A function can have several;
    `insert` of a tree makes nodes and relinks them."""
    u = Unit(path, flags); out = {}
    if u.errs: return out
    base = lambda t: re.sub(r"^const ", "", (t.get_canonical().get_pointee() if t.get_canonical().kind == TK.LVALUEREFERENCE else t).get_canonical().spelling)
    item = lambda x: x.kind == K.ARRAY_SUBSCRIPT_EXPR or x.kind == K.CALL_EXPR and x.spelling == "operator[]"
    rows = re.search(rb"vector\s*<\s*(?:std\s*::\s*)?vector\b", u.src) and re.search(rb"\w\s*\[[^\[\]]*\]\s*\.\s*(?:push|emplace)_back\b", u.src)     # rows that grow
    for f in u.fns:
        r, loop, sets, cmp = set(), 0, set(), 0
        for x, p in _walk(f):
            if x.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT): loop = 1
            if x.kind == K.CXX_NEW_EXPR and base(x.type).endswith("*") and x.type.get_canonical().get_pointee().get_canonical().kind == TK.RECORD and "[" not in u.text(x).split("(")[0]: r.add("makes nodes")
            if x.kind == K.CXX_DELETE_EXPR and _kids(x) and (_pointee(_strip(_kids(x)[0]).type) or x.type).kind == TK.RECORD: r.add("frees nodes")
            if x.kind == K.MEMBER_REF_EXPR and x.referenced is not None and x.referenced.kind == K.FIELD_DECL and x.type.get_canonical().kind == TK.POINTER and x.type.get_canonical().get_pointee().get_canonical().kind == TK.RECORD and "->" in u.text(x):
                q = u.up(x)
                if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _kids(q)[0].extent.start.offset == x.extent.start.offset and _kids(q)[0].extent.end.offset >= x.extent.end.offset: r.add("relinks nodes")
                else: r.add("walks nodes")
            if x.kind == K.CALL_EXPR and re.match(r"std::(?:stack|queue|deque|priority_queue)<", base((_kids(_kids(x)[0]) or [x])[0].type) if _kids(x) and _kids(x)[0].kind == K.MEMBER_REF_EXPR else ""): r.add("stack or queue")
            if x.kind == K.CALL_EXPR and x.spelling in ("push_back", "emplace_back") and _kids(x) and _kids(x)[0].kind == K.MEMBER_REF_EXPR and _kids(_kids(x)[0]) and item(_strip(_kids(_kids(x)[0])[0])): r.add("graph rows")
            if x.kind == K.CALL_EXPR and x.spelling in ("sort", "stable_sort") and x.referenced is not None and not _mine(x.referenced, path): r.add("sorts")
            if item(x):
                b = _strip(_kids(x)[0])
                if base(b.type).startswith("std::basic_string<"): r.add("text"); continue
                r.add("grid" if item(b) else "reads arrays")
                q = u.up(x)
                if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _kids(q)[0].extent.start.offset == x.extent.start.offset: sets.add(u.text(x)); r.add("fills an array")
                while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q = u.up(q)
                if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) in ("<", ">", "<=", ">="): cmp = 1
            if x.kind == K.CALL_EXPR and x.spelling == "swap" and any(item(_strip(a)) for a in x.get_arguments()): sets |= {"a", "b"}
            if x.kind == K.VAR_DECL and base(x.type).startswith("std::basic_string<char"): r.add("text")
        if cmp and len(sets) > 1 and loop: r.add("sorts")
        if "walks nodes" in r and f.result_type.get_canonical().kind in (TK.BOOL, TK.POINTER) and not r & {"makes nodes", "relinks nodes", "frees nodes"}: r.add("searches nodes"); r.discard("walks nodes")
        if r & {"makes nodes", "relinks nodes", "frees nodes"}: r.discard("walks nodes")
        if "grid" in r and rows: r.discard("grid"); r.add("graph rows")
        if r & {"sorts", "grid", "fills an array", "graph rows"}: r.discard("reads arrays")
        if "sorts" in r: r.discard("fills an array")
        if f.kind == K.CXX_METHOD and f.semantic_parent is not None: OWNER[f.spelling] = f.semantic_parent.spelling
        if r: out.setdefault(f.spelling, []).extend(z for z in sorted(r, key=ROLE.get) if z not in out.get(f.spelling, []))
    return out


def show_roles(got):
    by = {}
    for n, rs in got.items(): by.setdefault(rs[0], []).append(n + (f" (also {', '.join(rs[1:3])})" if len(rs) > 1 else ""))
    for r in sorted(by, key=ROLE.get): print(f"  shape: {r} -> {SUITS[r]}: {', '.join(by[r][:8])}{f' and {len(by[r]) - 8} more' if len(by[r]) > 8 else ''}")


def show_result(got, certified, problems):
    """After the last verification: per role, how many of the functions that have it are certified, so that a role that does badly shows."""
    if not got: return
    text = " ".join(map(str, certified)); bad = {re.split(r"::", str(p[1]))[-1] for p in problems}; n = {}
    has = lambda f: re.search(rf"(?<![A-Za-z0-9]){re.escape('topstack_main' if f == 'main' else f)}(?![A-Za-z0-9])", text) and f not in bad and not (f == "main" and "topstack_main" in bad)
    got = {f: rs for f, rs in got.items() if not f.startswith("~")}               # (a destructor is part of its class's functions)
    for f, rs in got.items():
        a = n.setdefault(rs[0], [0, 0]); a[1] += 1; a[0] += bool(has(f) or f in OWNER and f not in bad and has(OWNER[f]))
    if not n: return
    print("  by shape: " + "; ".join(f"{r} {a} of {b} certified" for r, (a, b) in sorted(n.items(), key=lambda z: ROLE.get(z[0]))))


def show(rows):
    ts = [r for r in rows if r[0] == "type"]; fs = [r for r in rows if r[0] == "function"]
    if ts: print("  shape: " + "; ".join(f"{n}: {s} -> {w}" for _, n, s, w in ts))
    by = {}
    for _, n, s, _ in fs: by.setdefault(s, []).append(n)
    for s, ns in sorted(by.items()): print(f"  shape: {s}: {', '.join(ns[:8])}{f' and {len(ns) - 8} more' if len(ns) > 8 else ''}")


def place_nodes(path, flags):
    """`T* p = topstack::heap_new<T>(...);` becomes `T* p = topstack::make<T>(...); if (!p) std::abort();` for each type T (V78; it was the whole
    program) that nothing heap_deletes and whose every heap_new has that form: such objects all wait for their Scope. Not in a program with an
    Escape, which only heap_new follows. Gives how many."""
    tu, errs = _parse(path, flags); src = path.read_bytes()
    if errs or b"topstack::Escape" in src or b"topstack::heap_new<" not in src: return 0
    freed, by, calls = set(), {}, {}
    for c, p in _walk(tu.cursor):
        if not _mine(c, path): continue
        if c.kind == K.CALL_EXPR and c.spelling == "heap_delete":
            a = list(c.get_arguments()); t = _pointee(_strip(a[0]).type) if a else None
            if t is None or t.kind != TK.RECORD: return 0                     # (in a template: any type)
            freed.add(t.spelling)
        if c.kind == K.CALL_EXPR and c.spelling == "heap_new":
            t = _pointee(c.type)
            if t is None or t.kind != TK.RECORD: return 0
            calls[t.spelling] = calls.get(t.spelling, 0) + 1
        if c.kind != K.DECL_STMT or p is None: continue
        t = _txt(src, c); m = re.match(r"([\w:<>\s*]+?\*\s*(?:const\s+)?)(\w+)\s*=\s*topstack::heap_new<", t)
        if not m or t.count("topstack::heap_new<") != 1 or p.kind != K.COMPOUND_STMT or len(_kids(c)) != 1: continue
        ty = _pointee(_kids(c)[0].type)
        if ty is None: continue
        o = c.extent.start.offset + t.index("topstack::heap_new<"); e = _semi_end(src, c.extent.end.offset)
        by.setdefault(ty.spelling, []).append([(o, o + len("topstack::heap_new<"), "topstack::make<"), (e, e, f" if (!{m[2]}) std::abort();")])
    code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', b"", src, flags=re.S)
    if sum(calls.values()) != code.count(b"topstack::heap_new<") or code.count(b"heap_delete(") and not freed: return 0
    edits = [e for t, es in by.items() if t not in freed and len(es) == calls.get(t) for z in es for e in z]
    if not edits: return 0
    _apply(path, src, sorted(edits))
    new = path.read_bytes()
    if b"<cstdlib>" not in new and b"<stdlib.h>" not in new: new = b"#include <cstdlib>\n" + new; path.write_bytes(new)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits) // 2

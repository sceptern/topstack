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
    for f in u.fns:
        if f.canonical.hash in allocs: continue
        seen = set(); follows = calls_self = 0
        for x, _ in _walk(f):
            if x.kind == K.MEMBER_REF_EXPR and x.referenced is not None and x.referenced.kind == K.FIELD_DECL and x.referenced.semantic_parent.canonical.hash in node and "->" in u.text(x): follows += 1
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash: calls_self = 1
            if x.kind == K.ARRAY_SUBSCRIPT_EXPR or x.kind == K.CALL_EXPR and x.spelling == "operator[]":
                if _strip(_kids(x)[0]).type.get_canonical().spelling.startswith("std::basic_string<"): seen.add("text")
                else: seen.add("arrays")
            if x.kind in (K.DECL_REF_EXPR, K.VAR_DECL) and "std::basic_string<char" in x.type.get_canonical().spelling and x.kind == K.VAR_DECL: seen.add("text")
            if x.kind == K.CSTYLE_CAST_EXPR or x.kind == K.CXX_REINTERPRET_CAST_EXPR:
                a, b = _pointee(x.type), _pointee(_strip(_kids(x)[-1]).type) if _kids(x) else None
                if a is not None and b is not None and a.kind != TK.VOID and b.kind != TK.VOID and a.spelling.replace("const ", "") != b.spelling.replace("const ", ""): seen.add("raw bytes")
            if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and x.type.get_canonical().kind == TK.POINTER and u.op(x) in ("+", "-", "+=", "-="): seen.add("pointer arithmetic")
        if follows: seen.add("follows nodes" + (", recursive" if calls_self else ""))
        if seen: out.append(("function", (f.semantic_parent.spelling + "::" if f.kind == K.CXX_METHOD else "") + f.spelling, "; ".join(sorted(seen)), {
            "arrays": "GrowBuf", "text": "Str"}.get(next(iter(sorted(seen - {"raw bytes", "pointer arithmetic"})), ""), "")))
    return out


def show(rows):
    ts = [r for r in rows if r[0] == "type"]; fs = [r for r in rows if r[0] == "function"]
    if ts: print("  shape: " + "; ".join(f"{n}: {s} -> {w}" for _, n, s, w in ts))
    by = {}
    for _, n, s, _ in fs: by.setdefault(s, []).append(n)
    for s, ns in sorted(by.items()): print(f"  shape: {s}: {', '.join(ns[:8])}{f' and {len(ns) - 8} more' if len(ns) > 8 else ''}")


def place_nodes(path, flags):
    """`T* p = topstack::heap_new<T>(...);` becomes `T* p = topstack::make<T>(...); if (!p) std::abort();` throughout, in a program with
    no heap_delete and no Escape (its objects all wait for a Scope). Every heap_new must have that form. Gives how many."""
    tu, errs = _parse(path, flags); src = path.read_bytes()
    if errs or b"heap_delete" in src or b"topstack::Escape" in src or b"topstack::heap_new<" not in src: return 0
    edits, n = [], 0
    for c, p in _walk(tu.cursor):
        if c.kind != K.DECL_STMT or not _mine(c, path) or p is None: continue
        t = _txt(src, c); m = re.match(r"([\w:<>\s*]+?\*\s*(?:const\s+)?)(\w+)\s*=\s*topstack::heap_new<", t)
        if not m or t.count("topstack::heap_new<") != 1 or p.kind != K.COMPOUND_STMT or len(_kids(c)) != 1: continue
        o = c.extent.start.offset + t.index("topstack::heap_new<"); e = _semi_end(src, c.extent.end.offset)
        edits += [(o, o + len("topstack::heap_new<"), "topstack::make<"), (e, e, f" if (!{m[2]}) std::abort();")]; n += 1
    code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', b"", src, flags=re.S)
    if not n or n != code.count(b"topstack::heap_new<"): return 0
    _apply(path, src, edits)
    new = path.read_bytes()
    if b"<cstdlib>" not in new and b"<stdlib.h>" not in new: new = b"#include <cstdlib>\n" + new; path.write_bytes(new)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return n

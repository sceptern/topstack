"""V78: links between nodes on a Scope's own stack need not be 8-byte pointers. Once shapes.place_nodes has put a type's objects there (topstack::make),

    struct Node { int v; Node* next; };             struct Node { int v; topstack::OptRef16<Node> next; };
    Node* n = topstack::make<Node>(Node{1, h});     Node* n = topstack::make<Node>(1, h);        (built in place: a link measures from where it lives)
    p = p->next;  q->next = p;                      p = p->next.get();  q->next = p;

OptRef16 is 2 bytes and OptRef 4. A type whose objects are also held any other way (a variable, an array, a GrowBuf, a field, a copy) keeps its
pointers, since a link reaches only its own stack. Locals and parameters stay plain pointers: a link is for storing."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _mine
from array_rewrites import Unit

TK = cl.TypeKind


def _rec(t):
    t = t.get_canonical()
    return t.get_declaration().canonical.hash if t.kind == TK.RECORD else None


def small_links(path, flags, link="OptRef16"):
    """How many fields became links; the caller verifies and measures."""
    u = Unit(path, flags); src = u.src
    if u.errs or b"topstack::make<" not in src: return 0
    made, by_value, defs, news = set(), set(), {}, []
    for c, p in _walk(u.tu.cursor):
        if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and _mine(c, path): defs[c.canonical.hash] = c
        if not _mine(c, path): continue
        if c.kind == K.CALL_EXPR and c.spelling == "make" and re.match(r"topstack::make\s*<", u.text(c)):
            t = c.type.get_canonical(); h = _rec(t.get_pointee()) if t.kind == TK.POINTER else None
            if h is None: continue
            made.add(h); news.append((c, h))
        if c.kind == K.CALL_EXPR and c.spelling in ("heap_new", "push", "make_array"):
            t = c.type.get_canonical(); h = _rec(t.get_pointee()) if t.kind == TK.POINTER else None
            if h is not None and c.spelling != "push": by_value.add(h)
        if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL):
            t = c.type.get_canonical()
            while t.kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY, TK.LVALUEREFERENCE): t = t.element_type.get_canonical() if t.kind != TK.LVALUEREFERENCE else t.get_pointee().get_canonical()
            if _rec(t) is not None: by_value.add(_rec(t))
            for i in range(max(0, t.get_num_template_arguments())):
                e = t.get_template_argument_type(i)
                if _rec(e) is not None: by_value.add(_rec(e))
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _rec(c.result_type) is not None: by_value.add(_rec(c.result_type))
    todo = {h for h in made - by_value if h in defs}
    fields, edits = {}, []
    for h in todo:
        for f in _kids(defs[h]):
            if f.kind in (K.CONSTRUCTOR, K.DESTRUCTOR, K.CXX_METHOD): fields = {k: v for k, v in fields.items() if v[1] != h}; break
            if f.kind != K.FIELD_DECL: continue
            t = f.type.get_canonical()
            if t.kind == TK.POINTER and _rec(t.get_pointee()) in todo and not t.get_pointee().is_const_qualified(): fields[f.canonical.hash] = (f, h)
    if not fields: return 0
    # `Node *left, *right;` has one type for both
    starts = {}
    for f, h in fields.values(): starts.setdefault(f.extent.start.offset, []).append(f)
    for a, fs in starts.items():
        all_ = [x for x in _kids(defs[fields[fs[0].canonical.hash][1]]) if x.kind == K.FIELD_DECL and x.extent.start.offset == a]
        if len(all_) != len(fs): return 0
        e = src.index(b";", max(f.extent.end.offset for f in fs)) + 1
        T = fs[0].type.get_canonical().get_pointee().spelling.replace("(anonymous namespace)::", "")
        edits.append((a, e, " ".join(f"topstack::{link}<{T}> {f.spelling};" for f in fs)))
    null = lambda t: re.sub(r"^\s*\(?\s*(?:NULL|0|nullptr)\s*\)?\s*$", "nullptr", t)
    for c, h in news:
        if h not in todo: continue
        t = u.text(c); T = defs[h].spelling; m = re.fullmatch(rf"topstack::make\s*<\s*(?:struct\s+)?{T}\s*>\s*\(\s*(?:struct\s+)?{T}\s*\{{(.*)\}}\s*\)", t, re.S)
        if not m and re.fullmatch(r"topstack::make\s*<[^()]*>\s*\(\s*\)", t): continue
        if not m: return 0
        if "->" in m[1] or "{" in m[1]: return 0                                   # (read into a variable first by then)
        lo = c.extent.start.offset + len(t[:t.index("(") + 1].encode()); hi = c.extent.end.offset - 1
        edits.append((lo, hi, re.sub(r"\bNULL\b", "nullptr", m[1])))
    inside = lambda x: any(s <= x.extent.start.offset < e for s, e, _ in edits)
    for x, _ in _walk(u.tu.cursor):
        if x.kind != K.MEMBER_REF_EXPR or x.referenced is None or x.referenced.canonical.hash not in fields or not _mine(x, path): continue
        if inside(x): return 0
        q = u.up(x)
        if q is not None and q.kind == K.UNARY_OPERATOR and u.text(q).startswith("&"): return 0
        if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _kids(q)[0].extent.start.offset == x.extent.start.offset and _strip(_kids(q)[0]).hash == x.hash:
            r = _kids(q)[1]
            if null(u.text(r)) == "nullptr" and u.text(r).strip() != "nullptr": edits.append((r.extent.start.offset, r.extent.end.offset, "nullptr"))
            if u.up(q) is None or not u.is_stmt(q): return 0
            continue
        if q is not None and q.kind == K.CALL_EXPR and q.referenced is not None:                      # handed to a T*& parameter
            for i, a in enumerate(q.referenced.get_arguments()):
                if a.type.get_canonical().kind == TK.LVALUEREFERENCE and i < len(list(q.get_arguments())) and list(q.get_arguments())[i].extent.start.offset == x.extent.start.offset: return 0
        # a test of the link: `x->f != nullptr` is the one form the checked code has
        t = u.text(x)
        if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) in ("==", "!=") and any(re.fullmatch(r"nullptr|NULL|0", u.text(z).strip()) for z in _kids(q)):
            edits.append((q.extent.start.offset, q.extent.end.offset, f"({t} != nullptr)" if u.op(q) == "!=" else f"!({t} != nullptr)")); continue
        if q is not None and (q.kind == K.UNARY_OPERATOR and u.text(q).startswith("!") or q.kind == K.BINARY_OPERATOR and u.op(q) in ("&&", "||") or q.kind in (K.IF_STMT, K.WHILE_STMT) and x.extent.end.offset <= _kids(q)[0].extent.end.offset):
            edits.append((x.extent.start.offset, x.extent.end.offset, f"({t} != nullptr)")); continue
        edits.append((x.extent.end.offset, x.extent.end.offset, ".get()"))
    if b"<topstack/ref16.hpp>" not in src:
        i = src.index(b"#include"); edits.append((i, i, f"#include <topstack/{'ref16' if link.endswith('16') else 'ref'}.hpp>\n"))
    _apply(path, src, sorted(set(edits)))
    if Unit(path, flags).errs: path.write_bytes(src); return 0
    return len(fields)

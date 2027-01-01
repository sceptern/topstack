"""V105: tables of letters as C programs write them.

  array_counts    `std::size(a)` and `sizeof(a) / sizeof(a[0])` of an array with a known length: the number
  letter_tables   `const char* names[] = {"one", "two"};` that nothing changes is a `const std::vector<std::string>`, and a `const char* name;` in a plain struct that only ever
                  gets literals is a `std::string`. A call that wants a `const char*` gets `.c_str()`.
  table_results   `const Unit& unit(int n) { .. return units[i]; }`, where units is a constant table of plain structs, gives the struct itself: a caller that binds it to a
                  `const Unit&` keeps it as long as before

Left as they are: tables and fields that are compared as pointers, tested for null, handed back as a pointer or set to something else than a literal."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip
from array_rewrites import Unit, refused, _whole, nid, FUNC

TK = cl.TypeKind
CMP = ("==", "!=", "<", ">", "<=", ">=", "-", "&&", "||")


def _letters(t):
    t = t.get_canonical(); return t.kind == TK.POINTER and t.get_pointee().get_canonical().kind == TK.CHAR_S and t.get_pointee().is_const_qualified()


def array_counts(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or not re.search(rb"\bsizeof\b|\bs?size\s*\(", u.src): return 0
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path) or c.kind not in (K.CALL_EXPR, K.BINARY_OPERATOR): continue
        if c.kind == K.CALL_EXPR:
            a = list(c.get_arguments())
            if c.spelling not in ("size", "ssize") or len(a) != 1 or c.referenced is None or c.referenced.kind != K.FUNCTION_DECL or _mine(c.referenced, path): continue
            name = _strip(a[0]); T = "std::size_t" if c.spelling == "size" else "std::ptrdiff_t"
        else:
            m = re.fullmatch(r"sizeof\s*\(?\s*(\w+)\s*\)?\s*/\s*sizeof\s*\(?\s*(?:\1\s*\[\s*0\s*\]|\*\s*\1)\s*\)?", u.text(c)); T = "std::size_t"
            if not m: continue
            name = next((x for x, _ in _walk(c) if x.kind == K.DECL_REF_EXPR and x.spelling == m[1]), None)
        if name is None or name.kind != K.DECL_REF_EXPR or name.referenced is None: continue
        t = name.referenced.type.get_canonical()
        if t.kind == TK.CONSTANTARRAY and not any(x[0] <= c.extent.start.offset < x[1] for x in edits):
            # `const int n = sizeof a / sizeof a[0];`: what becomes an int is the number itself, which also leaves n a constant with a value
            whole = p is not None and (p.kind == K.UNEXPOSED_EXPR or p.kind == K.VAR_DECL) and p.type.get_canonical().kind == TK.INT and t.element_count < 2 ** 31
            edits.append((c.extent.start.offset, c.extent.end.offset, str(t.element_count) if whole else f"static_cast<{T}>({t.element_count})"))
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "array_counts") else len(edits)


def table_results(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for f in u.fns:
        r = f.result_type
        if f.kind != K.FUNCTION_DECL or r.kind != TK.LVALUEREFERENCE or not r.get_pointee().is_const_qualified(): continue
        d = r.get_pointee().get_canonical().get_declaration()
        if r.get_pointee().get_canonical().kind != TK.RECORD or not _mine(d, path) or any(k.kind in (*FUNC, K.CXX_BASE_SPECIFIER) for k in _kids(d)): continue
        rets = [x for x, _ in _walk(f) if x.kind == K.RETURN_STMT]; ok = bool(rets)
        for x in rets:                                                                    # each gives an element of a table of the file that nothing changes
            e = _strip(_kids(x)[0]) if _kids(x) else None
            while e is not None and e.kind in (K.ARRAY_SUBSCRIPT_EXPR, K.UNEXPOSED_EXPR, K.PAREN_EXPR) or e is not None and e.kind == K.CALL_EXPR and e.spelling in ("operator[]", "at", "front", "back"): e = _strip(_kids(e)[0]) if _kids(e) else None
            v = e.referenced if e is not None and e.kind == K.DECL_REF_EXPR else None
            if v is None or v.kind != K.VAR_DECL or v.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE) or not re.match(r"const\b", v.type.get_canonical().spelling) or not re.fullmatch(r"(?:std::vector<.*>|.*\[\d*\])", v.type.get_canonical().spelling.replace("const ", "")): ok = False
        for x, p in _walk(u.tu.cursor):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash:
                q = u.up(x)
                if q is None or q.kind != K.CALL_EXPR or _kids(q)[0].extent.start.offset > x.extent.start.offset: ok = False; break
                c = q; q = u.parent.get(nid(c))
                while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.MEMBER_REF_EXPR, K.CONDITIONAL_OPERATOR): c, q = q, u.parent.get(nid(q))
                g = u.fn(x)
                if q is None or q.kind == K.UNARY_OPERATOR or q.kind == K.RETURN_STMT and g is not None and g.result_type.kind in (TK.LVALUEREFERENCE, TK.POINTER) or q.kind == K.VAR_DECL and (q.type.kind == TK.POINTER or u.fn(q) is None): ok = False; break
        if not ok: continue
        for g, _ in _walk(u.tu.cursor):
            if g.kind == K.FUNCTION_DECL and _mine(g, path) and g.canonical.hash == f.canonical.hash:
                h = u.src[g.extent.start.offset:g.location.offset]; m = re.fullmatch(rb"((?:static\s+|inline\s+)*)const\s+([\w:\s]+?)\s*&\s*", h)
                if m: edits.append((g.extent.start.offset + len(m[1]), g.location.offset, f"{m[2].decode()} "))
        for c, _ in _walk(u.tu.cursor):                                                    # `const Unit& x = unit(3);` is `const Unit x = unit(3);`
            if c.kind == K.CALL_EXPR and _mine(c, path) and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash and (q := u.up(c)) is not None and q.kind == K.VAR_DECL and q.type.kind == TK.LVALUEREFERENCE and _strip(_kids(q)[-1]).extent.start.offset == c.extent.start.offset:
                o = u.src.rfind(b"&", q.extent.start.offset, q.location.offset)
                if o > 0: edits.append((o, o + 1, " "))
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "table_results") else len(edits)


def _use(u, x):
    """What the `const char*` x is for here: "" where a std::string does as well, ".c_str()" where a pointer is wanted for a moment, None where it cannot change."""
    c, p = x, u.parent.get(nid(x))
    while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CONDITIONAL_OPERATOR):
        if p.kind == K.CONDITIONAL_OPERATOR and _kids(p)[0].extent.start.offset <= x.extent.start.offset < _kids(p)[0].extent.end.offset: return None
        c, p = p, u.parent.get(nid(p))
    if p is None: return None
    if p.kind == K.CALL_EXPR:
        a = list(p.get_arguments()); k = next((i for i, y in enumerate(a) if y.extent.start.offset <= x.extent.start.offset < y.extent.end.offset), None); r = p.referenced
        if r is None or k is None: return None
        if r.kind == K.CONSTRUCTOR or p.spelling.startswith("operator"): return ""
        if _mine(r, u.path) and r.canonical.hash in u.defs and (q := u.defs[r.canonical.hash]).result_type.kind == TK.POINTER: return None
        ps = list(r.get_arguments()); return ".c_str()" if k >= len(ps) or _letters(ps[k].type) else ""
    if p.kind == K.ARRAY_SUBSCRIPT_EXPR and _kids(p)[0].extent.start.offset <= x.extent.start.offset < _kids(p)[0].extent.end.offset: return ""
    if p.kind == K.VAR_DECL: return (".c_str()" if u.fn(p) is not None and p.storage_class != cl.StorageClass.STATIC and "auto" not in u.src[p.extent.start.offset:p.location.offset].decode(errors="replace") and not any(
        y.kind == K.RETURN_STMT and any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash == p.hash for z, _ in _walk(y)) and u.fn(p).result_type.kind == TK.POINTER for y, _ in _walk(u.fn(p))) else None) if _letters(p.type) else "" if p.type.get_canonical().kind == TK.RECORD else None
    if p.kind == K.RETURN_STMT: return "" if u.fn(x) is not None and u.fn(x).result_type.get_canonical().kind == TK.RECORD else None
    return None


def letter_tables(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"const\s+char\s*\*|char\s+const\s*\*", u.src): return n
        for d, p in _walk(u.tu.cursor):
            if not _mine(d, path) or d.extent.start.offset in skip or d.kind not in (K.VAR_DECL, K.FIELD_DECL) or p is None: continue
            t = d.type.get_canonical(); ed = []; ok = True
            refs = [x for x, _ in _walk(u.tu.cursor) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.canonical.hash == d.canonical.hash]
            if d.kind == K.VAR_DECL:
                if t.kind != TK.CONSTANTARRAY or not _letters(t.element_type) or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE, K.DECL_STMT) or p.kind == K.DECL_STMT and len(_kids(p)) != 1: continue
                m = re.fullmatch(r"((?:static|inline|constexpr|const)\s+)*(?:const\s+char|char\s+const)\s*\*\s*(?:const\s*)?" + d.spelling + r"\s*\[\s*\w*\s*\]\s*=?\s*(\{.*\})\s*", u.text(d), re.S); i = next((x for x in _kids(d) if x.kind == K.INIT_LIST_EXPR), None)
                if not m or i is None or len(_kids(i)) != t.element_count or t.element_count > 256 or any(_strip(k).kind != K.STRING_LITERAL and not any(x.kind == K.STRING_LITERAL for x, _ in _walk(k)) or "\\0" in u.text(k) or u.text(k).strip()[:1] != '"' for k in _kids(i)): continue
                skip.add(d.extent.start.offset); static = p.kind == K.DECL_STMT and re.match(r"(?:const(?:expr)?\s+)?static\b", u.text(p)) is not None
                for x in refs:
                    q = u.up(x)
                    if q is not None and q.kind == K.CXX_FOR_RANGE_STMT or q is not None and q.kind == K.VAR_DECL and "range" in q.spelling:
                        q = q if q.kind == K.CXX_FOR_RANGE_STMT else next((z for z, _ in _walk(u.fn(x)) if z.kind == K.CXX_FOR_RANGE_STMT and z.extent.start.offset <= x.extent.start.offset < z.extent.end.offset), None)
                        v = next((k for k in _kids(q) if k.kind == K.VAR_DECL), None) if q is not None else None
                        if v is None or not _letters(v.type.get_pointee() if v.type.kind == TK.LVALUEREFERENCE else v.type): ok = False; break
                        for y, _ in _walk(q):
                            if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == v.hash:
                                w = _use(u, y)
                                if w is None: ok = False; break
                                if w: ed.append((y.extent.end.offset, y.extent.end.offset, w))
                        ed.append((v.extent.start.offset, v.location.offset, "const std::string& ")); continue
                    if q is None or q.kind != K.ARRAY_SUBSCRIPT_EXPR or (w := _use(u, q)) is None: ok = False; break
                    if w: ed.append((q.extent.end.offset, q.extent.end.offset, w))
                if not ok or not refs: continue
                if static:
                    # a table that the function keeps from call to call stands in front of it
                    f = u.fn(d); a = f.extent.start.offset if f is not None and f.kind == K.FUNCTION_DECL else None
                    if a is None or len(re.findall(rb"\b%s\b" % d.spelling.encode(), u.src)) != len(refs) + 1: continue
                    ed += [(*_whole(u, p), ""), (a, a, f"const std::vector<std::string> {d.spelling} = {m[2]};\n")]
                else: ed.append((d.extent.start.offset, d.extent.end.offset, f"const std::vector<std::string> {d.spelling} = {m[2]}"))
            else:
                if not _letters(d.type) or p.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or any(k.kind in (*FUNC, K.CXX_BASE_SPECIFIER) for k in _kids(p)) or re.search(rb"\bsizeof\s*\(\s*(?:struct\s+)?%s\b" % (p.spelling.encode() or b"-"), u.src): continue
                skip.add(d.extent.start.offset); fs = [k for k in _kids(p) if k.kind == K.FIELD_DECL]; k = next(i for i, f in enumerate(fs) if f.hash == d.hash); own = u.text(d)
                if not p.spelling or sum(1 for f in fs if f.extent.start.offset == d.extent.start.offset) != 1 or not re.fullmatch(r"(?:const\s+char|char\s+const)\s*\*\s*" + d.spelling + r"(?:\s*=\s*(?:nullptr|NULL|0|\"[^\"\\]*\"))?", own): continue
                made = 0
                for x, q in _walk(u.tu.cursor):
                    if x.kind == K.INIT_LIST_EXPR and x.type.get_canonical().spelling.replace("const ", "") == p.type.get_canonical().spelling:
                        ks = _kids(x)
                        if "." in re.sub(r'"(?:\\.|[^"\\])*"', "", u.text(x)) and re.search(r"[{,]\s*\.\s*\w+\s*=", u.text(x)) or len(ks) <= k or not u.text(ks[k]).strip().startswith('"') or "\\0" in u.text(ks[k]): ok = False; break
                        made += 1
                if not ok or not made or re.search(rb"\b(?:malloc|calloc|memset|memcpy)\b", u.src) or any(x.kind == K.VAR_DECL and _mine(x, path) and x.type.get_canonical().spelling == p.type.get_canonical().spelling and not any(y.kind in (K.INIT_LIST_EXPR, K.CALL_EXPR, K.DECL_REF_EXPR) for y, _ in _walk(x)) for x, _ in _walk(u.tu.cursor)): continue      # (one without values: its pointer is null)
                for x in refs:
                    q = u.up(x)
                    if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _strip(_kids(q)[0]).extent.start.offset == x.extent.start.offset:
                        if not u.text(_kids(q)[1]).strip().startswith('"'): ok = False; break
                        continue
                    w = _use(u, x)
                    if w is None: ok = False; break
                    if w: ed.append((x.extent.end.offset, x.extent.end.offset, w))
                if not ok: continue
                v = re.search(r'=\s*("[^"]*")', own); ed.append((d.extent.start.offset, d.extent.end.offset, f"std::string {d.spelling}" + (f" = {v[1]}" if v else "")))
                for x, _ in _walk(u.tu.cursor):                                        # a constexpr table of them is const
                    if x.kind == K.VAR_DECL and _mine(x, path) and p.type.get_canonical().spelling in x.type.get_canonical().spelling and (m := re.match(rb"((?:static\s+|inline\s+)*)constexpr\b", u.src[x.extent.start.offset:x.location.offset])): ed.append((x.extent.start.offset + len(m[1]), x.extent.start.offset + len(m[0]), "const"))
            hit = ed + [(0, 0, f"#include <{h}>\n") for h in ("vector", "string") if f"#include <{h}>".encode() not in u.src]; break
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "letter_tables"): continue
        skip.clear(); n += 1
    return n


if __name__ == "__main__":
    import sys
    from pathlib import Path
    i = sys.argv.index("--")
    for r in (array_counts, letter_tables, table_results): print(r.__name__, r(Path(sys.argv[1]), sys.argv[i + 1:]))

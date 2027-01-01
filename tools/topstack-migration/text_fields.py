"""V78: `if (!p.name.empty())` on a topstack::Str that is a field: the checked code calls `empty`, `size` and `[i]` on a variable,
so the field (a handle of 8 bytes) is read into one right before: `topstack::Str t = p.name; if (!t.empty())`. A loop's
test is read anew each time round: `while (true) { topstack::Str t = p.name; if (!(i < t.size())) { break; } ... }`."""
import re
from certify_rewrites import K, _parse, _walk, _kids, _txt, _apply, _indent_at, _mine, _semi_end, _tmp, _stmt_lists, _conditional_part, _has_block

ASKS = ("empty", "size", "length", "find", "alive")


def _is_str(t): return re.sub(r"\bconst\b|[&\s]", "", t.get_canonical().spelling).split("::")[-1] == "Str"


def _peel(x):
    while x.kind in (K.PAREN_EXPR, K.UNEXPOSED_EXPR) and len(_kids(x)) == 1: x = _kids(x)[0]
    return x


def str_fields(path, flags):
    tu, errs = _parse(path, flags)
    if errs or b"topstack::Str" not in path.read_bytes(): return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            loop = st.kind == K.WHILE_STMT
            if st.kind in (K.IF_STMT, K.WHILE_STMT): scan = _kids(st)[0]
            elif st.kind in (K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT) or _has_block(st): continue
            else: scan = st
            up, hits = {}, []
            for x, p in _walk(scan): up[x.hash] = p
            for x, _ in _walk(scan):
                if x.kind != K.CALL_EXPR or not _kids(x): continue
                f = _peel(_kids(x)[0])
                if x.spelling in ASKS and f.kind == K.MEMBER_REF_EXPR and _kids(f): f = _peel(_kids(f)[0])
                elif x.spelling == "operator[]" and _is_str(f.type): pass
                elif x.spelling in ASKS and f.kind == K.MEMBER_REF_EXPR and not _kids(f): continue
                else: continue
                if f.kind != K.MEMBER_REF_EXPR or not _is_str(f.type): continue
                t = _txt(src, f)
                if not re.fullmatch(r"\w+(?:(?:\.|->)\w+)*", t): continue
                if "->" in t and not t.startswith("this->") and _conditional_part(x, scan, up): continue     # `p && !p->name.empty()`
                if any(z.kind == K.CALL_EXPR and z.spelling in ("operator=", "operator+=", "append", "push_back", "clear", "reset") for z, _ in _walk(scan)): continue
                hits.append((f, t))
            if not hits: continue
            names = {}
            for f, t in hits:
                if t not in names: names[t] = _tmp("s")
                edits.append((f.extent.start.offset, f.extent.end.offset, names[t]))
            pre = " ".join(f"topstack::Str {v} = {t};" for t, v in names.items()); ind = _indent_at(src, st.extent.start.offset)
            if loop:
                b = _kids(st)[1]
                if b.kind != K.COMPOUND_STMT: edits = edits[:-len(hits)]; continue
                c = scan.extent
                edits += [(st.extent.start.offset, c.start.offset, f"while (true) {{\n{ind}    {pre}\n{ind}    if (!("), (c.end.offset, b.extent.start.offset + 1, ")) { break; }")]
            else: edits.append((st.extent.start.offset, st.extent.start.offset, f"{pre}\n{ind}"))
    if not edits: return 0
    _apply(path, src, sorted(edits, key=lambda e: (e[0], e[1])))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def fields_first(path, flags):
    """V78: a class that declares its fields after its methods declares them first: the form the checked code is compared in. Each keeps its
    access and their order among themselves, so nothing about the class changes."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not c.is_definition() or not _mine(c, path): continue
        ks = [k for k in _kids(c) if k.kind not in (K.CXX_ACCESS_SPEC_DECL, K.CXX_BASE_SPECIFIER)]
        fs = [i for i, k in enumerate(ks) if k.kind == K.FIELD_DECL]
        m = next((i for i, k in enumerate(ks) if k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE)), None)
        if not fs or m is None or fs[-1] < m: continue
        spans = {}
        for i in fs:
            a, e = ks[i].extent.start.offset, ks[i].extent.end.offset
            spans[a] = (max(e, spans.get(a, (0,))[0]), ks[i].access_specifier.name.lower())
        types = [k for k in ks if k.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.ENUM_DECL, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL)]
        if any(k.extent.start.offset > ks[m].extent.start.offset for k in types) or any(t.extent.start.offset <= a < t.extent.end.offset for t in types for a in spans): continue
        body = src.index(b"{", c.location.offset) + 1
        if types: body = _semi_end(src, max(t.extent.end.offset for t in types))
        out, acc = [], None; cut = []; ok = True
        for a, (e, ac) in sorted(spans.items()):
            z = _semi_end(src, e)
            if z == e: ok = False; break
            if ac != acc: out.append(f"{ac}:"); acc = ac
            out.append("    " + src[a:z].decode(errors="replace")); cut.append((a, z, ""))
        if not ok: continue
        first = next(k for k in ks if k.extent.start.offset >= body and k.extent.start.offset not in spans)
        edits += cut + [(body, body, "\n" + "\n".join(out) + f"\n{first.access_specifier.name.lower()}:")]; n += 1
    if not edits: return 0
    _apply(path, src, sorted(edits))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return n


def str_inits(path, flags):
    """V78: `P(Str u) : name(u) { ... }` of a Str field sets it at the start of the body, where the checked code sets fields: `{ name = u; ... }`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CONSTRUCTOR or not c.is_definition() or not _mine(c, path): continue
        b = next((k for k in _kids(c) if k.kind == K.COMPOUND_STMT), None)
        if b is None: continue
        ps = [p.extent.end.offset for p in c.get_arguments()]; a0 = src.index(b")", max(ps) if ps else c.location.offset) + 1
        t = src[a0:b.extent.start.offset].decode(errors="replace"); m = re.fullmatch(r"\s*:\s*(.*?)\s*", t, re.S)
        if not m: continue
        parts, d, cur = [], 0, ""
        for ch in m[1]:
            d += (ch in "({[") - (ch in ")}]")
            if ch == "," and d == 0: parts.append(cur); cur = ""
            else: cur += ch
        parts.append(cur); strs = {k.spelling for k in _kids(c.semantic_parent) if k.kind == K.FIELD_DECL and _is_str(k.type)}
        keep, sets = [], []
        for p in parts:
            q = re.fullmatch(r"\s*(\w+)\s*[({]\s*(.*?)\s*[)}]\s*", p, re.S)
            if q and q[1] in strs and q[1] not in {x.spelling for x in c.get_arguments()} and re.fullmatch(r"\w+|\"(?:\\.|[^\"\\])*\"|", q[2]): sets.append(f"{q[1]} = {q[2]};" if q[2] else "")
            else: keep.append(p.strip())
        if not sets: continue
        edits += [(a0, b.extent.start.offset, (" : " + ", ".join(keep) if keep else "") + " "), (b.extent.start.offset + 1, b.extent.start.offset + 1, " " + " ".join(s for s in sets if s))]
    if not edits: return 0
    _apply(path, src, sorted(edits))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits) // 2


def plain_escapes(path, flags):
    """V78: `"\\%"` is an escape C++ does not have: compilers read `%`, and so it is written."""
    t = path.read_text(errors="surrogateescape")
    def lit(m): return m[0] if m[0][0] == "/" else re.sub(r"\\([^abfnrtv0-7xuUN\\'\"?\n])|(\\[\s\S])", lambda z: z[1] or z[2], m[0])
    s = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'', lit, t, flags=re.S) if 'R"' not in t else t
    if s == t: return 0
    was = path.read_bytes(); path.write_text(s, errors="surrogateescape")
    if _parse(path, flags)[1]: path.write_bytes(was); return 0
    return 1


def range_values(path, flags):
    """V78: `for (const auto& s : words)` over a GrowBuf of numbers or strings takes each by value, `for (topstack::Str s : words)`: a Str is 8 bytes."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path): continue
        v = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None); r = next((k for k in _kids(c) if k.kind.is_expression()), None)
        if v is None or r is None or "GrowBuf<" not in r.type.get_canonical().spelling: continue
        t = v.type.get_canonical(); e = t.get_pointee() if t.kind.name == "LVALUEREFERENCE" else t
        if t.kind.name == "LVALUEREFERENCE" and not e.is_const_qualified(): continue
        s = re.sub(r"\bconst\b\s*", "", e.get_canonical().spelling).strip()
        if not (s == "topstack::Str" or e.get_canonical().kind.name in ("INT", "UINT", "LONG", "ULONG", "LONGLONG", "ULONGLONG", "SHORT", "USHORT", "CHAR_S", "SCHAR", "UCHAR", "DOUBLE", "FLOAT", "BOOL")): continue
        m = re.match(rf"for\s*\(\s*(.*?)\b{re.escape(v.spelling)}\s*:", _txt(src, c), re.S)
        if not m or m[1].strip() == s: continue
        a = c.extent.start.offset + len(_txt(src, c)[:m.start(1)].encode()); edits.append((a, a + len(m[1].encode()), s + " "))
    if not edits: return 0
    _apply(path, src, sorted(edits))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def literal_defaults(path, flags):
    """V78: `double data = 0;` as a field's first value (what a template's `T data = 0;` turns into) is written `0.0`; a bool's `0` is `false`, a char's `'\\0'`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.FIELD_DECL or not _mine(c, path): continue
        k = c.type.get_canonical().kind.name; i = _kids(c)[-1] if _kids(c) else None
        if k == "CHAR_S" and i is not None and _txt(src, i).strip() == "0": edits.append((i.extent.start.offset, i.extent.end.offset, r"'\0'")); continue
        if k not in ("DOUBLE", "FLOAT", "BOOL") or i is None or not re.fullmatch(r"-?\d+", _txt(src, i)): continue
        t = _txt(src, i); edits.append((i.extent.start.offset, i.extent.end.offset, ("false" if int(t) == 0 else "true") if k == "BOOL" else t + (".0" if k == "DOUBLE" else ".0f")))
    if edits: _apply(path, src, sorted(edits))
    return len(edits)


def nested_structs(path, flags):
    """V78: `class List { struct Node { ... }; Node* head; };` declares Node in front of the class. The name stays when the file has no other of it."""
    n = 0; skip = set()
    while n < 30:
        tu, errs = _parse(path, flags)
        if errs: return n
        src = path.read_bytes(); hit = None; again = False
        for c, p in _walk(tu.cursor):
            if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path) or p is None or p.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.spelling or not c.location.offset: continue
            if (p.spelling, c.spelling) in skip or not re.match(rb"(?:struct|class)\s+" + c.spelling.encode() + rb"\b", src[c.extent.start.offset:]): continue
            top = p
            while top.semantic_parent is not None and top.semantic_parent.kind in (K.STRUCT_DECL, K.CLASS_DECL): top = top.semantic_parent
            if any(x.kind in (K.STRUCT_DECL, K.CLASS_DECL) and x.spelling == c.spelling and x.is_definition() and x.hash != c.hash and _mine(x, path) for x, _ in _walk(tu.cursor)):
                new = f"{p.spelling}_{c.spelling}"                                  # V102: two classes with a `Node` each: List_Node, Tree_Node
                if re.search(rb"\b" + new.encode() + rb"\b", src): skip.add((p.spelling, c.spelling)); continue
                a, b = p.extent.start.offset, p.extent.end.offset; w = c.spelling.encode()
                inner = re.sub(rb'("(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/)|(?<![\w.>~])(~?)' + w + rb"\b(?!\s*::\s*~)", lambda m: m[1] or m[2] + new.encode(), src[a:b], flags=re.S)
                full = rb"\b" + p.spelling.encode() + rb"\s*::\s*" + w + rb"\b"; to = p.spelling.encode() + b"::" + new.encode()
                path.write_bytes(re.sub(full, to, src[:a]) + inner + re.sub(full, to, src[b:]))
                if _parse(path, flags)[1]: path.write_bytes(src); skip.add((p.spelling, c.spelling)); continue
                again = True; break
            hit = c, p, top; break
        if again: n += 1; continue
        if hit is None: return n
        c, p, top = hit; a, b = c.extent.start.offset, _semi_end(src, c.extent.end.offset)
        if b == c.extent.end.offset: skip.add((p.spelling, c.spelling)); continue                # `struct Node {...} *head;`
        text = src[a:b].decode(errors="surrogateescape"); at = top.extent.start.offset
        out = src[:at] + text.encode(errors="surrogateescape") + b"\n" + src[at:a] + src[b:]
        out = re.sub(rb"\b" + p.spelling.encode() + rb"\s*::\s*" + c.spelling.encode() + rb"\b", c.spelling.encode(), out)
        path.write_bytes(out)
        if _parse(path, flags)[1]: path.write_bytes(src); skip.add((p.spelling, c.spelling)); continue
        n += 1
    return n

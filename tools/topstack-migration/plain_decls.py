"""V105: declarations written the usual way, before the other rules look at them.

  auto_makes        `auto s = std::string{};` is `std::string s;`, `auto v = std::vector<int>(3);` is `std::vector<int> v(3);`
  element_pointers  `node* n = &arr[i]; n->x = 1;` is `node& n = arr[i]; n.x = 1;` when n is never set again and only looked through: then it is a name for the
                    element, and the rules for such names take it from there"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip
from array_rewrites import Unit, refused, nid, _whole, fresh

TK = cl.TypeKind


def auto_makes(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"auto" not in u.src: return 0
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
        t = v.type.get_canonical(); d = t.get_declaration()
        if t.kind != TK.RECORD or d.kind not in (K.CLASS_DECL, K.STRUCT_DECL, K.CLASS_TEMPLATE): continue
        m = re.match(r"(const\s+)?auto\s+(\w+)\s*=\s*((?:::)?[A-Za-z_][\w:]*(?:<[^;(){}=]*>)?)\s*([({])", u.text(p))
        if m is None or m[2] != v.spelling or re.match(r"(?:std::)?(?:move|make_\w+|forward|ref|cref)$", m[3]): continue
        whole = u.text(v).rstrip(); close = {"(": ")", "{": "}"}[m[4]]; args = u.text(p)[m.end():].rstrip().rstrip(";").rstrip()
        if not whole.endswith(close) or not args.endswith(close): continue
        depth = 1; ok = True                                                                          # the bracket that opens there closes at the end: not `T(a) + b`
        for i, c in enumerate(re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])+\'', lambda q: "_" * len(q[0]), args)):
            depth += (c in "({[") - (c in ")}]")
            if depth == 0 and i != len(args) - 1: ok = False; break
        i = _strip(_kids(v)[-1]) if _kids(v) else None                                                # a type of that name, not a function that gives one
        if not ok or depth or any(x.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.FUNCTION_TEMPLATE) and x.spelling == m[3].split("<")[0].split("::")[-1] for x in ([y.referenced for y, _ in _walk(v) if y.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) and y.referenced is not None and y.extent.start.offset == i.extent.start.offset] if i is not None else [])): continue
        inner = args[:-1].strip(); T = (m[1] or "") + m[3]
        if not inner and m[4] == "(" and not d.spelling: continue
        std = d.semantic_parent is not None and not _mine(d, path)
        new = f"{T} {v.spelling};" if not inner and std and not m[1] else f"{T} {v.spelling}{m[4] if inner else '{'}{args[:-1] if inner else ''}{close if inner else '}'};"
        s, e = _whole(u, p); edits.append((s, e, new))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "auto_makes") else len(edits)


def element_pointers(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for v, p in _walk(u.tu.cursor):
            if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or v.extent.start.offset in skip: continue
            t = v.type.get_canonical()
            if t.kind != TK.POINTER or t.get_pointee().get_canonical().kind != TK.RECORD or v.storage_class == cl.StorageClass.STATIC: continue
            m = re.fullmatch(r"((?:const\s+)?[\w:<> ,]+?)\s*\*\s*(?:const\s+)?" + re.escape(v.spelling) + r"\s*=\s*&\s*([\w.]+\s*\[.*\]|\(\s*[\w.]+\s*\[.*\]\s*\))\s*;?", u.text(p).strip(), re.S)
            if m is None or m[1].strip() == "auto": continue
            i = _strip(_kids(v)[-1])
            if i.kind != K.UNARY_OPERATOR or _strip(_kids(i)[0]).kind not in (K.ARRAY_SUBSCRIPT_EXPR, K.CALL_EXPR): continue
            f = u.fn(v); uses = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash] if f is not None else []
            if f is None or any(x.kind == K.LAMBDA_EXPR for x, _ in _walk(f)): continue
            eds = []
            for x in uses:
                q = u.parent.get(nid(x))
                while q is not None and q.kind == K.UNEXPOSED_EXPR: q = u.parent.get(nid(q))
                a, e = x.extent.start.offset, x.extent.end.offset; after = re.match(rb"\s*->\s*", u.src[e:e + 40])
                if q is not None and q.kind == K.MEMBER_REF_EXPR and after: eds.append((e, e + len(after[0]), "."))
                elif q is not None and q.kind == K.UNARY_OPERATOR and re.fullmatch(r"\*\s*" + re.escape(v.spelling), u.text(q).strip()): eds.append((q.extent.start.offset, q.extent.end.offset, v.spelling))
                else: eds = None; break
            skip.add(v.extent.start.offset)
            if eds is None or not uses: continue
            s, e = _whole(u, p); el = _strip(_kids(i)[0]); ix = _strip(_kids(el)[-1]); it = u.text(ix).strip(); pre = ""; place = m[2].strip()
            if not re.fullmatch(r"\w+", it) and ix.type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG) and place.count(it) == 1:             # the index as it is now
                k = fresh(u.src, "at"); pre = f"{ix.type.get_canonical().spelling.replace('const ', '')} {k} = {it}; "; place = place.replace(it, k)
            hit = [(s, e, f"{pre}{m[1].strip()}& {v.spelling} = {place};")] + eds; break
        if hit is None: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "element_pointers"): continue
        skip.clear(); n += 1
    return n

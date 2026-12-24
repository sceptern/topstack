"""V75: containers of pointers to the program's structs, wherever they are.

  pointer_tables    `Node* table[N];` at file scope, and `Node** t = new Node*[n]` or its malloc, are std::vector<Node*>
  pointer_elements  std::vector<Node*>, as a local, a parameter or a field, is a vector of `struct topstack_Node_ref { Node* p; }`:
                    the element a GrowBuf can hold. `v[i]` is `v[i].p`

A vector that loses elements again (pop_back, erase, clear) stays: ptr_bufs has a form for a local one.
"""
import re, sys
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, ROOT, _walk, _kids, _strip, _apply, _semi_end, _indent_at, _body, _mine, _in_lambda
from array_rewrites import Unit, refused, fresh, nid, key, _whole, DEBUG, Groups, _callee

TK = cl.TypeKind


def _target(path, t):
    """The struct S of the file when t is S*, else None."""
    c = t.get_canonical()
    if c.kind != TK.POINTER or c.get_pointee().get_canonical().kind != TK.RECORD: return None
    d = c.get_pointee().get_canonical().get_declaration(); d = d.get_definition() or d
    return d if d.spelling and re.fullmatch(r"\w+", d.spelling) and _mine(d, path) and not c.get_pointee().get_canonical().get_num_template_arguments() > 0 else None


def _vec(path, t):
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    c = t.get_canonical()
    if not re.sub(r"^const ", "", c.spelling).startswith("std::vector<") or c.get_num_template_arguments() < 1: return None
    return _target(path, c.get_template_argument_type(0))


def pointer_tables(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits, fills, n = u.src, [], [], 0
    m = next((f for f in u.fns if f.spelling in ("main", ROOT)), None)
    if m is None: return 0
    for v in [c for c in u.tu.cursor.get_children() if c.kind == K.VAR_DECL and _mine(c, path)] + [c for c, p in _walk(u.tu.cursor) if c.kind == K.VAR_DECL and p.kind == K.DECL_STMT and _mine(c, path)]:
        t = v.type.get_canonical(); g = u.fn(v) is None; late = None
        so = r"sizeof\s*(?:\(\s*[\w :*]+\s*\)|\(\s*\*\s*\w+\s*\))"
        if t.kind == TK.CONSTANTARRAY:
            S = _target(path, t.element_type); init = src[v.location.offset + len(v.spelling):v.extent.end.offset].decode().strip()
            z = re.fullmatch(r"\[([^\[\]]*)\]\s*(=\s*\{\s*(0|NULL|nullptr)?\s*\})?", init)
            size = z[1].strip() if z else None
        elif t.kind == TK.POINTER and not g:
            S = _target(path, t.get_pointee()); txt = u.text(v)
            z = re.search(r"=\s*new\s+[\w:\s]+\*\s*\[(.+)\]\s*(\(\s*\)|\{\s*\})?$", txt, re.S) or re.search(rf"=\s*(?:\([^()]*\)\s*)?malloc\s*\(\s*(.+?)\s*\*\s*{so}\s*\)$", txt, re.S) \
                or re.search(rf"=\s*(?:\([^()]*\)\s*)?malloc\s*\(\s*{so}\s*\*\s*(.+)\)$", txt, re.S) or re.search(rf"=\s*(?:\([^()]*\)\s*)?calloc\s*\(\s*(.+?)\s*,\s*{so}\s*\)$", txt, re.S)
            size = z[1].strip() if z else None
            if size is None and "=" not in txt:            # `Node** t;` and one `t = (Node**)malloc(...);` in the same block
                q = u.parent.get(nid(v)); b = u.parent.get(nid(q)) if q is not None else None
                sets = [x for x, _ in _walk(u.fn(v)) if x.kind == K.BINARY_OPERATOR and u.op(x) == "=" and _strip(_kids(x)[0]).kind == K.DECL_REF_EXPR and _strip(_kids(x)[0]).referenced is not None and _strip(_kids(x)[0]).referenced.hash == v.hash]
                if len(sets) == 1 and b is not None and u.up(sets[0]) is not None and nid(u.up(sets[0])) == nid(b):
                    r = "= " + u.text(_kids(sets[0])[1]).strip()
                    z = re.search(r"=\s*new\s+[\w:\s]+\*\s*\[(.+)\]\s*(\(\s*\)|\{\s*\})?$", r, re.S) or re.search(rf"=\s*(?:\([^()]*\)\s*)?malloc\s*\(\s*(.+?)\s*\*\s*{so}\s*\)$", r, re.S) \
                        or re.search(rf"=\s*(?:\([^()]*\)\s*)?malloc\s*\(\s*{so}\s*\*\s*(.+)\)$", r, re.S) or re.search(rf"=\s*(?:\([^()]*\)\s*)?calloc\s*\(\s*(.+?)\s*,\s*{so}\s*\)$", r, re.S)
                    if z: size, late = z[1].strip(), sets[0]
        else: continue
        if S is None or not size or "extern" in u.text(v).split() or "static" in u.text(v).split() and not g: continue
        p = u.parent.get(nid(v))
        if not g and (p is None or len(_kids(p)) != 1): continue
        ed, ok = [], True
        for x, _ in _walk(u.tu.cursor):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.canonical.hash != v.canonical.hash: continue
            q = u.up(x)
            if late is not None and q is not None and nid(q) == nid(late): continue
            if q is not None and q.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(q)[0]).hash == x.hash and not (u.up(q) is not None and u.up(q).kind == K.UNARY_OPERATOR and u.text(u.up(q)).startswith("&")): continue
            if q is not None and (q.kind == K.CXX_DELETE_EXPR or q.kind == K.CALL_EXPR and q.spelling == "free") and u.is_stmt(q) and not g: ed.append((*_whole(u, q), "")); continue
            ok = False; break
        if not ok: continue
        if g:
            decl = [c for c in u.tu.cursor.get_children() if c.kind == K.VAR_DECL and c.extent.start.offset == v.extent.start.offset]
            if len(decl) != 1: continue
            ed.append((v.extent.start.offset, v.extent.end.offset, f"static std::vector<{S.spelling}*> {v.spelling}")); fills.append(f"{v.spelling}.assign({size}, nullptr);")
        elif late is not None: ed += [(*_whole(u, p), ""), (*_whole(u, late), f"std::vector<{S.spelling}*> {v.spelling}({size}, nullptr);")]
        else: ed.append((*_whole(u, p), f"std::vector<{S.spelling}*> {v.spelling}({size}, nullptr);"))
        edits += ed; n += 1
    if not n: return 0
    if fills: b = _body(m).extent.start.offset + 1; edits.append((b, b, "".join(f"\n    {x}" for x in fills)))
    if b"#include <vector>" not in src: edits.append((0, 0, "#include <vector>\n"))
    _apply(path, src, sorted(set(edits)))
    return 0 if refused(path, src, flags, "pointer_tables") else n


def pointer_elements(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    src, g, decls = u.src, Groups(), {}
    for c, p in _walk(u.tu.cursor):
        if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(c, path) and _vec(path, c.type) and key(c): decls.setdefault(key(c), []).append(c)
    if not decls: return 0
    S = {k: _vec(path, ds[0].type) for k, ds in decls.items()}
    for k in decls: g.find(k)
    # a name the program gives the type (`using Row = std::vector<Node*>`) is not followed
    wrap = lambda k: f"topstack_{S[k].spelling}_ref"
    def named(k, d):
        t = src[d.extent.start.offset:d.location.offset if d.spelling else d.extent.end.offset].decode(errors="replace")
        return re.fullmatch(r"(?:static\s+)?(?:const\s+)?(?:std::)?vector\s*<\s*(?:struct\s+)?(?:\w+::)*" + S[k].spelling + r"\s*\*\s*>\s*(?:const\s*)?&?\s*", t)
    for k, ds in decls.items():
        for d in ds:
            m = named(k, d); p = u.parent.get(nid(d))
            if not m or d.kind == K.PARM_DECL and (d.type.kind != TK.LVALUEREFERENCE or d.semantic_parent is None or d.semantic_parent.canonical.hash not in u.defs): g.drop(k); continue
            if d.kind == K.VAR_DECL and p is not None and p.kind == K.DECL_STMT and len(_kids(p)) != 1 or d.kind == K.VAR_DECL and p is not None and p.kind == K.CXX_FOR_RANGE_STMT: g.drop(k); continue
            o = d.extent.start.offset; i = m[0].index("<"); j = m[0].rindex(">")
            g.edit(k, o + i, o + j + 1, f"<{wrap(k)}>"); g.mark(k)
            rest = src[d.location.offset + len(d.spelling):d.extent.end.offset].decode(errors="replace").strip() if d.kind != K.PARM_DECL else ""
            a0 = d.location.offset + len(d.spelling)
            if rest in ("", "{}", "()"): continue
            n = re.fullmatch(r"\((.*)\)", rest, re.S); l = re.fullmatch(r"=?\s*\{(.*)\}", rest, re.S); a = cr._split_top(n[1]) if n else []
            if n and (len(a) == 1 and not re.search(r"\bbegin\b", a[0]) and not re.fullmatch(r"\s*\w+\s*", a[0]) or len(a) == 1 and re.fullmatch(r"\s*\d+\s*", a[0]) or len(a) == 2 and a[1].strip() in ("nullptr", "NULL", "0")): g.edit(k, a0, d.extent.end.offset, f"({a[0].strip()})")
            elif l: g.edit(k, a0, d.extent.end.offset, " = {" + ", ".join(f"{wrap(k)}{{{x.strip()}}}" for x in cr._split_top(l[1])) + "}")
            else: g.drop(k)
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or not _mine(c, path) or key(c.referenced) not in decls: continue
        k = key(c.referenced); p = u.up(c); W = wrap(k)
        if p is None: g.drop(k); continue
        if p.kind == K.CALL_EXPR and p.spelling == "operator[]": g.edit(k, p.extent.end.offset, p.extent.end.offset, ".p"); continue
        if p.kind == K.MEMBER_REF_EXPR:
            m, call = p.spelling, u.up(p)
            if call is None or call.kind != K.CALL_EXPR: g.drop(k); continue
            a = list(call.get_arguments())
            if m in ("size", "empty", "reserve"): continue
            if m in ("at", "front", "back"): g.edit(k, call.extent.end.offset, call.extent.end.offset, ".p"); continue
            if m in ("push_back", "emplace_back") and len(a) == 1 and u.is_stmt(call) and not re.fullmatch(r"\w+", u.text(a[0]).strip()):
                t = fresh(src, "e"); o = call.extent.start.offset
                g.edit(k, o, call.extent.end.offset, f"{S[k].spelling}* {t} = {u.text(a[0])};\n{_indent_at(src, o)}{u.text(c)}.push_back({W}{{{t}}})"); continue
            if m in ("push_back", "emplace_back") and len(a) == 1 and u.is_stmt(call): g.edit(k, call.extent.start.offset, call.extent.end.offset, f"{u.text(c)}.push_back({W}{{{u.text(a[0])}}})"); continue
            if m == "resize" and u.is_stmt(call) and (len(a) == 1 or not u.text(a[1]) or u.text(a[1]).strip() in ("nullptr", "NULL")): g.edit(k, call.extent.start.offset, call.extent.end.offset, f"{u.text(c)}.resize({u.text(a[0])})"); continue
            if m == "assign" and u.is_stmt(call) and len(a) == 2 and u.text(a[1]).strip() in ("nullptr", "NULL"): g.edit(k, call.extent.start.offset, call.extent.end.offset, f"{u.text(c)}.assign({u.text(a[0])}, {W}{{}})"); continue
            g.drop(k); continue
        if p.kind == K.CXX_FOR_RANGE_STMT:
            m = re.match(r"for\s*\(\s*(?:const\s+)?(?:auto|(?:struct\s+)?[\w:]+)\s*(?:const\s*)?\*?\s*(?:const\s*)?(&{0,2})\s*(\w+)\s*:\s*([\w.>-]+)\s*\)", u.text(p)); b = _kids(p)[-1]
            v = next((z for z in _kids(p) if z.kind == K.VAR_DECL), None)
            if not m or v is None or b.kind != K.COMPOUND_STMT or m[1] and any(z.kind == K.BINARY_OPERATOR and u.op(z) == "=" and _strip(_kids(z)[0]).spelling == v.spelling for z, _ in _walk(b)): g.drop(k); continue
            r = fresh(src, "y"); o = p.extent.start.offset
            g.edit(k, o, o + len(m[0].encode()), f"for ({W} {r} : {m[3]})"); g.edit(k, b.extent.start.offset + 1, b.extent.start.offset + 1, f" {S[k].spelling}* {m[2]} = {r}.p;"); continue
        if p.kind == K.CALL_EXPR and _callee(u, p) is not None:
            i = next((i for i, a in enumerate(p.get_arguments()) if _strip(a).hash == c.hash), None); q = ("p", _callee(u, p).canonical.hash, i)
            if i is not None and q in decls: g.join(k, q); continue
        g.drop(k)
    ch = g.chosen()
    if not ch: return 0
    edits = [e for r in ch for e in g.edits.get(r, [])]
    for s in {S[k].hash: S[k] for k in decls if g.find(k) in ch}.values():
        if f"struct topstack_{s.spelling}_ref ".encode() in src: continue
        o = _semi_end(src, s.extent.end.offset)
        # a struct whose own field is such a vector: the holder goes ahead of it
        if any(ds[0].kind == K.FIELD_DECL and S[k].hash == s.hash and ds[0].semantic_parent.hash == s.hash for k, ds in decls.items()):
            o = s.extent.start.offset; edits.append((o, o, f"struct {s.spelling};\nstruct topstack_{s.spelling}_ref {{ {s.spelling}* p = nullptr; }};\n"))
        else: edits.append((o, o, f"\nstruct topstack_{s.spelling}_ref {{ {s.spelling}* p = nullptr; }};"))
    _apply(path, src, sorted(set(edits), key=lambda e: (e[0], e[1])))
    return 0 if refused(path, src, flags, "pointer_elements") else len(ch)


def small_tables_back(path, flags):
    """V75: a table of a fixed size (`Node* a[4]`) that did not become a GrowBuf is an array again, not a vector."""
    import certify_rewrites as cr
    tu, errs = cr._parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); vs = {}
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not cr._mine(v, path) or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
        t = src[p.extent.start.offset:p.extent.end.offset].decode(errors="replace")
        m = re.fullmatch(r"std::vector<(topstack_\w+_ref)>\s+(\w+)\((\d+)\);?", t.strip())
        if m and int(m[3]) <= 256: vs[v.hash] = [p, m, True]
    if not vs: return 0
    for c, _ in _walk(tu.cursor):
        if c.kind != K.DECL_REF_EXPR or c.referenced is None or c.referenced.hash not in vs: continue
        o = c.extent.end.offset
        if not re.match(rb"\s*\[", src[o:o + 8]): vs[c.referenced.hash][2] = False
    edits = [(p.extent.start.offset, p.extent.start.offset + len(m[0].rstrip(";")), f"{m[1]} {m[2]}[{m[3]}]") for p, m, ok in vs.values() if ok]
    if not edits: return 0
    _apply(path, src, edits)
    if cr._parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)

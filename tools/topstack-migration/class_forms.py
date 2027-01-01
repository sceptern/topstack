"""V75: classes as people write them, in the one-constructor form the checker takes.

  one_constructor   constructors that nothing calls go. When more than one is used, the default one stays and
                    each other becomes a method called right after the declaration: `Tree t(5);` is
                    `Tree t; t.topstack_init1(5);`, which sets the same fields to the same values.
"""
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _strip, _apply, _semi_end, _indent_at, _body, _mine, _scalar
from array_rewrites import Unit, in_order, refused, nid, _whole

TK = cl.TypeKind


def _line_cut(src, a, b):
    ls = src.rfind(b"\n", 0, a) + 1; le = src.find(b"\n", b)
    return (ls, le + 1, "") if src[ls:a].strip() == b"" and le >= 0 and src[b:le].strip() == b"" else (a, b, "")


def one_constructor(path, flags):
    done = 0
    while done < 20:
        u = Unit(path, flags)
        if u.errs: return done
        src, edits = u.src, None
        uses = {}
        for c, p in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.CONSTRUCTOR: uses.setdefault(c.referenced.canonical.hash, []).append(c)
        for cls, p in _walk(u.tu.cursor):
            if cls.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not cls.is_definition() or not _mine(cls, path): continue
            cs = [k for k in _kids(cls) if k.kind == K.CONSTRUCTOR]
            if len(cs) < 2 or any(k.kind == K.CXX_BASE_SPECIFIER for k in _kids(cls)): continue
            alld = {k.canonical.hash: [d for d, _ in _walk(u.tu.cursor) if d.kind == K.CONSTRUCTOR and _mine(d, path) and d.canonical.hash == k.canonical.hash] for k in cs}
            dead = [k for k in cs if not uses.get(k.canonical.hash)]
            if dead and len(dead) < len(cs) or dead and any(not list(k.get_arguments()) for k in cs):
                keep = [k for k in cs if k not in dead] or [k for k in cs if not list(k.get_arguments())][:1]
                gone = [k for k in dead if k not in keep]
                if gone:
                    edits = [_line_cut(src, d.extent.start.offset, _semi_end(src, d.extent.end.offset)) for k in gone for d in alld[k.canonical.hash]]
                    break
            # several are used: all but the default one become methods
            zero = next((k for k in cs if not list(k.get_arguments())), None)
            rest = [k for k in cs if k is not zero and uses.get(k.canonical.hash)]
            zb = zero.get_definition() if zero is not None else None
            if zb is not None and _body(zb) is not None and any(x.kind in (K.CALL_EXPR, K.CXX_NEW_EXPR) for x, _ in _walk(_body(zb))): continue
            ed, ok = [], True
            for n, k in enumerate(rest, 1):
                nm = f"topstack_init{n}"
                if nm.encode() in src or len(alld[k.canonical.hash]) != 1 or not k.is_definition(): ok = False; break
                if len(list(k.get_arguments())) == 1 and list(k.get_arguments())[0].type.get_canonical().get_pointee().get_canonical().spelling.replace("const ", "") == cls.type.get_canonical().spelling: ok = False; break
                b = _body(k); head = src[k.location.offset + len(k.spelling):b.extent.start.offset].decode()
                d = 0; e = 0
                for e, ch in enumerate(head):
                    d += {"(": 1, ")": -1}.get(ch, 0)
                    if d == 0 and ch == ")": break
                params, init = head[:e + 1], head[e + 1:].replace("noexcept", "").strip()
                sets = ""
                if init:
                    if not init.startswith(":"): ok = False; break
                    for part in cr._split_top(init[1:]):
                        m = re.fullmatch(r"\s*(\w+)\s*([({])(.*)[)}]\s*", part, re.S)
                        if not m or not any(f.kind == K.FIELD_DECL and f.spelling == m[1] and f.type.get_canonical().kind != TK.RECORD for f in _kids(cls)): ok = False; break
                        sets += f" this->{m[1]} = {m[3].strip() or '{}'};"
                    if not ok: break
                ed += [(k.extent.start.offset, b.extent.start.offset + 1, f"void {nm}{params} {{{sets}")]
                for c in uses[k.canonical.hash]:
                    v = u.up(c); ds = u.parent.get(nid(v)) if v is not None else None
                    if v is None or v.kind != K.VAR_DECL or ds is None or ds.kind != K.DECL_STMT or len(_kids(ds)) != 1 or v.type.get_canonical().get_declaration().hash != cls.hash or u.up(ds) is None or u.up(ds).kind != K.COMPOUND_STMT: ok = False; break
                    t = src[v.location.offset + len(v.spelling):v.extent.end.offset].decode().strip()
                    if not t and all("=" in x for x in cr._split_top(params.strip()[1:-1])): t = "(" + ", ".join(x.split("=", 1)[1].strip() for x in cr._split_top(params.strip()[1:-1])) + ")"      # V102: `C x;` of C(long v = 0)
                    if not re.match(r"[({]", t) or "static" in u.text(ds).split(): ok = False; break
                    lo, hi = _whole(u, ds); ed.append((lo, hi, f"{cls.spelling} {v.spelling};\n{_indent_at(src, lo)}{v.spelling}.{nm}({t[1:-1].strip()});"))
                if not ok: break
            if ok and ed and zero is None:
                b = src.find(b"{", cls.location.offset) + 1; ed.append((b, b, f"\n public:\n    {cls.spelling}() {{}}\n" + (" private:\n" if cls.kind == K.CLASS_DECL else "")))
            if ok and ed: edits = ed; break
        if not edits: return done
        _apply(path, src, sorted(set(edits)))
        if refused(path, src, flags, "one_constructor"): return done
        done += 1
    return done


def unused_methods(path, flags):
    """In a file with main, a method that nothing calls goes, as unused functions do. Not a virtual one, nor one
    whose name a template mentions."""
    u = Unit(path, flags)
    if u.errs or not any(f.spelling == "main" for f in u.fns): return 0
    src = u.src; by = {}; owner = {}
    for c, p in _walk(u.tu.cursor):
        if c.kind == K.CXX_METHOD and _mine(c, path) and c.semantic_parent is not None and c.semantic_parent.kind in (K.CLASS_DECL, K.STRUCT_DECL):
            by.setdefault(c.canonical.hash, []).append(c)
    if not by: return 0
    tmpl = "\n".join(u.text(t) for t in u.templates)
    refs = {}
    for c, p in _walk(u.tu.cursor):
        if c.kind == K.OVERLOADED_DECL_REF and _mine(c, path): tmpl += "\n" + c.spelling
        if c.referenced is None or c.kind not in (K.CALL_EXPR, K.MEMBER_REF_EXPR, K.DECL_REF_EXPR) or c.referenced.canonical.hash not in by: continue
        f = u.fn(c); refs.setdefault(c.referenced.canonical.hash, set()).add(f.canonical.hash if f is not None else None)
    live = {h for h, cs in by.items() if any(c.is_virtual_method() or c.is_default_method() for c in cs) or re.search(rf"\b{re.escape(cs[0].spelling)}\b", tmpl)
            or any(f not in by for f in refs.get(h, ())) or cs[0].spelling in ("begin", "end") or cs[0].spelling.startswith("operator") and cs[0].spelling != "operator=" }
    while True:
        more = {h for h in by if h not in live and refs.get(h, set()) & live}
        if not more: break
        live |= more
    dead = [c for h, cs in by.items() if h not in live for c in cs]
    if not dead: return 0
    edits = []
    for c in dead:
        a, e = c.extent.start.offset, _semi_end(src, c.extent.end.offset)
        m = re.search(rb"(?:(?:[ \t]*//[^\n]*\n)+|/\*(?:(?!\*/).)*\*/[ \t]*\n)[ \t]*\Z", src[:a], re.S)
        edits.append((m.start() if m else a, e, ""))
    keep = []
    for x in sorted(edits):
        if not keep or x[0] >= keep[-1][1]: keep.append(x)
    _apply(path, src, keep)
    if refused(path, src, flags, "unused_methods"): return 0
    print("  dropped methods that nothing calls: " + ", ".join(sorted({f"{c.semantic_parent.spelling}::{c.spelling}" for c in dead})))
    return len(dead)


def plain_class_names(path, flags):
    """In a method, a parameter or local with the name of a field or method of its class is renamed (the checker
    knows one meaning per name). A class with methods and no field gets one that nothing uses, a constructor that
    does nothing goes, and one that does something stands before the methods."""
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits = u.src, []
    for f in u.fns:
        cls = f.semantic_parent
        if f.kind not in (K.CXX_METHOD, K.CONSTRUCTOR) or cls is None or not _mine(cls, path): continue
        names = {k.spelling for k in _kids(cls) if k.kind in (K.FIELD_DECL, K.CXX_METHOD)}
        ren = {}
        for d, _ in _walk(f):
            if d.kind in (K.PARM_DECL, K.VAR_DECL) and d.spelling in names:
                n = d.spelling + "_"
                while re.search(rb"\b" + n.encode() + rb"\b", src): n += "_"
                ren[d.hash] = n; edits.append((d.location.offset, d.location.offset + len(d.spelling), n))
        for x, _ in _walk(f):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in ren and u.text(x) == x.referenced.spelling:
                edits.append((x.extent.start.offset, x.extent.end.offset, ren[x.referenced.hash]))
        for x, _ in _walk(f):                              # `Tree::root` inside Tree is `root`
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR):
                m = re.match(rf"(?:\w+\s*::\s*)*{re.escape(cls.spelling)}\s*::\s*(?=\w+$)", u.text(x)) if cls.spelling else None
                if m and x.referenced is not None and x.referenced.kind in (K.FIELD_DECL, K.CXX_METHOD) and x.referenced.semantic_parent == cls: edits.append((x.extent.start.offset, x.extent.start.offset + len(m[0].encode()), ""))
    for cls, _ in _walk(u.tu.cursor):
        if cls.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not cls.is_definition() or not _mine(cls, path): continue
        ks = _kids(cls); ms = [k for k in ks if k.kind == K.CXX_METHOD]
        if not ms or any(k.kind == K.CXX_BASE_SPECIFIER for k in ks): continue
        o = src.find(b"{", cls.location.offset) + 1; back = "\n private:" if cls.kind == K.CLASS_DECL else ""
        if not any(k.kind == K.FIELD_DECL for k in ks): edits.append((o, o, f"\n    int topstack_none = 0;"))
        for k in ks:                                       # `T* p;` and `T* p{};` say what they start as
            if k.kind != K.FIELD_DECL or k.is_bitfield(): continue
            t = k.type.get_canonical(); z = "nullptr" if t.kind == TK.POINTER else cr._zero(k.type) if cr._scalar(k.type) else None
            if z is None: continue
            rest = src[k.location.offset + len(k.spelling):k.extent.end.offset].decode().strip()
            if rest == "" and src[k.extent.end.offset:k.extent.end.offset + 8].lstrip()[:1] == b";": edits.append((k.extent.end.offset, k.extent.end.offset, f" = {z}"))
            elif (m := re.fullmatch(r"\{\s*([^{}]*?)\s*\}", rest)): edits.append((k.location.offset + len(k.spelling), k.extent.end.offset, f" = {m[1] or z}"))
        cs = [k for k in ks if k.kind == K.CONSTRUCTOR]
        if len(cs) == 1 and cs[0].is_definition() and _body(cs[0]) is not None:
            c = cs[0]; b = _body(c); head = src[c.location.offset + len(c.spelling):b.extent.start.offset].decode()
            m = re.fullmatch(r"(\s*\([^()]*\)\s*(?:noexcept\s*)?):(.*)", head, re.S)
            if m:                                         # `: n(0), p(q)`: a constant is the field's own first value, the rest is set in the body
                fields = {k.spelling: k for k in ks if k.kind == K.FIELD_DECL}; keep, sets, fd = [], [], []
                for part in cr._split_top(m[2]):
                    z = re.fullmatch(r"\s*(\w+)\s*([({])(.*)[)}]\s*", part, re.S); f = fields.get(z[1]) if z else None
                    if f is None or not (_scalar(f.type) or f.type.get_canonical().kind == TK.POINTER) or f.type.is_const_qualified(): keep = None; break
                    v = z[3].strip() or ("nullptr" if f.type.get_canonical().kind == TK.POINTER else cr._zero(f.type))
                    if re.fullmatch(r"-?[\d.]+[fFuUlL]*|nullptr|NULL|true|false|'(?:\\.|[^'])'", v): fd.append((f, v))
                    elif any(re.search(rf"\b{n}\b", v) for n in fields): keep = None; break
                    else: sets.append(f" {'this->' if any(q.spelling == z[1] for q in c.get_arguments()) else ''}{z[1]} = {v};")
                if keep is not None:
                    gone = {e[0] for e in edits}
                    for f, v in fd:
                        a = f.location.offset + len(f.spelling); edits = [e for e in edits if not (a <= e[0] <= f.extent.end.offset)]
                        edits.append((a, f.extent.end.offset, f" = {v}"))
                    edits.append((c.location.offset + len(c.spelling), b.extent.start.offset + 1, m[1].rstrip() + " {" + "".join(sets)))
                    _apply(path, src, in_order(edits))
                    if refused(path, src, flags, "plain_class_names"): return 0
                    return 1 + plain_class_names(path, flags)
            if not _kids(b) and re.fullmatch(r"\s*\(\s*\)\s*(noexcept)?\s*", head): edits.append(_line_cut(src, c.extent.start.offset, _semi_end(src, c.extent.end.offset)))
            elif ms[0].extent.start.offset < c.extent.start.offset:
                a, e, _t = _line_cut(src, c.extent.start.offset, c.extent.end.offset); m0 = ms[0].extent.start.offset
                acc = "protected" if c.access_specifier == cl.AccessSpecifier.PROTECTED else "private" if c.access_specifier == cl.AccessSpecifier.PRIVATE else "public"
                was = {cl.AccessSpecifier.PUBLIC: "public", cl.AccessSpecifier.PROTECTED: "protected"}.get(ms[0].access_specifier, "private")
                edits += [(a, e, ""), (m0, m0, f"{acc}:\n    {u.text(c)}\n{was}:\n    ")]
    if not edits: return 0
    _apply(path, src, in_order(edits))
    return 0 if refused(path, src, flags, "plain_class_names") else len(edits)


def plain_methods(path, flags):
    """`int size() const` is `int size()`: the const only stops the method changing its object, which a program that
    compiles does not do, and the checked form has none. Objects reached through `const T&` get a plain reference."""
    u = Unit(path, flags)
    if u.errs: return 0
    src, edits, names = u.src, [], set()
    for f, _ in _walk(u.tu.cursor):
        if f.kind != K.CXX_METHOD or not _mine(f, path) or not f.is_const_method() or f.semantic_parent.kind not in (K.CLASS_DECL, K.STRUCT_DECL): continue
        end = _body(f).extent.start.offset if _body(f) is not None else f.extent.end.offset
        t = src[f.location.offset:end]; ms = list(re.finditer(rb"\bconst\b", t))
        i = t.rfind(b")"); ms = [m for m in ms if m.start() > i]
        twin = next((g for g in _kids(f.semantic_parent) if g.kind == K.CXX_METHOD and g.spelling == f.spelling and g.hash != f.hash and not g.is_const_method() and [q.type.spelling for q in g.get_arguments()] == [q.type.spelling for q in f.get_arguments()]), None)
        if twin is not None and _body(f) is not None and _body(twin) is not None and re.sub(r"\s+", "", u.text(_body(f))) == re.sub(r"\s+", "", u.text(_body(twin))) and f.lexical_parent.hash == f.semantic_parent.hash:
            edits.append((f.extent.start.offset, f.extent.end.offset, "")); names.add(f.semantic_parent.spelling); continue        # V104: `const T& at(int i) const` beside the same `T& at(int i)`
        if ms: edits.append((f.location.offset + ms[-1].start(), f.location.offset + ms[-1].end(), "")); names.add(f.semantic_parent.spelling)
    if not edits: return 0
    for d, _ in _walk(u.tu.cursor):
        if d.kind in (K.PARM_DECL, K.VAR_DECL) and _mine(d, path):
            t = src[d.extent.start.offset:d.location.offset if d.spelling else d.extent.end.offset]
            m = re.match(rb"const\s+(?=(?:struct\s+)?(\w+)\s*[&*]?)", t)
            if m and m[1].decode() in names: edits.append((d.extent.start.offset, d.extent.start.offset + len(m[0]), ""))
    _apply(path, src, sorted(set(edits)))
    return 0 if refused(path, src, flags, "plain_methods") else len(edits)

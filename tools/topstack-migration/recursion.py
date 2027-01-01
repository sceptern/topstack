"""V105: a recursive function that has buffers of its own.

    std::vector<int> sorted(std::vector<int> v) { std::vector<int> left, right; ..  left = sorted(left); right = sorted(right); .. }

The checked code has no buffer of a function open while the function calls itself, and a recursive call hands its references on as they are. So the function gets its
buffers from outside, one of each for all its calls, and a call keeps on a stack (`keep`) what it still needs when it calls itself:

    void sorted_again(GrowBuf<int>& v, GrowBuf<int>& out, GrowBuf<int>& left, GrowBuf<int>& right, GrowBuf<int>& keep)
    void sorted(GrowBuf<int>& v, GrowBuf<int>& out) { GrowBuf<int> left; ..  sorted_again(v, out, left, right, keep); }

A recursive call f(left, left2) is: what this call needs later goes on `keep`; v takes left's elements; f_again(v, out, ..); left2 takes out's elements; everything is
taken back from `keep`, the last thing first. The elements are numbers, texts, or structs of those. The variables are this function's own and nobody else knows them, so
no one can see the difference. It copies the kept elements once each way for a call, so it is for functions the verifier refuses otherwise (second_forms.py)."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _indent_at, _body
from array_rewrites import Unit, _whole, fresh, refused, nid, no_effects, in_order, FUNC, LOOPS
from last_forms import NUMBERS, REFS, _inner, _lent

TK = cl.TypeKind


def _element(t, path):
    """(the element type of a GrowBuf, its fields if it is a struct) for numbers, texts and plain structs of those, else None."""
    m = re.fullmatch(r"(?:const )?topstack::GrowBuf<(.+)>", t.get_canonical().spelling)
    if not m: return None
    e = t.get_canonical().get_template_argument_type(0).get_canonical()
    if e.kind in NUMBERS or e.spelling == "topstack::Str": return e.spelling, None
    d = e.get_declaration()
    if e.kind != TK.RECORD or not _mine(d, path) or any(k.kind not in (K.FIELD_DECL, K.CXX_ACCESS_SPEC_DECL) or k.kind == K.FIELD_DECL and k.type.get_canonical().kind not in NUMBERS and k.type.get_canonical().spelling != "topstack::Str" for k in _kids(d)): return None
    return d.spelling, [k.spelling for k in _kids(d) if k.kind == K.FIELD_DECL]


def _push(to, frm, i, el):
    """The statement that adds element i of `frm` to `to`."""
    T, fields = el
    return f"if (!{to}.push(" + (f"{frm}[{i}]" if fields is None else f"{T}{{{', '.join(f'{frm}[{i}].{f}' for f in fields)}}}") + ")) std::abort();"


def _add(src, to, frm, el, nl):
    """A loop that adds the elements of the buffer `frm` to `to`."""
    i = fresh(src, "i"); return f"for (int {i} = 0; {i} < static_cast<int>({frm}.size()); ++{i}) {{{nl}    {_push(to, frm, i, el)}{nl}}}{nl}"


def _changes(u, f, q):
    """f may change what its parameter q names: it does something with it other than reading."""
    for x, _ in _walk(f):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != q.hash: continue
        p = u.parent.get(nid(x)); c = x
        while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): c, p = p, u.parent.get(nid(p))
        if p is not None and p.kind == K.MEMBER_REF_EXPR and p.spelling == "size": continue
        if p is not None and p.kind == K.CXX_FOR_RANGE_STMT:
            v = next((k for k in _kids(p) if k.kind == K.VAR_DECL), None)
            if v is not None and v.type.kind not in REFS: continue
        if p is not None and p.kind == K.CALL_EXPR and p.spelling == "operator[]":
            c, p = p, u.parent.get(nid(p))
            while p is not None and p.kind in (K.PAREN_EXPR, K.MEMBER_REF_EXPR) and p.type.get_canonical().kind in (*NUMBERS, TK.RECORD): c, p = p, u.parent.get(nid(p))
            if p is not None and p.kind == K.UNEXPOSED_EXPR: continue                              # read: an lvalue becomes its value
        if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.canonical.hash != f.canonical.hash and p.referenced.canonical.hash in u.defs:
            g = u.defs[p.referenced.canonical.hash]; a = list(p.get_arguments()); k = next((i for i, y in enumerate(a) if y.extent.start.offset <= x.extent.start.offset < y.extent.end.offset), None)
            if k is not None and k < len(list(g.get_arguments())) and g.canonical.hash != f.canonical.hash and not _changes(u, g, list(g.get_arguments())[k]): continue
        if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.canonical.hash == f.canonical.hash: continue        # itself: what this loop is about
        return True
    return False


def _holder(u, d):
    """The block a local is declared in."""
    p = u.parent.get(nid(d)); return u.parent.get(nid(p)) if p is not None and p.kind == K.DECL_STMT else None


def _within(c, b): return b.extent.start.offset <= c.extent.start.offset and c.extent.end.offset <= b.extent.end.offset


def _needed(u, f, d, c):
    """The local d may be read after the call c: it is named further on, or the call is in a loop that d is declared outside of."""
    if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash and x.extent.start.offset >= c.extent.end.offset for x, _ in _walk(f)): return True
    p = u.parent.get(nid(c))
    while p is not None and p.kind not in FUNC:
        if p.kind in LOOPS and not _within(d, p): return any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash and _within(x, p) for x, _ in _walk(f))
        p = u.parent.get(nid(p))
    return False


def _dead(u, f, q, c):
    """Nobody reads what the parameter q holds at the call c again: the next thing done to it, in the same run of statements, is q.clear()."""
    x = min((x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == q.hash and x.extent.start.offset >= c.extent.end.offset), key=lambda x: x.extent.start.offset, default=None)
    if x is None: return False
    s = u.stmt(x); b = u.parent.get(nid(s)) if s is not None else None
    if b is None or re.sub(r"\s", "", u.text(s)) != f"{q.spelling}.clear()" or not _within(c, b): return False
    p = u.parent.get(nid(c))
    while nid(p) != nid(b):
        if p.kind in LOOPS: return False
        p = u.parent.get(nid(p))
    return not any(y.kind in (K.RETURN_STMT, K.BREAK_STMT, K.CONTINUE_STMT, K.GOTO_STMT) and c.extent.end.offset < y.extent.start.offset < x.extent.start.offset for y, _ in _walk(f))


def _one(u, f, path):
    """The edits for the recursive function f, or None."""
    src = u.src; body = _body(f); ps = list(f.get_arguments()); pname = {q.hash: q.spelling for q in ps}
    cs = [c for c, _ in _walk(f) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash]
    if not cs or any(x.kind == K.LAMBDA_EXPR for x, _ in _walk(f)) or any(not q.spelling for q in ps): return None
    refs = {q.hash for q in ps if q.type.kind == TK.LVALUEREFERENCE and not q.type.get_pointee().is_const_qualified()}
    regs = []                                                                          # its own buffers that are open at a recursive call
    for d, _ in _walk(f):
        if d.kind != K.VAR_DECL or "topstack::GrowBuf<" not in d.type.get_canonical().spelling or d.type.kind in REFS: continue
        h = _holder(u, d)
        if h is None: return None
        if not any(_within(c, h) and d.extent.start.offset < c.extent.start.offset for c in cs): continue
        el = _element(d.type, path)
        if el is None or _kids(u.parent[nid(d)])[1:] or not re.fullmatch(r"topstack::GrowBuf<[^()={}]*>\s+" + d.spelling, u.text(d)) or _lent(u, d): return None
        regs.append((d, el))
    names = [d.spelling for d, _ in regs]
    if len(set(names)) != len(names) or set(names) & set(pname.values()) or any(x.kind == K.VAR_DECL and x.spelling in names and x.hash not in {d.hash for d, _ in regs} for x, _ in _walk(f)): return None
    keeps, ed = {}, []
    def keep(el):
        if el[0] not in keeps: keeps[el[0]] = fresh(src, "keep")
        return keeps[el[0]]
    for c in cs:
        if f.kind == K.CXX_METHOD and (not _kids(c) or _kids(_kids(c)[0]) and _inner(_kids(_kids(c)[0])[0]).kind != K.CXX_THIS_EXPR): return None                  # on another object
        a = list(c.get_arguments()); other = []; values = []
        if len(a) != len(ps): return None
        for q, e in zip(ps, a):
            if q.type.kind != TK.LVALUEREFERENCE: values.append((q, e)); continue
            e = _inner(e); t = q.type.get_pointee(); r = e.referenced if e.kind == K.DECL_REF_EXPR else None
            if r is not None and r.hash == q.hash: continue
            el = _element(t, path)
            if t.is_const_qualified() or r is None or el is None and t.get_canonical().kind not in NUMBERS or _lent(u, r) or _lent(u, q): return None
            if r.kind == K.PARM_DECL and r.hash not in refs or r.kind == K.VAR_DECL and (r.type.kind in REFS or u.fn(r) is None or u.fn(r).hash != f.hash or r.storage_class == cl.StorageClass.STATIC) or r.kind not in (K.PARM_DECL, K.VAR_DECL): return None
            other.append((q, e, r, el))
        given = {o[2].hash for o in other}; mine = {o[0].hash for o in other}
        # one variable stands for one parameter; a parameter that stands for another is itself given something else, and the other one is only read
        if len(given) != len(other) or any(o[2].kind == K.PARM_DECL and (o[2].hash not in mine or _changes(u, f, o[0])) for o in other): return None
        st = u.parent.get(nid(c)); top = c
        while st is not None and (st.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.VAR_DECL, K.DECL_STMT) or st.kind == K.BINARY_OPERATOR and u.op(st) == "=" and _inner(_kids(st)[0]).kind == K.DECL_REF_EXPR): top, st = st, u.parent.get(nid(st))
        back = None
        if st is not None and st.kind == K.RETURN_STMT and f.result_type.get_canonical().kind in NUMBERS: top, st = st, u.parent.get(nid(st)); back = fresh(src, "result")
        if st is None or st.kind != K.COMPOUND_STMT or top.kind == K.DECL_STMT and (len(_kids(top)) != 1 or _kids(top)[0].type.kind in REFS): return None
        if top.kind == K.BINARY_OPERATOR and (r := _inner(_kids(top)[0]).referenced) is not None and r.hash in given | mine: return None
        s, z = _whole(u, top); nl = "\n" + _indent_at(src, s); pre = post = ""; busy = given | mine | {d.hash for d, _ in regs}
        for q, e in values:                                                            # a value that reads one of them is worked out before they change
            if not any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in busy for x, _ in _walk(e)): continue
            if q.type.get_canonical().kind not in NUMBERS or not no_effects(e): return None
            v = fresh(src, "given"); pre += f"{re.sub(r'^const ', '', q.type.spelling)} {v} = {u.text(e)};{nl}"; ed.append((e.extent.start.offset, e.extent.end.offset, v))
        own, span, saved = {}, {}, []
        taken = {r.hash for q, _, r, _ in other if _changes(u, f, q)}                  # these get a new value from the call
        for q, e, r, el in other:
            if el is None: own[q.hash] = v = fresh(src, "own"); pre += f"{q.type.get_pointee().spelling} {v} = {q.spelling};{nl}"
            elif q.hash in given or not _dead(u, f, q, c): saved.append((q, el))
        saved += [(d, el) for d, el in regs if _within(c, _holder(u, d)) and d.extent.start.offset < c.extent.start.offset and d.hash not in taken and _needed(u, f, d, top)]
        for d, el in saved:
            k, m = keep(el), fresh(src, "at"); span[d.hash] = m
            pre += f"std::size_t {m} = {k}.size();{nl}" + _add(src, k, d.spelling, el, nl)            # (unsigned: nobody has to show that it is not negative)
        for q, e, r, el in other:
            if el is None: pre += f"{q.spelling} = {own.get(r.hash, r.spelling)};{nl}"
            elif r.hash in mine:                                                       # another parameter: as it was, from `keep`
                i, k, at = fresh(src, "i"), keep(el), span[r.hash]; later = [span[d.hash] for d, l in saved if l[0] == el[0]]; end = later[later.index(at) + 1] if at != later[-1] else f"{k}.size()"
                pre += f"{q.spelling}.clear();{nl}for (std::size_t {i} = {at}; {i} < {end}; ++{i}) {{{nl}    {_push(q.spelling, k, i, el)}{nl}}}{nl}"
            else: pre += f"{q.spelling}.clear();{nl}" + _add(src, q.spelling, r.spelling, el, nl)
            ed.append((e.extent.start.offset, e.extent.end.offset, q.spelling))
        for q, e, r, el in other:
            if r.hash in taken: post += f"{r.spelling} = {q.spelling};{nl}" if el is None else f"{r.spelling}.clear();{nl}" + _add(src, r.spelling, q.spelling, el, nl)
        for q, e, r, el in other:
            if el is None: post += f"{q.spelling} = {own[q.hash]};{nl}"
        for d, el in reversed(saved):
            i, k, m = fresh(src, "i"), keep(el), span[d.hash]
            post += f"{d.spelling}.clear();{nl}for (std::size_t {i} = {m}; {i} < {k}.size(); ++{i}) {{{nl}    {_push(d.spelling, k, i, el)}{nl}}}{nl}{k}.truncate({m});{nl}"
        if back:
            e = _kids(top)[0]; ed.append((s, e.extent.start.offset, f"{f.result_type.spelling} {back} = ")); post += f"return {back};{nl}"
        ed += [(s, s, pre), (z, z, (nl + post).rstrip())]
    if not any(t for _, _, t in ed): return None
    if not regs and not keeps: return ed                                               # numbers only: the function stays as it is
    a, b = f.extent.start.offset, f.extent.end.offset; o = body.extent.start.offset; w = len(f.spelling); new = fresh(src, f.spelling)
    more = [f"topstack::GrowBuf<{el[0]}>& {d.spelling}" for d, el in regs] + [f"topstack::GrowBuf<{T}>& {k}" for T, k in keeps.items()]
    extra = [d.spelling for d, _ in regs] + list(keeps.values()); last = src.rfind(b")", a, o); sep = ", " if ps else ""
    head = src[a:o].decode(errors="replace").rstrip()
    for d, el in regs: ed.append((*_whole(u, u.parent[nid(d)]), f"{d.spelling}.clear();"))
    for c in cs:
        x = next((y for y, _ in _walk(c) if y.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and y.spelling == f.spelling), None); e = c.extent.end.offset - 1
        if x is None or src[e:e + 1] != b")" or src[(p := x.extent.end.offset - w):p + w] != f.spelling.encode(): return None
        ed += [(p, p + w, new), (e, e, sep + ", ".join(extra))]
    if src[f.location.offset:f.location.offset + w] != f.spelling.encode() or any("=" in u.text(q) for q in ps): return None
    ed += [(f.location.offset, f.location.offset + w, new), (last, last, sep + ", ".join(more))]
    nl = "\n" + _indent_at(src, a); made = "".join(f"{nl}    topstack::GrowBuf<{el[0]}> {d.spelling};" for d, el in regs) + "".join(f"{nl}    topstack::GrowBuf<{T}> {k};" for T, k in keeps.items())
    call = f"{new}({', '.join([q.spelling for q in ps] + extra)});"; void = f.result_type.get_canonical().kind == TK.VOID; r = fresh(src, "result")
    ed.append((b, b, f"{nl}{head} {{{made}{nl}    " + (call if void else f"{f.result_type.spelling} {r} = {call}{nl}    return {r};") + f"{nl}}}"))
    return ed


def recursive_buffers(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f in u.fns:
            if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling in skip or f.kind == K.CXX_METHOD and (f.is_virtual_method() or f.lexical_parent.hash != f.semantic_parent.hash) or f.spelling.startswith("operator"): continue
            skip.add(f.spelling); hit = _one(u, f, path)
            if hit: break
        if not hit: return n
        _apply(path, u.src, in_order(hit))
        if refused(path, u.src, flags, "recursive_buffers"): continue
        n += 1
    return n


_FIRST = {TK.BOOL: " = false", TK.CHAR_S: " = '\\0'", TK.DOUBLE: " = 0.0", TK.FLOAT: " = 0.0f", TK.POINTER: " = nullptr", TK.RECORD: ""}


def split_locals(path, flags):
    """A plain struct that a recursive function keeps while it calls itself, `Unit u = unit(n);`, and only uses by field: a variable for each field that is used. The struct itself
    ends before the call: `long u_size = 0; if (true) { Unit u = unit(n); u_size = u.size; }`."""
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f in u.fns:
            cs = [c for c, _ in _walk(f) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash]
            for v, p in _walk(f) if cs else ():
                if v.kind != K.VAR_DECL or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or v.storage_class == cl.StorageClass.STATIC or (f.spelling, v.spelling) in skip: continue
                t = v.type.get_canonical(); d = t.get_declaration(); b = _holder(u, v)
                if t.kind != TK.RECORD or not _mine(d, path) or b is None or b.kind != K.COMPOUND_STMT or not any(_within(c, b) and c.extent.start.offset > v.extent.end.offset for c in cs): continue
                skip.add((f.spelling, v.spelling)); fs = {k.spelling: k for k in _kids(d) if k.kind == K.FIELD_DECL}
                if any(k.kind in (*FUNC, K.CXX_BASE_SPECIFIER) for k in _kids(d)) or any(k.type.get_canonical().kind not in (*NUMBERS, TK.POINTER) and k.type.get_canonical().spelling != "topstack::Str" for k in fs.values()): continue
                ed = []; used = []
                for x, q in _walk(f):
                    if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
                    q = u.up(x)
                    if q is None or q.kind != K.MEMBER_REF_EXPR or q.spelling not in fs or not re.fullmatch(v.spelling + r"\s*\.\s*\w+", u.text(q)): ed = None; break
                    if q.spelling not in used: used.append(q.spelling)
                    ed.append((q.extent.start.offset, q.extent.end.offset, f"{v.spelling}_{q.spelling}"))
                if not ed or any(re.search(rb"\b%s_%s\b" % (v.spelling.encode(), g.encode()), u.src) for g in used): continue
                s, e = _whole(u, p); nl = "\n" + _indent_at(u.src, s); T = lambda g: re.sub(r"^const ", "", fs[g].type.get_canonical().spelling if fs[g].type.get_canonical().kind != TK.POINTER else fs[g].type.spelling)
                ed += [(s, s, "".join(f"{T(g)} {v.spelling}_{g}{_FIRST.get(fs[g].type.get_canonical().kind, ' = 0')};{nl}" for g in used) + f"if (true) {{{nl}    "), (e, e, "".join(f"{nl}    {v.spelling}_{g} = {v.spelling}.{g};" for g in used) + f"{nl}}}")]
                hit = ed; break
            if hit: break
        if hit is None: return n
        _apply(path, u.src, in_order(hit))
        if refused(path, u.src, flags, "split_locals"): continue
        n += 1
    return n


def object_pointers(path, flags, names):
    """`void walk(Queue& q, Node* n)` that calls itself, with a plain struct Queue: the checked code hands a recursive function no object. The one Queue, a local of the root, is made
    by heap_new, which the root's Scope frees, and every function that took a `Queue&` takes the pointer."""
    from certify_rewrites import _field_default, ROOT
    u = Unit(path, flags); src = u.src
    if u.errs: return 0
    S = None
    for f in u.fns:
        for q in f.get_arguments():
            t = q.type.get_canonical()
            if q.spelling in names and t.kind == TK.LVALUEREFERENCE and t.get_pointee().get_canonical().kind == TK.RECORD and _mine(t.get_pointee().get_canonical().get_declaration(), path) and \
                    any(c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash for c, _ in _walk(f)): S = S or t.get_pointee().get_canonical().get_declaration()
    if S is None: return 0
    fs = [k for k in _kids(S) if k.kind == K.FIELD_DECL]
    if any(k.kind in (*FUNC, K.CXX_BASE_SPECIFIER) for k in _kids(S)) or any(k.type.get_canonical().kind not in (*NUMBERS, TK.POINTER) and k.type.get_canonical().spelling != "topstack::Str" for k in fs): return 0
    T = S.spelling; of = lambda t: t.get_canonical().get_declaration().hash == S.hash
    ps = {q.hash: (f, q) for f in u.fns for q in f.get_arguments() if q.type.kind == TK.LVALUEREFERENCE and of(q.type.get_pointee())}; ed = []; vs = {}; used = set()
    for c, _ in _walk(u.tu.cursor):                                        # what the calls give these parameters
        if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.canonical.hash not in u.defs: continue
        for q, e in zip(u.defs[c.referenced.canonical.hash].get_arguments(), c.get_arguments()):
            if q.hash not in ps: continue
            r = _inner(e).referenced if _inner(e).kind == K.DECL_REF_EXPR else None
            if r is None or r.hash not in ps and (r.kind != K.VAR_DECL or r.type.kind in REFS or u.fn(r) is None or u.fn(r).spelling != ROOT): return 0
            if r.hash not in ps: vs[r.hash] = r
    for x, _ in _walk(u.tu.cursor):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash not in ps and x.referenced.hash not in vs: continue
        p = u.up(x); m = re.compile(rb"\s*\.\s*").match(src, x.extent.end.offset)
        if p is not None and p.kind == K.MEMBER_REF_EXPR and m: ed.append((x.extent.end.offset, m.end(), "->")); used.add(x.referenced.hash); continue
        g = u.defs.get(p.referenced.canonical.hash) if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None else None
        k = next((i for i, a in enumerate(p.get_arguments()) if a.extent.start.offset == x.extent.start.offset), None) if g is not None else None
        if k is None or k >= len(list(g.get_arguments())) or list(g.get_arguments())[k].hash not in ps: return 0
    for h, v in vs.items():
        st = u.parent.get(nid(v)); b = _holder(u, v); i = next((k for k in _kids(v) if k.kind == K.INIT_LIST_EXPR), None)
        if b is None or u.parent.get(nid(b)) is None or u.parent[nid(b)].kind not in FUNC or len(_kids(st)) != 1 or b"topstack::Scope" not in src[b.extent.start.offset:v.extent.start.offset] or not re.fullmatch(rf"{T}\s+{v.spelling}\s*(=?\s*\{{[^{{}}]*\}})?", u.text(v)): return 0
        vals = [u.text(k) for k in _kids(i)] if i is not None else []
        if len(vals) > len(fs) or any(re.search(r"\.\s*\w+\s*=", x) for x in vals): return 0
        vals += [_field_default(k, src) for k in fs[len(vals):]]
        ed.append((*_whole(u, st), f"{T}* {v.spelling} = topstack::heap_new<{T}>({T}{{{', '.join(vals)}}});"))
    for d, _ in _walk(u.tu.cursor):
        if d.kind not in FUNC or not _mine(d, path): continue
        for q in d.get_arguments():
            if q.type.kind != TK.LVALUEREFERENCE or not of(q.type.get_pointee()): continue
            m = re.fullmatch(rf"(?:const\s+)?{T}\s*(?:const\s*)?&\s*(\w*)", u.text(q))
            if not m: return 0
            ed.append((q.extent.start.offset, q.extent.end.offset, f"{T}* {m[1]}".rstrip()))
    for h, (f, q) in ps.items():
        if h in used: o = _body(f).extent.start.offset + 1; ed.append((o, o, f"\n    if ({q.spelling} == nullptr) {{ std::abort(); }}"))
    for h in ("heap_pool", "stack"):
        if f"<topstack/{h}.hpp>".encode() not in src: ed.append((0, 0, f"#include <topstack/{h}.hpp>\n"))
    _apply(path, src, in_order(ed))
    return 0 if refused(path, src, flags, "object_pointers") else len(ps)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    i = sys.argv.index("--"); print(recursive_buffers(Path(sys.argv[1]), sys.argv[i + 1:]))

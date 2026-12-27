"""V95: a pointer that several functions change together lives in a small node of its own.

  pointer_cells  a `Node*& left` or `Node** left` that is handed on (in a recursive function, or beside other results) becomes `topstack_cell_Node* left`, and the
                 pointer is `left->p`. The caller puts its variable in before the call and takes it out after it. ref_ptr_params and ptr_ptr_params go first: they
                 need no node, but take only one such parameter of a function that returns nothing.
  global_cell    the struct of the program's global pointers (globals_struct) is a node too when a recursive function takes it: such a function takes no objects.

The verifier follows pointers in nodes through any calls, and takes no reference to a pointer. The order of reads and writes stays, except that the caller's own
variable changes only after the call: so nothing else may read it meanwhile (_lonely)."""
import re

import clang.cindex as cl
from certify_rewrites import _parse, _walk, _kids, _txt, _strip, _apply, _mine, _body, _indent_at, _semi_end, _fns, _member_fns, _in_lambda, ROOT, GSTRUCT, GVAR

K, TK = cl.CursorKind, cl.TypeKind
JOBS = (K.FUNCTION_DECL, K.CXX_METHOD)


def _node(t):
    """The struct a `T*&` or a `T**` leads to, else None."""
    c = t.get_canonical()
    if c.kind == TK.LVALUEREFERENCE: p, ref = c.get_pointee(), True
    elif c.kind == TK.POINTER: p, ref = c.get_pointee(), False
    else: return None
    if p.kind != TK.POINTER or p.is_const_qualified(): return None
    r = p.get_pointee()
    if r.is_const_qualified() or r.get_canonical().kind != TK.RECORD: return None
    return (r.get_canonical().spelling, ref)


def _ref(x):
    x = _strip(x)
    return x.referenced if x.kind == K.DECL_REF_EXPR else None


def _addr(x):
    """`&v` -> v"""
    x = _strip(x)
    if x.kind == K.UNARY_OPERATOR and [t.spelling for t in x.get_tokens()][:1] == ["&"]: return _strip(_kids(x)[0])
    return None


def _up(root):
    out = {}
    for x, p in _walk(root):
        if p is not None: out[x.hash] = p
    return out


def _stmt(x, up):
    """The statement of a block that holds x, and what stands between: None where the call may run twice, later or not at all."""
    c = x
    while c.hash in up:
        p = up[c.hash]
        if p.kind == K.COMPOUND_STMT: return c
        if p.kind == K.IF_STMT:
            if _kids(p)[0].hash != c.hash: return None
        elif p.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.SWITCH_STMT, K.CASE_STMT, K.DEFAULT_STMT, K.CXX_FOR_RANGE_STMT, K.LAMBDA_EXPR, K.CONDITIONAL_OPERATOR, K.CXX_TRY_STMT, K.LABEL_STMT): return None
        elif p.kind == K.BINARY_OPERATOR and any(t in ("&&", "||", ",") for t in [p.spelling] + [t.spelling for t in p.get_tokens()]): return None
        c = p
    return None


def _in_loop(x, up):
    while x.hash in up:
        x = up[x.hash]
        if x.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT): return True
    return False


def recursive_cells(path, flags):
    """The functions the simpler rules make worse: a recursive one that gives a result back too, or changes two pointers."""
    return pointer_cells(path, flags, True)


def _read_later(g, v, s, up):
    """Is v used after the statement s, or again in a loop around it?"""
    if any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == v.hash and y.extent.start.offset >= s.extent.end.offset for y, _ in _walk(g)): return True
    if s.kind == K.IF_STMT and any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == v.hash for k in _kids(s)[1:] for y, _ in _walk(k)): return True
    x = s
    while x.hash in up:
        x = up[x.hash]
        if x.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT) and v.extent.start.offset < x.extent.start.offset: return True
    return False


def _reach(fns):
    """The functions each one may call, also through others."""
    to = {f.canonical.hash: {x.referenced.canonical.hash for x, _ in _walk(f) if x.kind == K.CALL_EXPR and x.referenced is not None} for f in fns}
    while True:
        new = {h: c | {z for y in c for z in to.get(y, ())} for h, c in to.items()}
        if new == to: return to
        to = new


def pointer_cells(path, flags, early=False):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fns = _fns(tu, path) + _member_fns(tu, path)
    jobs = {f.canonical.hash: f for f in fns if f.kind in JOBS and f.spelling not in ("main", ROOT) and not f.spelling.startswith("operator")}
    want = {}                                                                              # parameter -> (function, place, struct, is a reference)
    for h, f in jobs.items():
        if f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
        for k, q in enumerate(f.get_arguments()):
            n = _node(q.type)
            if n and re.fullmatch(r"[\w:]+", n[0]) and q.spelling: want[q.hash] = (f, k, *n)
    if early:
        to = _reach(fns)
        want = {q: w for q, w in want.items() if w[0].canonical.hash in to[w[0].canonical.hash] and (w[0].result_type.kind != TK.VOID or sum(1 for v in want.values() if v[0].hash == w[0].hash) > 1)}
    if not want: return 0
    ups = {f.hash: _up(f) for f in fns}
    calls, uses = {}, {}
    for f in fns:
        for x, _ in _walk(f):
            r = x.referenced
            if r is None or r.kind not in JOBS: continue
            if x.kind == K.CALL_EXPR: calls.setdefault(r.canonical.hash, []).append((f, x))
            elif x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): uses[r.canonical.hash] = uses.get(r.canonical.hash, 0) + 1
    outside = {x.referenced.canonical.hash for c in tu.cursor.get_children() if _mine(c, path) and c.kind == K.VAR_DECL for x, _ in _walk(c) if x.referenced is not None and x.referenced.kind in JOBS}

    def given(a, ref):
        """What a call hands to such a parameter: ('on', parameter) or ('var', declaration)."""
        v = _strip(a) if ref else _addr(a)
        if v is None:                                                                      # a `T**` handed on as it is
            r = _ref(a); return ("on", r) if r is not None and r.hash in want and not want[r.hash][3] else None
        if v.kind == K.UNARY_OPERATOR and [t.spelling for t in v.get_tokens()][:1] == ["*"]: r = _ref(_kids(v)[0]); return ("on", r) if r is not None and r.hash in want and not want[r.hash][3] else None
        r = _ref(v)
        if r is None: return None
        if r.hash in want: return ("on", r) if want[r.hash][3] else None
        if r.kind not in (K.VAR_DECL, K.PARM_DECL) or r.type.get_canonical().kind != TK.POINTER or r.semantic_parent.kind == K.TRANSLATION_UNIT or r.storage_class == cl.StorageClass.STATIC: return None
        return ("var", r)

    def derefs(f, q):
        """Every use of a `T** q` as `*q`; None when it is used in another way than that and being handed on."""
        out, on = {}, {a.hash for h, l in calls.items() for g, x in l if g.hash == f.hash for k, a0 in enumerate(x.get_arguments()) for a in (_strip(a0),)
                       if h in jobs and any(w[0].canonical.hash == h and w[1] == k for w in want.values())}
        up = ups[f.hash]
        for x, p in _walk(_body(f)):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != q: continue
            y = p
            while y is not None and y.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): y = up.get(y.hash)
            if y is not None and y.kind == K.UNARY_OPERATOR and [t.spelling for t in y.get_tokens()][:1] == ["*"]: out[x.extent.start.offset] = y
            elif x.hash not in on: return None
        return out

    def fine(q):
        f, k, n, ref = want[q]; h = f.canonical.hash; cs = calls.get(h, [])
        if not cs or h in outside or uses.get(h, 0) > len(cs): return False
        if any(_in_lambda(x) for x, _ in _walk(_body(f)) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == q): return False
        if not ref and derefs(f, q) is None: return False
        for g, x in cs:
            a = list(x.get_arguments())
            if len(a) != len(list(f.get_arguments())): return False
            w = given(a[k], ref)
            if w is None: return False
            if w[0] == "on": continue
            s = _stmt(x, ups[g.hash])
            if s is None or s.kind == K.DECL_STMT and len(_kids(s)) != 1: return False
            if not _lonely(g, w[1], x, s): return False
        return True

    def _lonely(g, v, x, s):
        """Nothing but the call can see v while it runs: no reference to it, no address of it, no other part of the statement."""
        here = 0
        for y, p in _walk(g):
            if y.kind == K.VAR_DECL and y.type.kind == TK.LVALUEREFERENCE and any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash == v.hash for z, _ in _walk(y)): return False
            if y.kind == K.LAMBDA_EXPR and any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash == v.hash for z, _ in _walk(y)): return False
        body = _kids(s)[0] if s.kind == K.IF_STMT else s
        for y, _ in _walk(body):
            if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == v.hash:
                if not x.extent.start.offset <= y.extent.start.offset < x.extent.end.offset: return False       # `f(p) + p->v`, `p = f(p)`
        return sum(1 for a in x.get_arguments() for r in (_ref(a) if _addr(a) is None else _ref(_addr(a)),) if r is not None and r.hash == v.hash
                   and (_addr(a) is not None or _takes_ref(x, a))) <= 1

    def _takes_ref(x, a):
        q = list(x.referenced.get_arguments()); i = [b.hash for b in x.get_arguments()].index(a.hash)
        return i < len(q) and q[i].type.kind == TK.LVALUEREFERENCE

    while True:
        bad = [q for q in want if not fine(q)]
        if not bad: break
        for q in bad: del want[q]
        if not want: return 0
    names = {n: "topstack_cell_" + re.sub(r"\W+", "_", n) for _, _, n, _ in want.values()}
    if any(sum(1 for x in names.values() if x == v) > 1 for v in names.values()): return 0
    edits, nr, base = [], 0, len(re.findall(rb'\* topstack_c\d+ = ', src))
    for q, (f, k, n, ref) in want.items():
        d = list(f.get_arguments())[k]
        for c, _ in _walk(tu.cursor):                                                       # the definition and what declares it
            if c.kind in JOBS and _mine(c, path) and c.canonical.hash == f.canonical.hash:
                p = list(c.get_arguments())[k]; edits.append((p.extent.start.offset, p.extent.end.offset, f"{names[n]}* {p.spelling}"))
        b = _body(f); at = b.extent.start.offset + 1; ind = _indent_at(src, b.extent.start.offset) + "    "
        edits.append((at, at, f"\n{ind}if ({d.spelling} == nullptr) {{ std::abort(); }}"))
        ds = None if ref else derefs(f, q)
        handed = set()
        for h, l in calls.items():
            for g, x in l:
                if g.hash != f.hash or h not in jobs: continue
                for i, a in enumerate(x.get_arguments()):
                    if any(w[0].canonical.hash == h and w[1] == i for w in want.values()):
                        w = given(a, any(z[0].canonical.hash == h and z[1] == i and z[3] for z in want.values()))
                        if w and w[0] == "on" and w[1].hash == q: handed.add(a.extent.start.offset); edits.append((a.extent.start.offset, a.extent.end.offset, d.spelling))
        for x, _ in _walk(b):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != q: continue
            o = x.extent.start.offset
            if ref:
                if o not in handed: edits.append((o, x.extent.end.offset, f"{d.spelling}->p"))
            elif o in ds:
                y = ds[o]
                if not any(e[0] <= y.extent.start.offset < e[1] for e in edits if e[2] == d.spelling and e[0] in handed):
                    edits.append((y.extent.start.offset, y.extent.end.offset, f"{d.spelling}->p"))
    put = {}                                                                               # statement -> (lines before, lines after)
    for h, l in calls.items():
        for g, x in l:
            for q, (f, k, n, ref) in want.items():
                if f.canonical.hash != h: continue
                a = list(x.get_arguments())[k]; w = given(a, ref)
                if w[0] != "var": continue
                s = _stmt(x, ups[g.hash]); nr += 1; t, v = f"topstack_c{base + nr}", w[1].spelling
                b = put.setdefault(s.extent.start.offset, (s, [], [], ups[g.hash]))
                b[1].append(f"{names[n]}* {t} = topstack::heap_new<{names[n]}>({names[n]}{{{v}}});"); 
                if _read_later(g, w[1], s, ups[g.hash]): b[2].append(f"{v} = {t}->p;")
                if _in_loop(s, ups[g.hash]): b[2].append(f"topstack::heap_delete({t});")
                edits.append((a.extent.start.offset, a.extent.end.offset, t))
    for o, (s, before, after, up) in put.items():
        ind = _indent_at(src, o); pre = "".join(f"{b}\n{ind}" for b in before); post = "".join(f"\n{ind}{b}" for b in after)
        if s.kind == K.RETURN_STMT:
            f = next(f for f in fns if f.extent.start.offset <= o < f.extent.end.offset); e = _kids(s)
            if not e: return 0
            t = f.result_type.spelling
            edits += [(o, e[0].extent.start.offset, pre + f"{t} topstack_cr{o} = "), (_semi_end(src, s.extent.end.offset),) * 2 + (f"{post}\n{ind}return topstack_cr{o};",)]
        elif s.kind == K.IF_STMT:
            c = _kids(s)[0]
            edits += [(o, o, pre + f"bool topstack_cr{o} = "), (o, c.extent.start.offset, ""), (c.extent.end.offset, c.extent.end.offset, f";{post}\n{ind}if (topstack_cr{o}"),]
        else: edits += [(o, o, pre), (_semi_end(src, s.extent.end.offset),) * 2 + (post,)]
    for n, c in names.items():
        r = next((x for x, _ in _walk(tu.cursor) if x.kind in (K.STRUCT_DECL, K.CLASS_DECL) and x.is_definition() and _mine(x, path) and x.type.get_canonical().spelling == n), None)
        first = min((c_.extent.start.offset for f, _, m, _ in want.values() if m == n for c_, _ in _walk(tu.cursor) if c_.kind in JOBS and _mine(c_, path) and c_.canonical.hash == f.canonical.hash))
        if r is None or r.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): return 0
        top = _semi_end(src, r.extent.end.offset); decl = f"\nstruct {c} {{ {r.spelling}* p = nullptr; }};"
        if first < top:                                                                    # the class's own methods take it, or a declaration before it
            top = r.extent.start.offset; decl = f"{'class' if r.kind == K.CLASS_DECL else 'struct'} {r.spelling};\nstruct {c} {{ {r.spelling}* p = nullptr; }};\n"
            if first < top: return 0
        if not any(x.spelling == c for x in tu.cursor.get_children()): edits.append((top, top, decl))
    if b"#include <cstdlib>" not in src: edits.append((0, 0, "#include <cstdlib>\n"))
    edits = list(dict.fromkeys(edits)); _apply(path, src, edits)
    path.write_bytes(re.sub(rb"\((\w+->p)\)->", rb"\1->", path.read_bytes()))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(want)


def global_cell(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    g = next((c for c in tu.cursor.get_children() if c.kind == K.STRUCT_DECL and c.spelling == GSTRUCT), None)
    if g is None: return 0
    if any(f.type.get_canonical().kind != TK.POINTER for f in g.get_children() if f.kind == K.FIELD_DECL): return 0
    fns = _fns(tu, path) + _member_fns(tu, path)
    takes = [f for f in fns if any(q.type.get_pointee().get_canonical().spelling == GSTRUCT for q in f.get_arguments() if q.type.kind == TK.LVALUEREFERENCE)]
    to = _reach(fns)
    if not any(f.canonical.hash in to[f.canonical.hash] for f in takes): return 0
    text = src.decode("utf-8", "replace")
    if len(re.findall(rf"\b{GSTRUCT} {GVAR};", text)) != 1: return 0
    out = re.sub(rf"\b{GSTRUCT} {GVAR};", f"{GSTRUCT}* {GVAR} = topstack::heap_new<{GSTRUCT}>({GSTRUCT}{{}});", text)
    out = re.sub(rf"\b{GSTRUCT} ?& ?{GVAR}\b", f"{GSTRUCT}* {GVAR}", out); out = re.sub(rf"\b{GVAR}\.", f"{GVAR}->", out)
    b = out.encode(); path.write_bytes(b)
    tu, errs = _parse(path, flags)
    if errs: path.write_bytes(src); return 0
    edits = []
    for f in _fns(tu, path) + _member_fns(tu, path):
        if any(q.spelling == GVAR for q in f.get_arguments()):
            o = _body(f).extent.start.offset + 1; edits.append((o, o, f"\n    if ({GVAR} == nullptr) {{ std::abort(); }}"))
    if b"#include <cstdlib>" not in b: edits.append((0, 0, "#include <cstdlib>\n"))
    _apply(path, b, edits); return 1

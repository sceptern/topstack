"""V70: small forms of ordinary C++ that stopped a file on their own.

  ref_field_args   `insert(T*& p, ...)` called as `insert(q->left, ...)`: the function returns the
                   pointer instead, `q->left = insert(q->left, ...)`
  cmp_loops        `while (a->next != b->next)`: the fields are read into pointers at the top of
                   the loop, then compared
  abs_values       std::abs of an integer becomes `if (t < 0) { t = -t; }` on a variable
  choice_stmts     `c ? cout << "x" : cout << "y";` becomes an if
  null_arguments   a nullptr handed to a call inside an expression gets a variable
  plain_deletes    `heap_delete((p))` loses the extra parentheses
  overloads        overloaded functions get names of their own (the other passes go by name)
  ptr_ptr_params   `void f(T** p)` called as `f(&v)` becomes `void f(T*& p)` called as `f(v)`
  rec_ptr_params   a recursive function that sets its pointer parameter again sets a copy
  pointer_tests    a bool function of pointers that loops or recurses is called on its own, not
                   inside a test
"""
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, ROOT, _parse, _fns, _bodies, _walk, _kids, _strip, _txt, _apply, _semi_end, _indent_at, _body, _mine, _tmp, _stmt_lists, _in_lambda, _member_fns, _conditional_part, _has_block

TK = cl.TypeKind
LOOPS = (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT)


def _ty(t): return t.spelling.replace("(anonymous namespace)::", "")


def _op(x):
    ks = _kids(x)
    return ([t.spelling for t in x.get_tokens()][len(list(ks[0].get_tokens())):] or [""])[0] if x.kind == K.BINARY_OPERATOR and len(ks) == 2 else ""


def _conj(e):
    s = _strip(e)
    if _op(s) == "&&": return [z for k in _kids(s) for z in _conj(k)]
    return [s]


# ---------------------------------------------------------------- ref_field_args
def _set_last(f, q):
    """Every plain assignment to q in f is the last thing f does with memory: what follows it, up
    to the end of f, reads no field and calls nothing. So nobody can tell that the caller's
    pointer changes at the return and not at the assignment."""
    body = _body(f); parent = {}
    for x, p in _walk(body): parent[x.hash] = p
    touches = lambda n: any(y.kind in (K.MEMBER_REF_EXPR, K.CALL_EXPR, K.ARRAY_SUBSCRIPT_EXPR) for y, _ in _walk(n))
    for x, _ in _walk(body):
        if _op(x) != "=": continue
        l = _strip(_kids(x)[0])
        if l.kind != K.DECL_REF_EXPR or l.referenced is None or l.referenced.hash != q.hash: continue
        n = x
        while n is not None and n.hash != body.hash:
            p = parent.get(n.hash) or body
            if p.kind in LOOPS or p.kind == K.LAMBDA_EXPR: return False
            if p.kind == K.COMPOUND_STMT:
                after = [s for s in _kids(p) if s.extent.start.offset > n.extent.start.offset]
                stop = next((i for i, s in enumerate(after) if s.kind == K.RETURN_STMT), None)
                if any(touches(s) for s in (after if stop is None else after[:stop + 1])): return False
                if stop is not None: break
            n = p
    return True


def _with_outs(src, st, blk, outs, ps):
    """`p = e; done = true; return;` as `done = true; return e;`: what follows p's assignment and sets a number the caller reads."""
    e = _txt(src, _kids(st)[1]); keep = ""
    for s in _kids(blk):
        if s.extent.start.offset <= st.extent.start.offset or s.kind == K.RETURN_STMT: continue
        if any(re.search(rf"\b{re.escape(o)}\b", _txt(src, s)) for o in outs): keep += _txt(src, s).rstrip(";") + "; "
    if keep and any(re.search(rf"\b{re.escape(o)}\b", e) for o in outs): keep = f"{_ty(ps[0].type)}; "          # (does not compile: the pass is undone)
    return f"{keep}return {e};"


def ref_field_args(path, flags):
    """`void f(T*& p, ...)` whose calls hand it a variable or a field `q->g`: as ref_ptr_params, and
    `f(q->g, x);` becomes `q->g = f(q->g, x);`. Only when p is the function's only way to memory (no
    other pointer or reference parameter, no global) and p is assigned last (_set_last)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fns = _fns(tu, path)
    for h in fns:
        if h.spelling in ("main", ROOT) or h.result_type.kind != TK.VOID: continue
        ps = list(h.get_arguments())
        refs = [i for i, q in enumerate(ps) if q.type.kind == TK.LVALUEREFERENCE and q.type.get_pointee().get_canonical().kind == TK.POINTER]
        outs = [i for i, q in enumerate(ps) if q.type.kind == TK.LVALUEREFERENCE and q.type.get_canonical().get_pointee().kind in (TK.BOOL, TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.CHAR_S, TK.FLOAT, TK.DOUBLE)]
        if len(refs) != 1 or any(i != refs[0] and i not in outs and q.type.get_canonical().kind in (TK.POINTER, TK.LVALUEREFERENCE, TK.RVALUEREFERENCE)
                                 for i, q in enumerate(ps)): continue
        k = refs[0]; q = ps[k]; body = _body(h)
        if any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.kind == K.VAR_DECL and y.referenced.semantic_parent is not None
               and y.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) and _mine(y.referenced, path) for y, _ in _walk(body)): continue
        if not _set_last(h, q): continue
        sites, ok, field = [], True, False
        uses = sum(1 for y, _ in _walk(tu.cursor) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.canonical.hash == h.canonical.hash)
        for f in fns + _member_fns(tu, path):
            for x, par in _walk(f):
                if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical.hash != h.canonical.hash: continue
                a = _strip(list(x.get_arguments())[k])
                if par is None or par.kind != K.COMPOUND_STMT: ok = False; break
                if a.kind == K.MEMBER_REF_EXPR:
                    b = _strip(_kids(a)[0]) if _kids(a) else None
                    if b is None or b.kind != K.DECL_REF_EXPR: ok = False; break
                    field = True
                elif a.kind != K.DECL_REF_EXPR or a.referenced is None or a.referenced.semantic_parent is None \
                        or a.referenced.semantic_parent.kind == K.TRANSLATION_UNIT: ok = False; break
                # (V78) a number handed back goes to a variable of the caller, which no node can be
                o = [_strip(z) for i, z in enumerate(x.get_arguments()) if i in outs]
                if any(z.kind != K.DECL_REF_EXPR or z.referenced is None or z.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or z.referenced.semantic_parent is None or z.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) for z in o): ok = False; break
                others = [y for i, z in enumerate(x.get_arguments()) if i != k for y, _ in _walk(z)]
                if any(y.kind in (K.CALL_EXPR, K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) for y in others): ok = False; break
                sites.append((x, _txt(src, a)))
        if not ok or not field or len(sites) != uses: continue              # (used in another way somewhere)
        rt = _ty(q.type.get_pointee()); edits = []
        decls = [c for c, _ in _walk(tu.cursor) if c.kind == K.FUNCTION_DECL and _mine(c, path) and c.canonical.hash == h.canonical.hash]
        for c in decls:
            vt = next((t for t in c.get_tokens() if t.spelling == "void"), None)
            amp = next((t for t in list(c.get_arguments())[k].get_tokens() if t.spelling == "&"), None)
            if vt is None or amp is None or vt.extent.start.offset > c.location.offset: ok = False; break
            edits += [(vt.extent.start.offset, vt.extent.end.offset, rt), (amp.extent.start.offset, amp.extent.end.offset, "")]
        if not ok: continue
        cuts = []                                     # `p = e;` and what follows it in its block: `return e;`
        for blk, _ in _walk(body):
            if blk.kind != K.COMPOUND_STMT: continue
            for st in _kids(blk):
                if _op(st) == "=" and _strip(_kids(st)[0]).kind == K.DECL_REF_EXPR and _strip(_kids(st)[0]).referenced.hash == q.hash:
                    cuts.append((st.extent.start.offset, _semi_end(src, _kids(blk)[-1].extent.end.offset), _with_outs(src, st, blk, [ps[i].spelling for i in outs], ps), blk)); break
        for r, _ in _walk(body):
            if r.kind == K.RETURN_STMT and not _in_lambda(r) and not any(a <= r.extent.start.offset < b for a, b, _, _ in cuts):
                edits.append((r.extent.start.offset, _semi_end(src, r.extent.end.offset), f"return {q.spelling};"))
        edits += [c[:3] for c in cuts]
        if (not _kids(body) or _kids(body)[-1].kind != K.RETURN_STMT) and not any(c[3].hash == body.hash for c in cuts):
            e = body.extent.end.offset - 1; edits.append((e, e, f"    return {q.spelling};\n"))
        edits += [(x.extent.start.offset, x.extent.start.offset, f"{name} = ") for x, name in sites]
        _apply(path, src, edits)
        return 1 + ref_field_args(path, flags)
    return 0


# ---------------------------------------------------------------- cmp_loops, abs_values
def _ptr_field(x):
    s = _strip(x)
    return s if s.kind == K.MEMBER_REF_EXPR and s.type.get_canonical().kind == TK.POINTER and "->" in [t.spelling for t in s.get_tokens()] else None


def _int_abs(x):
    return x.kind == K.CALL_EXPR and x.spelling in ("abs", "labs", "llabs") and x.referenced is not None and x.referenced.location.is_in_system_header \
        and x.type.get_canonical().kind in (TK.INT, TK.LONG, TK.LONGLONG)


def _named(src, cond):
    """The parts of a test the checked code wants in variables, each always evaluated in it: pointer
    fields compared with pointers, and std::abs of integers. None when one is evaluated only sometimes."""
    parent, hits = {}, []
    for x, p in _walk(cond): parent[x.hash] = p
    for x, _ in _walk(cond):
        if _op(x) in ("==", "!=") and all(_strip(s).type.get_canonical().kind == TK.POINTER for s in _kids(x)): hits += [s for s in map(_ptr_field, _kids(x)) if s is not None]
        elif _int_abs(x): hits.append(x)
    if any(_conditional_part(h, cond, parent) for h in hits): return None
    return [h for h in hits if not any(o is not h and o.extent.start.offset <= h.extent.start.offset and h.extent.end.offset <= o.extent.end.offset for o in hits)]


def _reads(src, hits, ind):
    pre, subs = "", []
    for h in sorted(hits, key=lambda h: h.extent.start.offset):
        n = _tmp("c"); ty = _ty(h.type.get_canonical())
        if _int_abs(h): pre += f"{ty} {n} = {_txt(src, list(h.get_arguments())[0])};\n{ind}if ({n} < 0) {{ {n} = -{n}; }}\n{ind}"
        else: pre += f"{ty} {n} = {_txt(src, h)};\n{ind}"
        subs.append((h, n))
    return pre, subs


def _subst(src, e, subs):
    a = e.extent.start.offset; t = src[a:e.extent.end.offset]
    for h, n in sorted(subs, key=lambda s: -s[0].extent.start.offset):
        t = t[:h.extent.start.offset - a] + n.encode() + t[h.extent.end.offset - a:]
    return t.decode()


def cmp_loops(path, flags):
    done = 0
    while done < 50:
        tu, errs = _parse(path, flags)
        if errs: return done
        src = path.read_bytes(); edit = None
        for c, _ in _walk(tu.cursor):
            if c.kind != K.WHILE_STMT or not _mine(c, path) or _kids(c)[-1].kind != K.COMPOUND_STMT or len(_kids(c)) != 2: continue
            cond, body = _kids(c); parts = _conj(cond)
            named = [_named(src, z) for z in parts]
            if any(n is None for n in named) or not any(named): continue
            ind = _indent_at(src, c.extent.start.offset) + "    "; top = ""
            for z, hits in zip(parts, named):
                pre, subs = _reads(src, hits, ind)
                t = _subst(src, z, subs)
                if z.type.get_canonical().kind == TK.POINTER: t = f"({t}) != nullptr"
                top += f"\n{ind}{pre}if (!({t})) {{ break; }}"
            edit = (c.extent.start.offset, body.extent.start.offset + 1, "while (true) {" + top); break
        if edit is None: return done
        _apply(path, src, [edit]); done += 1
    return done


def line_ends(path, flags):
    """Windows line ends become plain ones: several passes match a line's text."""
    src = path.read_bytes(); was = src
    src = src.replace(b"\r\n", b"\n")
    if b"\\\n" in src and b'R"' not in src:                   # V105: a text that goes on behind a `\\` at the line's end stands on one line
        src = re.sub(rb'//[^\n]*|/\*.*?\*/|\'(?:\\.|[^\'\\\n])*\'|"(?:\\.|\\\n|[^"\\\n])*"', lambda m: m[0].replace(b"\\\n", b"") if m[0][:1] == b'"' else m[0], src, flags=re.S)
    if src == was: return 0
    path.write_bytes(src)
    return 1


def else_tests(path, flags):
    """`else if (p->f == q)` becomes `else { if (p->f == q) ... }`, so the field can be read before it."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    for c, _ in _walk(tu.cursor):
        if c.kind != K.IF_STMT or not _mine(c, path) or len(_kids(c)) != 3 or _kids(c)[2].kind != K.IF_STMT: continue
        e = _kids(c)[2]
        if not _named(src, _kids(e)[0]) or src[e.extent.end.offset - 1:e.extent.end.offset] != b"}": continue
        _apply(path, src, [(e.extent.start.offset, e.extent.start.offset, "{ "), (e.extent.end.offset, e.extent.end.offset, " }")])
        return 1 + else_tests(path, flags)
    return 0


def abs_values(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in LOOPS + (K.COMPOUND_STMT,): continue
            scan = _kids(st)[0] if st.kind in (K.IF_STMT, K.SWITCH_STMT) else st
            if scan is st and _has_block(st): continue
            parent = {}
            for x, p in _walk(scan): parent[x.hash] = p
            hit = [x for x, _ in _walk(scan) if _int_abs(x) and not _conditional_part(x, scan, parent) and not any(_int_abs(y) for y, _ in _walk(x) if y.hash != x.hash)]
            # nothing else in the statement may write what abs reads
            if not hit or any(y.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR,) or y.kind == K.UNARY_OPERATOR and {"++", "--"} & {t.spelling for t in y.get_tokens()} for y, _ in _walk(scan)): continue
            s0 = st.extent.start.offset; ind = _indent_at(src, s0)
            pre, subs = _reads(src, hit[:1], ind)
            _apply(path, src, [(s0, s0, pre), (hit[0].extent.start.offset, hit[0].extent.end.offset, subs[0][1])])
            return 1 + abs_values(path, flags)
    return 0


# ---------------------------------------------------------------- the rest
def choice_stmts(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            x = _strip(st)
            if x.kind != K.CONDITIONAL_OPERATOR or len(_kids(x)) != 3: continue
            c, a, b = (_txt(src, z) for z in _kids(x))
            edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset), f"if ({c}) {{ {a}; }} else {{ {b}; }}"))
    if edits: _apply(path, src, edits)
    return len(edits)


def null_arguments(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    mine = {f.canonical.hash for f in _bodies(tu, path)}
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in LOOPS + (K.COMPOUND_STMT,): continue
            scan = _kids(st)[0] if st.kind in (K.IF_STMT, K.SWITCH_STMT) else st
            if scan is st and (_has_block(st) or st.kind == K.CALL_EXPR): continue            # (a call of its own may take nullptr)
            pre, ind = "", _indent_at(src, st.extent.start.offset)
            for x, _ in _walk(scan):
                if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical.hash not in mine: continue
                for a, p in zip(x.get_arguments(), x.referenced.get_arguments()):
                    if _txt(src, a).strip() not in ("nullptr", "NULL") or p.type.get_canonical().kind != TK.POINTER: continue
                    v = _tmp("z"); pre += f"{_ty(p.type.get_canonical())} {v} = nullptr;\n{ind}"
                    edits.append((a.extent.start.offset, a.extent.end.offset, v)); n += 1
            if pre: edits.append((st.extent.start.offset, st.extent.start.offset, pre))
    if edits: _apply(path, src, edits)
    return n


def plain_deletes(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for x, _ in _walk(tu.cursor):
        if x.kind == K.CXX_DELETE_EXPR and _mine(x, path): a = _kids(x)[0] if _kids(x) else None
        elif x.kind == K.CALL_EXPR and x.spelling == "heap_delete" and _mine(x, path): a = next(iter(x.get_arguments()), None)
        else: continue
        if a is not None and _strip(a).kind == K.DECL_REF_EXPR and _txt(src, a).strip().startswith("("):
            edits.append((a.extent.start.offset, a.extent.end.offset, (" " if x.kind == K.CXX_DELETE_EXPR else "") + _strip(a).spelling))
    if edits: _apply(path, src, edits)
    return len(edits)


def overloads(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); by = {}
    for f in _fns(tu, path):
        if f.kind == K.FUNCTION_DECL and not f.spelling.startswith("operator") and f.spelling != "main": by.setdefault(f.spelling, []).append(f)
    text, names, edits = src.decode("utf-8", "replace"), {}, []
    for name, fs in by.items():
        for i, f in enumerate(sorted(fs, key=lambda f: f.location.offset)[1:], 2):
            new = f"{name}_{i}"
            if new in text or f.semantic_parent.kind != K.TRANSLATION_UNIT: return 0
            names[f.canonical.hash] = (name, new)
    if not names: return 0
    if any(c.kind in (K.FUNCTION_TEMPLATE, K.OVERLOADED_DECL_REF) and c.spelling in by and len(by[c.spelling]) > 1 for c, _ in _walk(tu.cursor)): return 0
    for c, _ in _walk(tu.cursor):
        r = c if c.kind == K.FUNCTION_DECL else c.referenced if c.kind == K.DECL_REF_EXPR else None
        if r is None or not _mine(c, path) or r.canonical.hash not in names: continue
        old, new = names[r.canonical.hash]; o = c.location.offset
        if src[o:o + len(old)].decode("utf-8", "replace") != old: return 0
        edits.append((o, o + len(old), new))
    _apply(path, src, edits)
    return len(names)


def ptr_ptr_params(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    for h in _fns(tu, path):
        if h.spelling in ("main", ROOT): continue
        for k, q in enumerate(h.get_arguments()):
            t = q.type.get_canonical()
            if t.kind != TK.POINTER or t.get_pointee().kind != TK.POINTER or t.get_pointee().get_pointee().get_canonical().kind != TK.RECORD: continue
            stars = [t_ for t_ in q.get_tokens() if t_.spelling == "*"]
            if len(stars) != 2: continue
            edits, ok = [(stars[1].extent.start.offset, stars[1].extent.end.offset, "&")], True
            derefs = {}
            for x, _ in _walk(_body(h)):
                if x.kind == K.UNARY_OPERATOR and [t_.spelling for t_ in x.get_tokens()][:1] == ["*"]:
                    v = _strip(_kids(x)[0])
                    if v.kind == K.DECL_REF_EXPR and v.referenced is not None and v.referenced.hash == q.hash: derefs[v.extent.start.offset] = x
            for x, _ in _walk(_body(h)):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == q.hash and x.extent.start.offset not in derefs: ok = False
            sites = uses = 0
            for x, _ in _walk(tu.cursor):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == h.canonical.hash: uses += 1
                if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == h.canonical.hash:
                    a = _strip(list(x.get_arguments())[k]); sites += 1
                    if a.kind != K.UNARY_OPERATOR or [t_.spelling for t_ in a.get_tokens()][:1] != ["&"]: ok = False; break
                    edits.append((a.extent.start.offset, a.extent.end.offset, _txt(src, _kids(a)[0])))
            if not ok or uses != sites or not sites: continue
            if any(c.kind == K.FUNCTION_DECL and not c.is_definition() and c.canonical.hash == h.canonical.hash for c, _ in _walk(tu.cursor)): continue
            edits += [(x.extent.start.offset, x.extent.end.offset, q.spelling) for x in derefs.values()]
            _apply(path, src, edits)
            return 1 + ptr_ptr_params(path, flags)
    return 0


def rec_ptr_params(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    for f in _fns(tu, path):
        if f.kind != K.FUNCTION_DECL or f.spelling in ("main", ROOT): continue
        body = _body(f)
        if not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash for x, _ in _walk(body)): continue
        if any(c.kind == K.FUNCTION_DECL and not c.is_definition() and c.canonical.hash == f.canonical.hash for c, _ in _walk(tu.cursor)): continue
        for q in f.get_arguments():
            if q.type.get_canonical().kind != TK.POINTER or q.type.is_const_qualified(): continue
            if not any(_op(x) == "=" and _strip(_kids(x)[0]).kind == K.DECL_REF_EXPR and _strip(_kids(x)[0]).referenced is not None
                       and _strip(_kids(x)[0]).referenced.hash == q.hash for x, _ in _walk(body)): continue
            o, b = q.location.offset, body.extent.start.offset + 1
            edits += [(o, o + len(q.spelling), f"topstack_{q.spelling}"), (b, b, f"\n    {_ty(q.type)} {q.spelling} = topstack_{q.spelling};")]; n += 1
    if edits: _apply(path, src, edits)
    return n


def pointer_tests(path, flags):
    import array_rewrites as ar
    def heavy(u):
        out = set()
        for f in u.fns:
            number = ar._scalar(f.result_type) and f.result_type.get_canonical().kind != TK.BOOL
            if f.kind != K.FUNCTION_DECL or not number and f.result_type.get_canonical().kind != TK.BOOL or ar._needs_bool(u, f): continue
            if not any(a.type.get_canonical().kind == TK.POINTER for a in f.get_arguments()): continue
            if any(x.kind == K.WHILE_STMT or not number and x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash
                   for x, _ in _walk(_body(f))): out.add(f.canonical.hash)
        for _ in u.fns:
            out |= {f.canonical.hash for f in u.fns if f.kind == K.FUNCTION_DECL and f.result_type.get_canonical().kind == TK.BOOL and not ar._needs_bool(u, f)
                    and any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in out for x, _ in _walk(_body(f)))}
        return out
    return ar.open_conditions(path, flags, heavy) + ar.hoist_calls(path, flags, heavy)


# ---------------------------------------------------------------- old spellings
_LEX = re.compile(rb'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/|[A-Za-z_]\w*|(?:\d|\.\d)(?:[eEpP][+-]|[\w.\'])*', re.S)


def library_names(path, flags):
    """V75: a type, function or variable of the program with a name of the system's (`link`, `index`), which TopStack's
    headers bring in, gets a `_`."""
    src = path.read_bytes(); n = 0
    for _ in range(6):
        t = path.read_bytes(); probe = path.with_name(path.stem + "_probe.cpp"); probe.write_bytes(b"#include <topstack/stack.hpp>\n#include <topstack/heap_pool.hpp>\n" + t)
        try: errs = _parse(probe, flags)[1]
        finally: probe.unlink(missing_ok=True)
        names = {m[1] for e in errs for m in [re.search(r"redefinition of '(\w+)' as different kind|functions that differ only in their return type|(?:declaration of|reference to|call to) '(\w+)' (?:is ambiguous|has a different)", e.spelling)] if m and m[1]}
        names |= {m[1] for e in errs for m in [re.search(r"(?:reference to|call to) '(\w+)' is ambiguous", e.spelling)] if m}
        if not names: break
        x = names.pop().encode()
        if x + b"_" in t: break
        path.write_bytes(re.sub(rb'("(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/|#[ \t]*include[^\n]*)|(?<![\w.>:])' + x + rb'\b', lambda m: m[1] if m[1] else x + b"_", t, flags=re.S)); n += 1
    if n and _parse(path, flags)[1]: path.write_bytes(src); return 0
    return n


def old_spellings(path, flags):
    """What C++20 or the checked subset spells another way: `register int i` loses `register`,
    `return(x);` gets a space, `.5` becomes `0.5`, and lines of stars (`/*****/`) go."""
    src = path.read_bytes(); edits = []
    for m in _LEX.finditer(src):
        t, s, e = m[0], m.start(), m.end()
        if t == b"register":
            while e < len(src) and src[e:e + 1] in b" \t": e += 1
            edits.append((s, e, ""))
        elif t == b"return" and src[e:e + 1] == b"(": edits.append((e, e, " "))
        elif t[:1] == b"." and src[s - 1:s] != b".": edits.append((s, s, "0"))
        elif re.fullmatch(rb"/\*[*\s=-]*\*/", t) and len(t) > 6: edits.append((s, e, ""))
    if edits: _apply(path, src, edits)
    return len(edits)


def main_codes(path, flags):
    """V75: `return 1;` in main keeps the number in `topstack_code()` and ends like `return 0;` does, so the rest of main
    can be the root. main_code_back has main return it."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); m = next((f for f in _fns(tu, path) if f.spelling == "main"), None)
    if m is None or b"topstack_code" in src: return 0
    edits, first = [], m.extent.start.offset
    for x, p in _walk(_body(m)):
        if x.kind != K.RETURN_STMT or _in_lambda(x) or not _kids(x): continue
        t = _txt(src, _kids(x)[0]).strip()
        if re.fullmatch(r"\(?\s*(0|EXIT_SUCCESS)\s*\)?", t): continue
        t = "1" if t.strip("() ") == "EXIT_FAILURE" else t.strip("() ")
        if not re.fullmatch(r"-?\d+", t): return 0
        lo, hi = x.extent.start.offset, _semi_end(src, x.extent.end.offset); new = f"topstack_code() = \"{t}\"; return 0;"
        edits.append((lo, hi, new if p is not None and p.kind == K.COMPOUND_STMT else "{ " + new + " }"))
    if not edits: return 0
    s = src.rfind(b"\n", 0, first) + 1
    c = re.search(rb"(?:/\*(?:(?!\*/).)*\*/[ \t]*\n|(?:[ \t]*//[^\n]*\n)+)\Z", src[:s], re.S); s = c.start() if c else s
    if b"<cstdlib>" not in src: edits.append((0, 0, "#include <cstdlib>\n"))
    edits.append((s, s, "// what main returns\nstatic const char*& topstack_code() { static const char* code = \"0\"; return code; }\n\n"))
    _apply(path, src, edits)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def main_code_back(path, flags):
    src = path.read_bytes()
    if b"topstack_code() {" not in src: return 0
    tu, errs = _parse(path, flags)
    if errs: return 0
    m = next((f for f in _fns(tu, path) if f.spelling == "main"), None); edits = []
    if m is None: return 0
    for x, p in _walk(_body(m)):
        if x.kind == K.RETURN_STMT and not _in_lambda(x) and re.fullmatch(r"return\s+0", _txt(src, x).strip()): edits.append((x.extent.start.offset, x.extent.end.offset, "return std::atoi(topstack_code())"))
    ks = _kids(_body(m))
    if not ks or ks[-1].kind != K.RETURN_STMT: edits.append((m.extent.end.offset - 1, m.extent.end.offset - 1, "    return std::atoi(topstack_code());\n"))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- small_steps
def small_steps(path, flags):
    """V78: `c++;` and `c += k;` of a char or a short say the conversion back that C++ makes: `c = static_cast<unsigned char>(c + 1);`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    small = {TK.UCHAR: "unsigned char", TK.SCHAR: "signed char", TK.CHAR_S: "char", TK.CHAR_U: "char", TK.SHORT: "short", TK.USHORT: "unsigned short"}
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            s = _strip(st)
            if s.kind not in (K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR): continue
            x = _strip(_kids(s)[0]); T = small.get(x.type.get_canonical().kind)
            if T is None or x.kind != K.DECL_REF_EXPR: continue
            t = _txt(src, s).strip(); n = _txt(src, x)
            if s.kind == K.UNARY_OPERATOR:
                m = re.fullmatch(rf"(?:(\+\+|--)\s*{n}|{n}\s*(\+\+|--))", t)
                if not m: continue
                e = f"{n} {(m[1] or m[2])[0]} 1"
            else:
                m = re.fullmatch(rf"{n}\s*([-+*/%&|^]|<<|>>)=\s*(.+)", t, re.S)
                if not m or _kids(s)[1].type.get_canonical().kind in (TK.FLOAT, TK.DOUBLE): continue
                e = f"{n} {m[1]} ({m[2]})"
            edits.append((s.extent.start.offset, s.extent.end.offset, f"{n} = static_cast<{T}>({e})"))
    if edits: _apply(path, src, edits)
    return len(edits)

"""V70: C habits, brought to forms the checked code has.

  typedef_structs  `typedef struct X_ {...} X;` becomes `struct X {...};`
  shadowed_globals a parameter or local with the name of a file-scope variable gets another
                   name: the checked code has one meaning per name
  struct_mallocs   `S* p; p = (S*)malloc(n * sizeof(S)); ... free(p);` (p local to a function or at file
                   scope, used only as p[i].f) becomes a GrowBuf of S
  scanf_blocks     `scanf("%f", &a[i].x)` reads into a variable of its own, which is then stored: the
                   library never gets the address of checked memory
  main_files       main's FILE* and char* variables (and argv) go behind small functions, so
                   the part of main that reads and prints can move into the checked root
  main_globals     file-scope numbers that main sets before it calls the root become its parameters
  global_inits     `static int n;` starts at 0 in writing, as it does in fact
  math_args        `pow(10, j)` gets its arguments as doubles, which is how it computes
  print_values     an element or field printed by fprintf goes through a variable first
  file_tests       `if (file() == NULL)` tests an int that ordinary code sets
  sizeof_values    sizeof(T) in a computation goes through a variable that ordinary code sets
  exit_returns     `exit(1);` is followed by a return: the checker then knows that nothing follows
"""
import re
import clang.cindex as cl
from certify_rewrites import K, ROOT, _parse, _fns, _bodies, _walk, _kids, _strip, _txt, _apply, _semi_end, _indent_at, _body, _mine, _tmp, _stmt_lists, _in_lambda, _has_block, _is_null
from small_rewrites import LOOPS, _op, _conj, _ty

TK = cl.TypeKind
NUM = {TK.INT: "int", TK.UINT: "unsigned", TK.LONG: "long", TK.ULONG: "unsigned long", TK.LONGLONG: "long long", TK.ULONGLONG: "unsigned long long",
       TK.FLOAT: "float", TK.DOUBLE: "double"}
SCANS = ("scanf", "fscanf", "sscanf")


def zero(t):
    return {TK.FLOAT: "0.0f", TK.DOUBLE: "0.0", TK.BOOL: "false", TK.POINTER: "nullptr", TK.CHAR_S: "'\\0'"}.get(t.get_canonical().kind, "0")


def typedef_structs(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, tags = [], {}
    for c in tu.cursor.get_children():
        if c.kind != K.TYPEDEF_DECL or not _mine(c, path): continue
        m = re.match(rb"typedef\s+struct\s*(\w*)\s*\{", src[c.extent.start.offset:])
        s = next((k for k in c.get_children() if k.kind == K.STRUCT_DECL), None) or c.underlying_typedef_type.get_canonical().get_declaration()
        if not m or s is None or s.kind != K.STRUCT_DECL or not s.is_definition(): continue
        a, b, e = c.extent.start.offset, s.extent.end.offset, src.find(b";", c.extent.end.offset - 1) + 1
        tail = re.sub(rb"\s+", b" ", src[b:e]).strip().rstrip(b";").strip().decode(errors="replace")
        ptr = re.fullmatch(r"(\w+)((?: ?, ?\* ?\w+)+)", tail)                                     # V73: `} X, *XP;`
        if (ptr[1] if ptr else tail) != c.spelling: continue
        edits += [(a, a + m.end() - 1, f"struct {c.spelling} "), (b, e, ";" + "".join(f"\ntypedef {c.spelling} *{x};" for x in re.findall(r"\w+", ptr[2])) if ptr else ";")]
        if m.group(1): tags[m.group(1).decode()] = c.spelling
    if not edits: return 0
    for t in tu.cursor.get_tokens():
        if t.kind == cl.TokenKind.IDENTIFIER and t.spelling in tags and _mine(t.cursor, path) if t.cursor.extent.start.file else False:
            o = t.extent.start.offset
            if any(a <= o < b for a, b, _ in edits): continue
            m = re.search(rb"struct\s+$", src[:o])
            edits.append((m.start() if m else o, t.extent.end.offset, tags[t.spelling]))
    _apply(path, src, edits)
    return len(tags) or 1


def _ret_of(f):
    k = f.result_type.get_canonical().kind
    return "return;" if k == TK.VOID else f"return {zero(f.result_type)};"


def struct_mallocs(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fns = [f for f in _fns(tu, path) if f.spelling != "main"]
    for v, p in _walk(tu.cursor):
        t = v.type.get_canonical() if v.kind == K.VAR_DECL else None
        if t is None or not _mine(v, path) or t.kind != TK.POINTER: continue
        S = t.get_pointee().get_canonical().get_declaration()
        if S.kind != K.STRUCT_DECL or not _mine(S, path) or any(f.kind != K.FIELD_DECL or f.type.get_canonical().kind not in NUM and f.type.get_canonical().kind != TK.CHAR_S
                                                              for f in _kids(S)): continue
        init = [x for x in _kids(v) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        glob = p is not None and p.kind == K.TRANSLATION_UNIT
        if not glob and (p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1): continue
        if glob and init and not _is_null(init[-1]): continue
        name, edits, ok, made = S.spelling, [], True, 0
        size = rf"(?:\(\s*(?:struct\s+)?{name}\s*\*\s*\))?\s*malloc\s*\(\s*(.+?)\s*\*\s*sizeof\s*\(\s*(?:struct\s+)?{name}\s*\)\s*\)"
        def fill(f, e, ind):
            m = re.fullmatch(size, _txt(src, e).strip(), re.S)
            if not m: return None
            k, n = _tmp("k"), _tmp("n")
            return f"{v.spelling}.clear();\n{ind}int {n} = static_cast<int>({m[1]});\n{ind}for (int {k} = 0; {k} < {n}; {k}++) {{\n{ind}    if (!{v.spelling}.push({name}{{}})) std::abort();\n{ind}}}"
        def owner(x): return next((f for f in fns if f.extent.start.offset <= x.extent.start.offset < f.extent.end.offset), None)
        text = f"topstack::GrowBuf<{name}> {v.spelling};"
        if glob: edits.append((v.extent.start.offset, _semi_end(src, v.extent.end.offset), "static " + text))
        else:
            ind = _indent_at(src, p.extent.start.offset); more = ""
            if init and not _is_null(init[-1]):
                f = owner(v); more = fill(f, init[-1], ind) if f is not None else None
                if more is None: continue
                made += 1; more = "\n" + ind + more
            edits.append((p.extent.start.offset, _semi_end(src, p.extent.end.offset), text + more))
        up = {}
        for x, q in _walk(tu.cursor): up[(x.hash, x.extent.start.offset, x.kind)] = q
        for x, q in _walk(tu.cursor):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
            a, q0 = x, q
            while q0 is not None and q0.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR): a, q0 = q0, up.get((q0.hash, q0.extent.start.offset, q0.kind))
            f = owner(x); ind = _indent_at(src, x.extent.start.offset)
            if f is None or q0 is None: ok = False; break
            if q0.kind == K.ARRAY_SUBSCRIPT_EXPR and _kids(q0)[0].hash == a.hash:
                r = up.get((q0.hash, q0.extent.start.offset, q0.kind))
                if r is not None and r.kind == K.MEMBER_REF_EXPR: continue
            if _op(q0) == "=" and _strip(_kids(q0)[0]).hash == x.hash:
                more = fill(f, _kids(q0)[1], ind)
                if more: edits.append((q0.extent.start.offset, _semi_end(src, q0.extent.end.offset), more)); made += 1; continue
            gone = _null_exit(src, x, lambda z: up.get((z.hash, z.extent.start.offset, z.kind)))        # V73
            if gone is not None: edits.append((gone.extent.start.offset, gone.extent.end.offset if _kids(gone)[1].kind == K.COMPOUND_STMT else _semi_end(src, gone.extent.end.offset), "")); continue
            if q0.kind == K.CALL_EXPR and q0.spelling == "free": edits.append((q0.extent.start.offset, _semi_end(src, q0.extent.end.offset), f"{v.spelling}.clear();")); continue
            ok = False; break
        if not ok or not made: continue
        if b"topstack/grow_buf.hpp" not in src: edits.append((0, 0, "#include <topstack/grow_buf.hpp>\n"))
        _apply(path, src, edits)
        return 1 + struct_mallocs(path, flags)
    return 0


def _global(e):
    r = e.referenced if e.kind == K.DECL_REF_EXPR else None
    return r is not None and r.kind == K.VAR_DECL and r.semantic_parent is not None and r.semantic_parent.kind == K.TRANSLATION_UNIT


def _scan_forms(src, call, ind):
    """(before, block body lines around the call, call text with its own targets, after), or None."""
    k = {"scanf": 1, "fscanf": 2, "sscanf": 2}[call.spelling]
    args = list(call.get_arguments())
    pre, head, tail, post, text = "", "", "", "", []
    for i, a in enumerate(args):
        if i < k: text.append(_txt(src, a)); continue
        a = _strip(a)
        while a.kind in (K.CSTYLE_CAST_EXPR, K.UNEXPOSED_EXPR) and _kids(a): a = _strip(_kids(a)[-1])
        if a.kind != K.UNARY_OPERATOR or [t.spelling for t in a.get_tokens()][:1] != ["&"]: return None
        e = _strip(_kids(a)[0]); t = e.type.get_canonical().kind; et = _txt(src, e)
        if t not in NUM and t != TK.CHAR_S or any(y.kind in (K.CALL_EXPR, K.COMPOUND_ASSIGNMENT_OPERATOR) and y.spelling != "operator[]" or y.kind == K.UNARY_OPERATOR
                                                  and "+" in "".join(z.spelling for z in y.get_tokens())[:2] for y, _ in _walk(e)): return None
        b = _tmp("b"); outer = et; own = "int" if t == TK.CHAR_S else NUM[t]
        if e.kind != K.DECL_REF_EXPR or t == TK.CHAR_S or _global(e):
            outer = _tmp("s"); pre += f"{own} {outer} = {et};\n{ind}"
            post += f"\n{ind}{et} = " + (f"static_cast<char>({outer})" if t == TK.CHAR_S else outer) + ";"
        head += f"{'char' if t == TK.CHAR_S else own} {b} = " + (f"static_cast<char>({outer})" if t == TK.CHAR_S else outer) + "; "
        tail += f" {outer} = {b};"; text.append("&" + b)
    return pre, head, f"{_txt(src, call).split('(')[0]}({', '.join(text)})", tail, post


def scanf_blocks(path, flags):
    done = 0
    while done < 200:
        tu, errs = _parse(path, flags)
        if errs: return done
        src = path.read_bytes(); edit = None
        inside = [(f.extent.start.offset, f.extent.end.offset) for f in _fns(tu, path) if f.spelling != "main"]
        for blk, stmts in _stmt_lists(tu, path):
            if not any(a <= blk.extent.start.offset < b for a, b in inside): continue
            for st in stmts:
                scan = _kids(st)[0] if st.kind in (K.IF_STMT, K.WHILE_STMT, K.SWITCH_STMT) else st
                if st.kind in (K.COMPOUND_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT): continue
                calls = [x for x, _ in _walk(scan) if x.kind == K.CALL_EXPR and x.spelling in SCANS and x.referenced is not None and not _mine(x.referenced, path)
                         and not any("topstack_b" in _txt(src, a) for a in x.get_arguments())]
                if not calls or scan is st and _has_block(st): continue
                c = calls[0]; s0 = st.extent.start.offset; ind = _indent_at(src, s0)
                if st.kind == K.WHILE_STMT:
                    if _kids(st)[-1].kind != K.COMPOUND_STMT: continue
                    b0 = _kids(st)[-1].extent.start.offset + 1
                    tests = f"\n{ind}    ".join(f"if (!({_txt(src, z)})) {{ break; }}" for z in _conj(scan))
                    edit = [(s0, b0, f"while (true) {{\n{ind}    {tests}")]; break
                form = _scan_forms(src, c, ind)
                if form is None: continue
                pre, head, call, tail, post = form
                e = _semi_end(src, st.extent.end.offset)
                if st.hash == c.hash: edit = [(s0, e, f"{pre}{{ {head}{call};{tail} }}{post}")]
                elif _op(st) == "=" and _strip(_kids(st)[1]).hash == c.hash and _strip(_kids(st)[0]).kind == K.DECL_REF_EXPR \
                        and not _global(_strip(_kids(st)[0])):
                    edit = [(s0, e, f"{pre}{{ {head}{_txt(src, _kids(st)[0])} = {call};{tail} }}{post}")]
                else:
                    parent = {}
                    for x, q in _walk(scan): parent[x.hash] = q
                    from certify_rewrites import _conditional_part
                    if _conditional_part(c, scan, parent):
                        z = _conj(scan)                                  # `if (A && scanf(...) != 1) S` -> `if (A) { if (...) S }`
                        if st.kind != K.IF_STMT or len(_kids(st)) != 2 or len(z) < 2 or _kids(st)[1].kind != K.COMPOUND_STMT: continue
                        k = next(i for i, y in enumerate(z) if y.extent.start.offset <= c.extent.start.offset < y.extent.end.offset)
                        if k == 0: continue
                        a, b = " && ".join(_txt(src, y) for y in z[:k]), " && ".join(_txt(src, y) for y in z[k:])
                        edit = [(s0, _kids(st)[1].extent.start.offset, f"if ({a}) {{\n{ind}if ({b}) "), (e, e, " }")]; break
                    r = _tmp("r")
                    edit = [(s0, s0, f"int {r} = 0;\n{ind}{pre}{{ {head}{r} = {call};{tail} }}{post}\n{ind}"), (c.extent.start.offset, c.extent.end.offset, r)]
                break
            if edit: break
        if not edit: return done
        _apply(path, src, edit); done += 1
    return done


def main_files(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    if any(f.spelling == ROOT for f in _fns(tu, path)): return 0
    m = next((f for f in _fns(tu, path) if f.spelling == "main"), None)
    if m is None: return 0
    def file_or_text(t):
        t = t.get_canonical()
        if t.kind != TK.POINTER: return False
        p = t.get_pointee().get_canonical()
        return p.kind == TK.CHAR_S or p.spelling == "_IO_FILE" or p.spelling == "__sFILE"
    body = _body(m); vs = {}
    for x, p in _walk(body):
        if x.kind == K.VAR_DECL and p is not None and p.kind == K.DECL_STMT and file_or_text(x.type) and x.storage_class != cl.StorageClass.STATIC: vs[x.hash] = (x, p)
    if not any(v.type.get_canonical().get_pointee().get_canonical().kind != TK.CHAR_S for v, _ in vs.values()): return 0     # no FILE*: nothing to gain
    names = [v.spelling for v, _ in vs.values()]
    if len(set(names)) != len(names): return 0
    edits, funs = [], ""
    for v, p in vs.values():
        if len(_kids(p)) != 1: return 0
        t = _ty(v.type); fn = f"topstack_{v.spelling}"
        if fn + "(" in src.decode(errors="replace"): return 0
        funs += f"static {t}& {fn}() {{ static {t} p = nullptr; return p; }}\n"
        init = [x for x in _kids(v) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        s, e = p.extent.start.offset, _semi_end(src, p.extent.end.offset)
        if init: edits.append((s, init[-1].extent.start.offset, f"{fn}() = "))
        else: edits.append((s, e, ""))
    for x, p in _walk(body):
        if x.kind == K.LAMBDA_EXPR: return 0
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in vs:
            if p is not None and p.kind == K.UNARY_OPERATOR and _txt(src, p).startswith("&"): return 0
            edits.append((x.extent.start.offset, x.extent.end.offset, f"topstack_{x.spelling}()"))
    edits.append((m.extent.start.offset, m.extent.start.offset, funs + "\n"))
    _apply(path, src, edits)
    return len(vs)


def one_decl(path, flags):
    """`extern int n; ... int n;` in one file: the variable is defined where it is first named, once."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); by, edits = {}, []
    for c in tu.cursor.get_children():
        if c.kind == K.VAR_DECL and _mine(c, path): by.setdefault(c.spelling, []).append(c)
    for n, cs in by.items():
        if len(cs) < 2: continue
        defs = [c for c in cs if c.storage_class != cl.StorageClass.EXTERN]
        whole = [(c.extent.start.offset, _semi_end(src, c.extent.end.offset)) for c in cs]
        if len(defs) != 1 or len(set(whole)) != len(cs) or any(src[a:e].count(b",") or src[a:e].count(b";") != 1 for a, e in whole): continue
        init = [x for x in _kids(defs[0]) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        if any(y.kind in (K.DECL_REF_EXPR, K.CALL_EXPR) for x in init for y, _ in _walk(x)): continue
        text = _txt(src, defs[0]).strip().rstrip(";")
        edits += [(a, e, text + ";" if i == 0 else "") for i, (a, e) in enumerate(whole)]
    if edits: _apply(path, src, edits)
    return len(edits)


def setup_globals(path, flags):
    """main calls functions of its own (`dealwithargs(argc, argv)`) that set file-scope numbers, which the
    root's functions read. Those get a variable of their own, `main_n`; the root is handed its value and
    sets n from it. Only when no function serves both sides, and main is done with them once it calls the root."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fns = _fns(tu, path); by = {f.canonical.hash: f for f in fns}
    m, root = (next((f for f in fns if f.spelling == n), None) for n in ("main", ROOT))
    if m is None or root is None: return 0
    calls = [x for x, _ in _walk(_body(m)) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling == ROOT]
    if len(calls) != 1: return 0
    def reach(f, stop=None):
        seen, todo = {}, [f]
        while todo:
            g = todo.pop()
            if g.canonical.hash in seen or (stop is not None and g == stop): continue
            seen[g.canonical.hash] = g
            for x, _ in _walk(_body(g)):
                if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) and x.referenced is not None and x.referenced.canonical.hash in by: todo.append(by[x.referenced.canonical.hash])
        return seen
    pre, cert = reach(m, root), reach(root)
    if len(pre) < 2: return 0
    def uses(fs):
        out = {}
        for f in fs.values():
            for x, _ in _walk(_body(f)):
                r = x.referenced if x.kind == K.DECL_REF_EXPR else None
                if r is not None and r.kind == K.VAR_DECL and r.semantic_parent.kind == K.TRANSLATION_UNIT and _mine(r, path) and not r.type.is_const_qualified(): out.setdefault(r.canonical.hash, (r.canonical, []))[1].append((x, f))
        return out
    up, uc = uses(pre), uses(cert); both = [h for h in up if h in uc]
    both_fns = {h for h in pre if h in cert}
    if not both or any(f.canonical.hash in both_fns for h in both for _, f in up[h][1]): return 0
    edits, params, args, sets = [], [], [], ""
    for h in both:
        r, us = up[h]
        if r.type.get_canonical().kind not in NUM or r.storage_class == cl.StorageClass.EXTERN: return 0
        if any(f == m and x.extent.start.offset > calls[0].extent.start.offset for x, f in us): return 0
        init = [x for x in _kids(r) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        n, t = f"main_{r.spelling}", NUM[r.type.get_canonical().kind]
        e = _semi_end(src, r.extent.end.offset)
        if src[r.extent.start.offset:e].count(b","): return 0
        edits.append((e, e, f"\nstatic {t} {n} = {_txt(src, init[-1]) if init else zero(r.type)};"))
        edits += [(x.extent.start.offset, x.extent.end.offset, n) for x, _ in us]
        params.append(f"{t} {n}_"); args.append(n); sets += f"\n    {r.spelling} = {n}_;"
    c = calls[0]; e = c.extent.end.offset - 1
    edits.append((e, e, (", " if list(c.get_arguments()) else "") + ", ".join(args)))
    rp = src.rfind(b")", root.extent.start.offset, _body(root).extent.start.offset)
    edits.append((rp, rp, (", " if list(root.get_arguments()) else "") + ", ".join(params)))
    first = next((s for s in _kids(_body(root)) if "topstack::Scope" in _txt(src, s)), None)
    o = _semi_end(src, first.extent.end.offset) if first is not None else _body(root).extent.start.offset + 1
    edits.append((o, o, sets))
    _apply(path, src, edits)
    return len(both)


def main_globals(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fns = _fns(tu, path)
    m, root = (next((f for f in fns if f.spelling == n), None) for n in ("main", ROOT))
    if m is None or root is None: return 0
    calls = [x for x, _ in _walk(_body(m)) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling == ROOT]
    if len(calls) != 1: return 0
    mine = {f.canonical.hash for f in fns if not f.spelling.startswith("topstack_")}
    if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in mine for x, _ in _walk(_body(m))): return 0
    gl = {}
    for x, p in _walk(_body(m)):
        r = x.referenced if x.kind == K.DECL_REF_EXPR else None
        if r is None or r.kind != K.VAR_DECL or r.semantic_parent.kind != K.TRANSLATION_UNIT or not _mine(r, path): continue
        if r.type.get_canonical().kind not in NUM or x.extent.start.offset > calls[0].extent.start.offset: return 0
        gl.setdefault(r.hash, (r, []))[1].append(x)
    if not gl: return 0
    edits, params, args, sets, decls = [], [], [], "", ""
    for r, uses in gl.values():
        init = [x for x in _kids(r) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        n, t = f"topstack_{r.spelling}", NUM[r.type.get_canonical().kind]
        decls += f"\n    {t} {n} = {_txt(src, init[-1]) if init else zero(r.type)};"; sets += f"\n    {r.spelling} = {n};"
        params.append(f"{t} {n}"); args.append(n)
        edits += [(x.extent.start.offset, x.extent.end.offset, n) for x in uses]
    b = _body(m).extent.start.offset + 1; edits.append((b, b, decls))
    c = calls[0]; e = c.extent.end.offset - 1; had = bool(list(c.get_arguments()))
    edits.append((e, e, (", " if had else "") + ", ".join(args)))
    rp = src.rfind(b")", root.extent.start.offset, _body(root).extent.start.offset)
    edits.append((rp, rp, (", " if list(root.get_arguments()) else "") + ", ".join(params)))
    first = next((s for s in _kids(_body(root)) if "topstack::Scope" in _txt(src, s)), None)
    o = _semi_end(src, first.extent.end.offset) if first is not None else _body(root).extent.start.offset + 1
    edits.append((o, o, sets))
    _apply(path, src, edits)
    return len(gl)


def exit_returns(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _fns(tu, path):
        if f.spelling == "main" or f.result_type.get_canonical().kind not in (*NUM, TK.VOID, TK.BOOL, TK.POINTER): continue
        for blk, _ in _walk(_body(f)):
            if blk.kind != K.COMPOUND_STMT or _in_lambda(blk): continue
            ks = _kids(blk)
            for i, st in enumerate(ks):
                x = _strip(st)
                if x.kind == K.CALL_EXPR and x.spelling in ("exit", "abort", "_Exit") and x.referenced is not None and not _mine(x.referenced, path) \
                        and not (i + 1 < len(ks) and ks[i + 1].kind == K.RETURN_STMT) and not (x.spelling == "abort" and (f.spelling != ROOT or i == 0 and re.search(rb"\.push\([^;{}]*\)\s*\)\s*$", src[:blk.extent.start.offset][-300:]))):
                    e = _semi_end(src, st.extent.end.offset); edits.append((e, e, " " + _ret_of(f)))
    if edits: _apply(path, src, edits)
    return len(edits)


def global_inits(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for v in tu.cursor.get_children():
        if v.kind != K.VAR_DECL or not _mine(v, path) or v.storage_class != cl.StorageClass.STATIC: continue
        if v.type.get_canonical().kind not in (*NUM, TK.BOOL) or any(k.kind not in (K.TYPE_REF, K.NAMESPACE_REF) for k in _kids(v)): continue
        e = v.extent.end.offset
        if src[e:e + 1] == b";" and src[v.location.offset:e].decode() == v.spelling: edits.append((e, e, f" = {zero(v.type)}"))
    if edits: _apply(path, src, edits)
    return len(edits)


def math_args(path, flags):
    from array_rewrites import _MATH
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in _MATH or not _mine(c, path) or c.referenced is None or _mine(c.referenced, path): continue
        k = c.type.get_canonical().kind
        if k not in (TK.FLOAT, TK.DOUBLE): continue
        edits = []
        for a in c.get_arguments():
            x = a
            while x.kind == K.UNEXPOSED_EXPR and len(_kids(x)) == 1: x = _kids(x)[0]
            t = x.type.get_canonical().kind
            if t != k and t in NUM: edits.append((a.extent.start.offset, a.extent.end.offset, f"static_cast<{NUM[k]}>({_txt(src, a)})"))
        if edits:
            _apply(path, src, edits)
            return 1 + math_args(path, flags)
    return 0


def print_values(path, flags):
    """Only the arguments after the format, each a number that is not a plain variable already, and
    always evaluated: they are read in the order they were."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    for f in _bodies(tu, path):
        if f.spelling == "main": continue
        for blk, _ in _walk(_body(f)):
            if blk.kind != K.COMPOUND_STMT: continue
            for st in _kids(blk):
                x = _strip(st)
                if _op(x) == "=": x = _strip(_kids(x)[1])
                if x.kind != K.CALL_EXPR or x.spelling not in ("fprintf", "printf", "putchar", "putc", "fputc") or x.referenced is None or _mine(x.referenced, path): continue
                ind, pre = _indent_at(src, st.extent.start.offset), ""
                for a in list(x.get_arguments())[{"fprintf": 2, "printf": 1}.get(x.spelling, 0):][:1 if "put" in x.spelling else None]:
                    y = a
                    while y.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(y)) == 1: y = _kids(y)[0]
                    k = a.type.get_canonical().kind
                    glob = y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.kind == K.VAR_DECL and y.referenced.semantic_parent.kind == K.TRANSLATION_UNIT
                    if k not in NUM or not glob and y.kind in (K.DECL_REF_EXPR, K.INTEGER_LITERAL, K.FLOATING_LITERAL, K.CHARACTER_LITERAL): continue
                    v = _tmp("p"); pre += f"{NUM[k]} {v} = {_txt(src, a)};\n{ind}"; n += 1
                    edits.append((a.extent.start.offset, a.extent.end.offset, v))
                if pre: edits.append((st.extent.start.offset, st.extent.start.offset, pre))
    if edits: _apply(path, src, edits)
    return n


def file_tests(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    files = {f.canonical.hash for f in _fns(tu, path) if f.spelling.startswith("topstack_") and f.result_type.kind == TK.LVALUEREFERENCE}
    for f in _fns(tu, path):
        if f.spelling == "main": continue
        for blk, _ in _walk(_body(f)):
            if blk.kind != K.COMPOUND_STMT: continue
            for st in _kids(blk):
                if st.kind != K.IF_STMT: continue
                c = _kids(st)[0]
                if not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in files for x, _ in _walk(c)): continue
                if any(x.kind == K.MEMBER_REF_EXPR or x.kind == K.CALL_EXPR and x.spelling == "operator[]" for x, _ in _walk(c)): continue
                v, ind, s = _tmp("t"), _indent_at(src, st.extent.start.offset), st.extent.start.offset
                edits += [(s, s, f"int {v} = 0;\n{ind}{v} = ({_txt(src, c)}) ? 1 : 0;\n{ind}"), (c.extent.start.offset, c.extent.end.offset, f"{v} != 0")]
    if edits: _apply(path, src, edits)
    return len(edits) // 2


def shadowed_globals(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); text = src.decode(errors="replace")
    gl = {v.spelling for v in tu.cursor.get_children() if v.kind in (K.VAR_DECL, K.FUNCTION_DECL) and _mine(v, path)}
    names, edits = {}, []
    for f in _fns(tu, path):
        for v, _ in _walk(f):
            if v.kind in (K.PARM_DECL, K.VAR_DECL) and v.spelling in gl:
                n = f"{v.spelling}_{f.spelling}"
                if re.search(rf"\b{n}\b", text) and n not in names.values(): return 0
                if src[v.location.offset:v.location.offset + len(v.spelling)].decode(errors="replace") != v.spelling: return 0
                names[v.hash] = n; edits.append((v.location.offset, v.location.offset + len(v.spelling), n))
    if not names: return 0
    for x, _ in _walk(tu.cursor):
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in names:
            o = x.location.offset
            if src[o:o + len(x.spelling)].decode(errors="replace") != x.spelling: return 0
            edits.append((o, o + len(x.spelling), names[x.referenced.hash]))
    _apply(path, src, edits)
    return len(names)


def sizeof_values(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    for f in _bodies(tu, path):
        if f.spelling == "main": continue
        for blk, _ in _walk(_body(f)):
            if blk.kind != K.COMPOUND_STMT: continue
            for st in _kids(blk):
                if st.kind in LOOPS + (K.COMPOUND_STMT, K.IF_STMT, K.SWITCH_STMT) or _has_block(st): continue
                hits = [x for x, _ in _walk(st) if x.kind == K.CXX_UNARY_EXPR and _txt(src, x).startswith("sizeof")]
                if not hits or not any(_op(x) for x, _ in _walk(st)): continue
                if _op(st) == "=" and _strip(_kids(st)[1]).hash == hits[0].hash: continue
                ind, pre, seen = _indent_at(src, st.extent.start.offset), "", {}
                for x in hits:
                    t = _txt(src, x)
                    if t not in seen: seen[t] = _tmp("z"); pre += f"unsigned long {seen[t]} = 0;\n{ind}{seen[t]} = {t};\n{ind}"; n += 1
                    edits.append((x.extent.start.offset, x.extent.end.offset, seen[t]))
                edits.append((st.extent.start.offset, st.extent.start.offset, pre))
    if edits: _apply(path, src, edits)
    return n


# ================================================================ V73
def split_globals(path, flags):
    """`int flag = 0, n = 0;` at file scope: one declaration per name."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); by, edits = {}, []
    for c in tu.cursor.get_children():
        if c.kind == K.VAR_DECL and _mine(c, path): by.setdefault(c.extent.start.offset, []).append(c)
    for a, cs in by.items():
        if len(cs) < 2: continue
        base = re.sub(r"[*&\s]+$", "", src[a:cs[0].location.offset].decode(errors="replace"))
        if not re.fullmatch(r"[\w:\s<>]+", base): continue
        out, prev = [], a + len(base.encode())
        for c in cs:
            t = src[prev:c.extent.end.offset].decode(errors="replace"); i = t.index(c.spelling)
            out.append(f"{base} {re.sub(r'/[*].*?[*]/', '', t[:i], flags=re.S).strip().removeprefix(',').strip()}{t[i:]};"); prev = c.extent.end.offset
        edits.append((a, _semi_end(src, cs[-1].extent.end.offset), "\n".join(out)))
    if edits: _apply(path, src, edits)
    return len(edits)


def plain_blocks(path, flags):
    """`{ int i = 0; ... }` standing alone loses its braces when no name in it means something else in
    the function. A block that opens a Scope, or holds an object with a destructor, stays."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _bodies(tu, path):
        body = _body(f); count = {}
        for x, _ in _walk(f):
            if x.kind in (K.VAR_DECL, K.PARM_DECL): count[x.spelling] = count.get(x.spelling, 0) + 1
        for x, p in _walk(body):
            if x.kind != K.COMPOUND_STMT or p is None or p.kind != K.COMPOUND_STMT or x.hash == body.hash: continue
            vs = [v for s in _kids(x) if s.kind == K.DECL_STMT for v in _kids(s)]
            if any(v.kind != K.VAR_DECL or count.get(v.spelling, 0) != 1 or v.type.get_canonical().kind not in (*NUM, TK.POINTER, TK.BOOL, TK.CHAR_S) for v in vs): continue
            # (reading into one of them, `fread(&x, ...)`, needs the block: ordinary code keeps its variables in one)
            hs = {v.hash for v in vs}
            if re.search(r">>\s*topstack_in\d", _txt(src, x)): continue                 # V105: a second round of the rules: the block around `std::cin >> topstack_in1;` is ours
            if any(y.kind == K.UNARY_OPERATOR and _txt(src, y).startswith("&") and _strip(_kids(y)[0]).kind == K.DECL_REF_EXPR
                   and _strip(_kids(y)[0]).referenced is not None and _strip(_kids(y)[0]).referenced.hash in hs for y, _ in _walk(x)): continue
            a, e = x.extent.start.offset, x.extent.end.offset
            if any(a <= q < e for q, *_ in edits) or any(q <= a < r for q, r, _ in edits): continue
            edits += [(a, a + 1, ""), (e - 1, e, "")]
    if edits: _apply(path, src, edits)
    return len(edits) // 2


def same_casts(path, flags):
    """`(T*) p` of a p that is a T* already loses the cast."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for x, _ in _walk(tu.cursor):
        if x.kind != K.CSTYLE_CAST_EXPR or not _mine(x, path) or x.type.get_canonical().kind != TK.POINTER: continue
        k = _strip(_kids(x)[-1])
        if k.type.get_canonical().get_pointee().get_canonical() != x.type.get_canonical().get_pointee().get_canonical() or k.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.CALL_EXPR): continue
        t = _txt(src, x); c = t.index(")") + 1
        if not re.fullmatch(r"\(\s*(?:const\s+)?(?:struct\s+)?[\w:]+[\s*]*\)", t[:c]): continue
        edits.append((x.extent.start.offset, x.extent.start.offset + c, ""))
    if edits: _apply(path, src, edits)
    return len(edits)


def enum_ints(path, flags):
    """`enum Color { red, green };` becomes constants, and a Color an int. An enum with a chosen type,
    one that a function is overloaded on, or one inside a class or template stays."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); es, edits, done = {}, [], 0
    fns = {}
    for c in tu.cursor.get_children():
        if c.kind == K.FUNCTION_DECL and _mine(c, path): fns.setdefault(c.spelling, set()).add(c.type.get_canonical().spelling)
    over = " ".join(t for ts in fns.values() if len(ts) > 1 for t in ts)
    for c in tu.cursor.get_children():
        if c.kind != K.ENUM_DECL or not _mine(c, path) or not c.is_definition(): continue
        t = _txt(src, c); m = re.match(r"enum(\s+class|\s+struct)?\s*(\w*)\s*\{", t)
        if not m or (m[2] and re.search(rf"\b{m[2]}\b", over)): continue
        es[c.get_usr()] = (c, m)
    # one whose type nothing has is a list of constants already, which ordinary code may name
    used = {x.type.get_canonical().get_declaration().get_usr() for x, _ in _walk(tu.cursor) if x.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and x.type.get_canonical().kind == TK.ENUM}
    used |= {f.result_type.get_canonical().get_declaration().get_usr() for f in _fns(tu, path) if f.result_type.get_canonical().kind == TK.ENUM}
    # V77: ... unless a function of a C program names one of them: the checked code reads a constant, not an enumerator
    import old_c
    if old_c.brought: used |= {x.referenced.semantic_parent.get_usr() for f in _fns(tu, path) for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.ENUM_CONSTANT_DECL}
    es = {u: v for u, v in es.items() if u in used}
    if not es: return 0
    tds = {}
    for c in tu.cursor.get_children():
        if c.kind == K.TYPEDEF_DECL and _mine(c, path):
            d = c.underlying_typedef_type.get_canonical().get_declaration()
            if d.get_usr() in es: tds[c.spelling] = (c, d.get_usr())
    starts = {}
    for u, (c, m) in es.items():
        cls = bool(m[1]); names = "".join(f"static const int {m[2] + '_' if cls else ''}{k.spelling} = {k.enum_value};\n" for k in _kids(c) if k.kind == K.ENUM_CONSTANT_DECL)
        a, e = c.extent.start.offset, _semi_end(src, c.extent.end.offset); tail = src[c.extent.end.offset:e].decode(errors="replace").strip(" ;\n")
        td = [n for n, (d, w) in tds.items() if w == u and d.extent.start.offset <= a and d.extent.end.offset >= c.extent.end.offset]
        if td: a = tds[td[0]][0].extent.start.offset; e = src.find(b";", c.extent.end.offset) + 1; tail = src[c.extent.end.offset:e - 1].decode(errors="replace").replace(td[0], "", 1).strip()
        if tail: names += f"static int {tail};\n"
        starts[u] = (a, e); edits.append((a, e, names)); done += 1
    for n, (d, u) in tds.items():
        a, e = d.extent.start.offset, _semi_end(src, d.extent.end.offset)
        if not (starts[u][0] <= a < starts[u][1]): edits.append((a, e, ""))
    inside = lambda o: any(a <= o < e for a, e, _ in edits[:done] ) or any(a <= o < e for a, e, _ in edits)
    toks = [t for t in tu.cursor.get_tokens() if t.kind != cl.TokenKind.COMMENT]
    byname = {m[2]: (u, bool(m[1])) for u, (c, m) in es.items() if m[2]}
    base = list(edits)
    for i, t in enumerate(toks):
        o = t.extent.start.offset
        if t.spelling not in byname and t.spelling not in tds or any(a <= o < e for a, e, _ in base): continue
        if i and toks[i - 1].spelling in (".", "->"): continue
        if i + 1 < len(toks) and toks[i + 1].spelling == "::":
            if t.spelling not in byname: return 0
            k = toks[i + 2]; edits.append((o, k.extent.end.offset, (t.spelling + "_" if byname[t.spelling][1] else "") + k.spelling)); continue
        a = toks[i - 1].extent.start.offset if i and toks[i - 1].spelling == "enum" else o
        edits.append((a, t.extent.end.offset, "int"))
    _apply(path, src, edits)
    return done


def end_returns(path, flags):
    """A function with a result whose last statement is an if or a loop gets `return 0;` after it. C and C++
    leave it undefined what a caller gets there, so no program that works reaches it."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _bodies(tu, path):
        t = f.result_type.get_canonical()
        if f.spelling == "main" or t.kind not in (*NUM, TK.POINTER, TK.BOOL, TK.CHAR_S): continue
        ks = _kids(_body(f))
        def ends(x):                                # every way through x returns
            if x.kind == K.COMPOUND_STMT: return bool(_kids(x)) and ends(_kids(x)[-1])
            return x.kind == K.RETURN_STMT or x.kind == K.IF_STMT and len(_kids(x)) == 3 and ends(_kids(x)[1]) and ends(_kids(x)[2])
        if not ks or ends(ks[-1]): continue
        o = _body(f).extent.end.offset - 1; c = ks[-1]
        while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(c)) == 1: c = _kids(c)[0]
        if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash:      # V78: `search(p->next, v); }`: the return was forgotten
            print(f"  {f.spelling} ends in a call of itself whose result it does not return: it is returned now, which is what it does as compiled without this")
            edits.append((c.extent.start.offset, c.extent.start.offset, "return ")); continue
        edits.append((o, o, f"    return {zero(t)};\n"))
    if edits: _apply(path, src, edits)
    return len(edits)


def zero_pointers(path, flags):
    """`p = 0`, `p == 0` and `return 0` where a pointer is meant say nullptr."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = set()
    for x, _ in _walk(tu.cursor):
        if x.kind != K.UNEXPOSED_EXPR or not _mine(x, path) or x.type.get_canonical().kind != TK.POINTER: continue
        if _txt(src, x).strip() == "0": edits.add((x.extent.start.offset, x.extent.end.offset, "nullptr"))
    if edits: _apply(path, src, sorted(edits))
    return len(edits)


def local_fields(path, flags):
    """A local struct used only as `s.f` becomes one variable per field."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    for f in _bodies(tu, path):
        parent = {x.hash: p for x, p in _walk(_body(f))}
        for v, p in _walk(_body(f)):
            if v.kind != K.VAR_DECL or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or v.type.get_canonical().kind != TK.RECORD: continue
            r = v.type.get_canonical().get_declaration()
            if not _mine(r, path) or any(k.kind != K.FIELD_DECL for k in _kids(r) if k.kind != K.STRUCT_DECL) or v.storage_class == cl.StorageClass.STATIC: continue
            if [x for x in _kids(v) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.CALL_EXPR)] or "{" in _txt(src, v) or "=" in _txt(src, v): continue
            fields = _kids(r)
            if not all(k.type.get_canonical().kind in (*NUM, TK.POINTER, TK.BOOL, TK.CHAR_S) for k in fields): continue
            uses = [x for x, _ in _walk(_body(f)) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
            ms = []
            for x in uses:
                q = parent.get(x.hash)
                while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q = parent.get(q.hash)
                if q is None or q.kind != K.MEMBER_REF_EXPR or q.referenced is None or q.referenced.kind != K.FIELD_DECL: break
                ms.append(q)
            text = src.decode(errors="replace")
            if len(ms) != len(uses) or not ms or any(re.search(rf"\b{v.spelling}_{k.spelling}\b", text) for k in fields): continue
            ind = _indent_at(src, p.extent.start.offset); used = {m.spelling for m in ms}
            def start(k):
                e = [x for x in _kids(k) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
                return _txt(src, e[-1]) if e and k.type.get_canonical().kind != TK.CONSTANTARRAY else zero(k.type)
            edits.append((p.extent.start.offset, _semi_end(src, p.extent.end.offset), f"\n{ind}".join(f"{_ty(k.type)} {v.spelling}_{k.spelling} = {start(k)};" for k in fields if k.spelling in used)))
            edits += [(m.extent.start.offset, m.extent.end.offset, f"{v.spelling}_{m.spelling}") for m in ms]; n += 1
    if edits: _apply(path, src, edits)
    return n


def rec_loops(path, flags):
    """In a recursive function, `while (p != nullptr) {` becomes `while (true) { if (!(p != nullptr)) { break; }`:
    the checked code loads such a pointer again before each statement, which a loop's own test is not."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _bodies(tu, path):
        if f.spelling in ("main", ROOT) or not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash for x, _ in _walk(_body(f))): continue
        for w, _ in _walk(_body(f)):
            if w.kind != K.WHILE_STMT: continue
            c, b = _kids(w)[0], _kids(w)[-1]
            if b.kind != K.COMPOUND_STMT or not any(x.kind == K.DECL_REF_EXPR and x.type.get_canonical().kind == TK.POINTER for x, _ in _walk(c)): continue
            ind = _indent_at(src, w.extent.start.offset); o = b.extent.start.offset + 1
            edits += [(c.extent.start.offset, c.extent.end.offset, "true"), (o, o, f"\n{ind}    if (!({_txt(src, c)})) {{ break; }}")]
    if edits: _apply(path, src, edits)
    return len(edits) // 2


def cond_calls(path, flags):
    """`if (!f(x) && !f(y))`, f a function of the file with a number for a result: each call runs as a statement."""
    import array_rewrites as ar
    def heavy(u): return {f.canonical.hash for f in u.fns if f.result_type.get_canonical().kind in NUM or f.result_type.get_canonical().kind == TK.BOOL and any('basic_string' in a.type.get_canonical().spelling or 'topstack::' in a.type.get_canonical().spelling for a in f.get_arguments())}
    return ar.open_conditions(path, flags, heavy)


def shift_counts(path, flags):
    """`1 << n` becomes `1 << (n & 31)` (63 for a 64-bit value): the same for every count C++ defines."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for x, _ in _walk(tu.cursor):
        if x.kind not in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) or not _mine(x, path) or _op(x) not in ("<<", ">>"): continue
        a, b = _kids(x)
        w = {4: 31, 8: 63}.get(a.type.get_canonical().get_size()); t = _txt(src, b)
        if w is None or a.type.get_canonical().kind not in NUM or _strip(b).kind == K.INTEGER_LITERAL or re.search(rf"&\s*{w}\)?$", t): continue
        edits += [(b.extent.start.offset, b.extent.start.offset, "(("), (b.extent.end.offset, b.extent.end.offset, f") & {w})")]
    if edits: _apply(path, src, edits)
    return len(edits) // 2


def bool_ints(path, flags):
    """A comparison used as a number (`(a > b) ^ d`, `n = !d`) says `(a > b ? 1 : 0)`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for x, _ in _walk(tu.cursor):
        if x.kind != K.UNEXPOSED_EXPR or not _mine(x, path) or x.type.get_canonical().kind not in (TK.INT, TK.LONG, TK.UINT): continue
        ks = _kids(x)
        if len(ks) != 1 or ks[0].type.get_canonical().kind != TK.BOOL: continue
        k = _strip(ks[0])
        if not (k.kind in (K.DECL_REF_EXPR, K.CALL_EXPR, K.MEMBER_REF_EXPR) and _txt(src, k) not in ("true", "false") or k.kind == K.UNARY_OPERATOR and _txt(src, k).startswith("!") or _op(k) in ("<", ">", "<=", ">=", "==", "!=", "&&", "||")): continue
        a, e = x.extent.start.offset, x.extent.end.offset
        if any(p <= a < q for p, q, _ in edits): continue
        edits.append((a, e, f"({_txt(src, k)} ? 1 : 0)"))
    if edits: _apply(path, src, edits)
    return len(edits)


def byte_vars(path, flags):
    """An `unsigned char` counter becomes an int kept below 256."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    parent = {x.hash: p for x, p in _walk(tu.cursor)}
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or v.type.get_canonical().kind != TK.UCHAR: continue
        t = _txt(src, v)
        if t.count("unsigned char") != 1 or (p is not None and p.kind == K.DECL_STMT and len(_kids(p)) != 1): continue
        ed = [(v.extent.start.offset + t.encode().index(b"unsigned char"), v.extent.start.offset + t.encode().index(b"unsigned char") + 13, "int")]
        def low(e): return [(e.extent.start.offset, e.extent.start.offset, "(("), (e.extent.end.offset, e.extent.end.offset, ") & 255)")]
        init = [x for x in _kids(v) if x.kind != K.TYPE_REF]
        if init: ed += low(init[-1])
        ok = True
        for x, _ in _walk(tu.cursor):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.canonical.hash != v.canonical.hash: continue
            q, c = parent.get(x.hash), x
            while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): c, q = q, parent.get(q.hash)
            if q is None or q.kind in (K.CALL_EXPR, K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR): ok = False; break
            if _op(q) == "=" and _kids(q)[0].hash == c.hash: ed += low(_kids(q)[1])
        if ok: edits += ed; n += 1
    if edits: _apply(path, src, sorted(set(edits)))
    return n


def plain_typedefs(path, flags):
    """`typedef struct node HANDLE;` and `typedef quad_struct* QuadTree;`: each use says the struct's own name."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); tds, edits = {}, []
    for c in tu.cursor.get_children():
        if c.kind != K.TYPEDEF_DECL or not _mine(c, path): continue
        t = _txt(src, c); m = re.fullmatch(r"typedef\s+(?:struct\s+)?(\w+)\s*(\**)\s*(\w+)", t.strip().rstrip(";").strip())
        u = c.underlying_typedef_type.get_canonical(); r = u.get_pointee().get_canonical() if m and m[2] else u
        if not m or len(m[2]) > 1 or r.kind != TK.RECORD or not _mine(r.get_declaration(), path) or m[1] != r.get_declaration().spelling or m[3] == m[1]: continue
        tds[c.spelling] = m[1] + (" *" if m[2] else ""); edits.append((c.extent.start.offset, _semi_end(src, c.extent.end.offset), ""))
    if not tds: return 0
    base = list(edits); toks = [t for t in tu.cursor.get_tokens() if t.kind != cl.TokenKind.COMMENT]
    if any(c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and _mine(c, path) and c.spelling in tds for c, _ in _walk(tu.cursor)): return 0
    for i, t in enumerate(toks):
        if t.kind != cl.TokenKind.IDENTIFIER or t.spelling not in tds or any(a <= t.extent.start.offset < e for a, e, _ in base): continue
        r = tds[t.spelling]
        if r.endswith("*") and (i and toks[i - 1].spelling == "const" or i + 1 < len(toks) and toks[i + 1].spelling == "const"): return 0
        edits.append((t.extent.start.offset, t.extent.end.offset, r))
        if r.endswith("*"):                                  # `QuadTree a, b;`: the second name needs its own star
            d, j = 0, i + 1
            while j < len(toks) and toks[j].spelling not in (";", "{"):
                w = toks[j].spelling; d += (w in "([") - (w in ")]") if len(w) == 1 else 0
                if d < 0: break
                if w == "," and not d and not (toks[j + 1].spelling in ("const", "struct", "int", "unsigned", "long", "float", "double", "char", "bool") or toks[j + 1].spelling in tds) \
                        and toks[j + 1].kind == cl.TokenKind.IDENTIFIER and toks[j + 2].spelling in (",", ";", "="): edits.append((toks[j + 1].extent.start.offset, toks[j + 1].extent.start.offset, "*"))
                j += 1
    _apply(path, src, edits)
    return len(tds)


def sink_decls(path, flags):
    """In a recursive function, a pointer that starts at null and is used in one inner block only is declared
    in that block: a pointer that no recursive call can meet needs no loading again."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits, n = [], 0
    for f in _bodies(tu, path):
        body = _body(f)
        if f.spelling in ("main", ROOT) or not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash for x, _ in _walk(body)): continue
        up = {x.hash: p for x, p in _walk(body)}
        for d, p in _walk(body):
            if d.kind != K.DECL_STMT or len(_kids(d)) != 1 or _kids(d)[0].kind != K.VAR_DECL: continue
            v = _kids(d)[0]
            if v.type.get_canonical().kind != TK.POINTER or not re.search(r"=\s*nullptr\s*$", _txt(src, v)): continue
            chains = []
            for x, _ in _walk(body):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
                c, y = [], x
                while y is not None and y.hash != (p.hash if p is not None else body.hash): c.append(y); y = up.get(y.hash)
                chains.append(c[::-1])
            if not chains: continue
            common = []
            for ys in zip(*chains):
                if len({y.hash for y in ys}) != 1: break
                common.append(ys[0])
            loop = next((i for i, y in enumerate(common) if y.kind in LOOPS or y.kind == K.LAMBDA_EXPR), len(common))
            blk = next((y for y in reversed(common[:loop]) if y.kind == K.COMPOUND_STMT), None)
            if blk is None: continue
            o = blk.extent.start.offset + 1; ind = _indent_at(src, blk.extent.start.offset)
            edits += [(d.extent.start.offset, _semi_end(src, d.extent.end.offset), ""), (o, o, f"\n{ind}    {_txt(src, d).strip().rstrip(';')};")]; n += 1
    if edits: _apply(path, src, edits)
    return n


def unused_functions(path, flags):
    """In a file with main, a function that nothing main runs can reach goes, declarations too."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); every = [c for c in tu.cursor.get_children() if c.kind == K.FUNCTION_DECL and _mine(c, path)]
    if not any(c.spelling == "main" and c.is_definition() for c in every): return 0
    by, refs = {}, {}
    for c in every: by.setdefault(c.canonical.hash, []).append(c)
    def names(x): return {y.referenced.canonical.hash for y, _ in _walk(x) if y.kind in (K.DECL_REF_EXPR, K.CALL_EXPR, K.OVERLOADED_DECL_REF) and y.referenced is not None and y.referenced.canonical.hash in by}
    if any(y.kind == K.OVERLOADED_DECL_REF for y, _ in _walk(tu.cursor) if y.location.file and _mine(y, path)): return 0
    for h, cs in by.items():
        refs[h] = set().union(*(names(c) for c in cs)) - {h}
    live = {h for h, cs in by.items() if cs[0].spelling == "main" or cs[0].spelling.startswith("operator") or cs[0].semantic_parent.kind != K.TRANSLATION_UNIT}
    for c in tu.cursor.get_children():
        if c.kind != K.FUNCTION_DECL and _mine(c, path): live |= names(c)
    # a name that means several functions, a library's among them: compilers differ in which one a call takes
    count = {}
    for c in tu.cursor.get_children():
        for f in ([c] if c.kind in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE) else [g for g in c.get_children() if g.kind == K.FUNCTION_DECL] if c.kind in (K.LINKAGE_SPEC, K.UNEXPOSED_DECL) else []): count.setdefault(f.spelling, set()).add(f.canonical.hash)
    live |= {h for h, cs in by.items() if len(count.get(cs[0].spelling, ())) > 1}
    todo = list(live)
    while todo:
        for g in refs[todo.pop()]:
            if g not in live: live.add(g); todo.append(g)
    dead = [c for h, cs in by.items() if h not in live for c in cs]
    if not dead: return 0
    edits = []
    for c in dead:
        a, e = c.extent.start.offset, c.extent.end.offset if c.is_definition() else _semi_end(src, c.extent.end.offset)
        if not c.is_definition() and src[a:e].count(b";") != 1: continue
        # the comment right above it goes too
        m = re.search(rb"(?:(?:[ \t]*//[^\n]*\n)+|/\*(?:(?!\*/).)*\*/[ \t]*\n)[ \t]*\Z", src[:a], re.S) if c.is_definition() else None
        edits.append((m.start() if m else a, e, ""))
    edits.sort(); keep = []
    for x in edits:
        if not keep or x[0] >= keep[-1][1]: keep.append(x)
    _apply(path, src, keep)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    ns = sorted({c.spelling for c in dead if c.is_definition()})
    if ns: print("  dropped functions that nothing calls: " + ", ".join(ns))
    return len(ns) or 1


def out_params(path, flags):
    """`void f(long* n) { *n = 3; }` called as `f(&k)` becomes `void f(long& n) { n = 3; }` called as `f(k)`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    import public_names
    src = path.read_bytes(); every = [c for c, _ in _walk(tu.cursor) if c.kind == K.FUNCTION_DECL and _mine(c, path)]            # V105: in a namespace too
    fns = {f.canonical.hash: f for f in _fns(tu, path) if f.kind == K.FUNCTION_DECL and f.spelling != "main" and not public_names.keeps(f)}
    protos = {}
    for c in every: protos.setdefault(c.canonical.hash, []).append(c)
    up = {x.hash: p for x, p in _walk(tu.cursor)}
    def real(x):
        p = up.get(x.hash)
        while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): x, p = p, up.get(p.hash)
        return x, p
    good = {}
    for h, f in fns.items():
        for i, q in enumerate(f.get_arguments()):
            t = q.type.get_canonical()
            if t.kind == TK.POINTER and t.get_pointee().get_canonical().kind in NUM and not t.get_pointee().is_const_qualified() and q.type.kind == TK.POINTER: good[(h, i)] = q
    byq = {}
    for (h, i), q in good.items(): byq[q.hash] = (h, i)
    uses, calls, bad, passed = {}, {}, set(), {}
    for x, _ in _walk(tu.cursor):
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in byq:
            k = byq[x.referenced.hash]; c, p = real(x)
            if p is not None and p.kind == K.UNARY_OPERATOR and _txt(src, p).startswith("*"): uses.setdefault(k, []).append(p)
            elif p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.canonical.hash in fns: passed.setdefault(k, []).append((p, c))
            else: bad.add(k)
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in fns: calls.setdefault(x.referenced.canonical.hash, []).append(x)
        elif x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash in fns:
            c, p = real(x)
            if p is None or p.kind != K.CALL_EXPR or _kids(p)[0].hash != c.hash: bad |= {k for k in good if k[0] == x.referenced.canonical.hash}
    def addr(a):
        a = _strip(a); return a if a.kind == K.UNARY_OPERATOR and _txt(src, a).startswith("&") else None
    live = {k for k in good if k not in bad and (k in uses or k in passed)}
    grow = True
    while grow:
        grow = False
        for k in list(live):
            ok = bool(calls.get(k[0]))
            for c in calls.get(k[0], []):
                a = list(c.get_arguments())[k[1]]
                if addr(a) is None and not (_strip(a).kind == K.DECL_REF_EXPR and _strip(a).referenced is not None and byq.get(_strip(a).referenced.hash) in live): ok = False
                if addr(a) is not None and _kids(addr(a))[0].type.get_canonical() != good[k].type.get_canonical().get_pointee().get_canonical(): ok = False
            for c, a in passed.get(k, []):
                j = next((j for j, z in enumerate(c.get_arguments()) if z.extent == a.extent), None)
                if j is None or (c.referenced.canonical.hash, j) not in live: ok = False
            if not ok: live.discard(k); grow = True
    if not live: return 0
    edits = set()
    for k in live:
        for c in protos[k[0]]:
            q = list(c.get_arguments())[k[1]]; t = _txt(src, q); j = t.index("*")
            edits.add((q.extent.start.offset + len(t[:j].encode()), q.extent.start.offset + len(t[:j].encode()) + 1, "&"))
        for p in uses.get(k, []): edits.add((p.extent.start.offset, p.extent.end.offset, good[k].spelling))
        for c in calls[k[0]]:
            a = addr(list(c.get_arguments())[k[1]])
            if a is not None: edits.add((a.extent.start.offset, a.extent.end.offset, _txt(src, _kids(a)[0])))
    _apply(path, src, sorted(edits))
    return len(live)


_SIZES = {"char": 1, "signed char": 1, "unsigned char": 1, "bool": 1, "short": 2, "unsigned short": 2, "int": 4, "unsigned": 4, "unsigned int": 4, "float": 4, "double": 8,
          "long": 8, "unsigned long": 8, "long long": 8, "unsigned long long": 8, "size_t": 8, "std::size_t": 8}


def malloc_sizes(path, flags):
    """`(int*)malloc(sizeof(unsigned int*) * rows)` becomes `(int*)malloc((rows * 2) * sizeof(int))`: as many
    elements as it did make room for, in the form the later passes read. Also `a * sizeof(T) * b`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    size = dict(_SIZES)
    for c in tu.cursor.get_children():
        if _mine(c, path) and c.kind in (K.STRUCT_DECL, K.TYPEDEF_DECL) and c.type.get_canonical().get_size() > 0: size[c.spelling] = size["struct " + c.spelling] = c.type.get_canonical().get_size()
    def factors(x):
        x = _strip(x)
        while x.kind == K.CXX_STATIC_CAST_EXPR and _kids(x): x = _strip(_kids(x)[-1])
        return [z for k in _kids(x) for z in factors(k)] if _op(x) == "*" else [x]
    for x, p in _walk(tu.cursor):
        if x.kind != K.CSTYLE_CAST_EXPR or not _mine(x, path) or x.type.get_canonical().kind != TK.POINTER: continue
        c = _strip(_kids(x)[-1])
        if c.kind != K.CALL_EXPR or c.spelling not in ("malloc", "calloc"): continue
        T = x.type.get_canonical().get_pointee().get_canonical(); m = re.match(r"\(\s*(?:struct\s+)?(.+?)\s*\*\s*\)", _txt(src, x), re.S)
        if not m or T.get_size() <= 0 or T.kind == TK.POINTER: continue
        a = list(c.get_arguments()); fs = [f for y in a for f in factors(y)]; so, rest, bad = [], [], False
        for f in fs:
            t = re.sub(r"\s+", " ", _txt(src, f).strip()); q = re.fullmatch(r"sizeof ?\(? ?(.+?) ?\)?", t)
            if not q: rest.append(t if re.fullmatch(r"(?:\w|\.|->|\[\w+\])+", t) else f"({t})"); continue
            u = q[1].strip()
            z = 8 if u.endswith("*") else size.get(u)
            if z is None: bad = True; break
            so.append((u, z))
        if bad or len(so) != 1 or not rest or so[0][1] % T.get_size(): continue
        k = so[0][1] // T.get_size(); u = re.sub(r"^struct ", "", so[0][0])
        if c.spelling == "calloc" and len(rest) == 1 and k == 1: continue
        if k == 1 and u == m[1].strip() and len(rest) == 1 and re.search(r"\*\s*sizeof[^*]*$", _txt(src, a[0])): continue
        n = " * ".join(rest + ([str(k)] if k > 1 else []))
        if len(rest) + (k > 1) > 1: n = f"({n})"
        call = f"malloc({n} * sizeof({m[1]}))" if c.spelling == "malloc" else f"calloc({n}, sizeof({m[1]}))"
        if call == _txt(src, c): continue
        edits.append((c.extent.start.offset, c.extent.end.offset, call))
    if edits: _apply(path, src, edits)
    return len(edits)


def _null_exit(src, x, up):
    """The `if (x == NULL) { ... exit(1); }` that x stands in, when that test is all it does."""
    a, q = x, up(x)
    while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): a, q = q, up(q)
    if q is None or q.kind == K.IF_STMT or not (_op(q) == "==" and any(_is_null(_strip(k)) for k in _kids(q)) or q.kind == K.UNARY_OPERATOR and _txt(src, q).startswith("!")): return None
    a, q = q, up(q)
    while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): a, q = q, up(q)
    if q is None or q.kind != K.IF_STMT or _kids(q)[0].hash != a.hash or len(_kids(q)) != 2: return None
    b = _kids(q)[1]; last = _kids(b)[-1] if b.kind == K.COMPOUND_STMT and _kids(b) else b
    return q if last.kind == K.RETURN_STMT or last.kind == K.CALL_EXPR and last.spelling in ("exit", "abort") else None


def root_floats(path, flags):
    """The root takes whole numbers only: a float or double that main hands it goes through a variable that
    ordinary code keeps, and the root reads it into a local first."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fns = _fns(tu, path)
    m, root = (next((f for f in fns if f.spelling == n), None) for n in ("main", ROOT))
    if m is None or root is None: return 0
    ps = list(root.get_arguments()); fl = [i for i, q in enumerate(ps) if q.type.get_canonical().kind in (TK.FLOAT, TK.DOUBLE)]
    calls = [(x, p) for x, p in _walk(tu.cursor) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling == ROOT]
    if not fl or len(calls) != 1 or calls[0][1].kind != K.COMPOUND_STMT or any(c.kind == K.FUNCTION_DECL and c.spelling == ROOT and not c.is_definition() for c in tu.cursor.get_children()): return 0
    c = calls[0][0]; a = list(c.get_arguments()); ind = _indent_at(src, c.extent.start.offset)
    keep = [i for i in range(len(ps)) if i not in fl]
    fns_, sets, reads = "", "", ""
    for i in fl:
        t, n = NUM[ps[i].type.get_canonical().kind], ps[i].spelling
        fns_ += f"static {t}& topstack_in_{n}(const char* = nullptr) {{ static {t} x = {zero(ps[i].type)}; return x; }}\n"
        sets += f"topstack_in_{n}() = {_txt(src, a[i])};\n{ind}"
        reads += f"\n    {t} {n} = {zero(ps[i].type)};\n    {n} = topstack_in_{n}();"
    b = _body(root); first = next((s for s in _kids(b) if "topstack::Scope" in _txt(src, s)), None)
    o = _semi_end(src, first.extent.end.offset) if first is not None else b.extent.start.offset + 1
    lp = src.index(b"(", root.location.offset); rp = src.rfind(b")", lp, b.extent.start.offset)
    edits = [(root.extent.start.offset, root.extent.start.offset, fns_ + "\n"), (lp + 1, rp, ", ".join(_txt(src, ps[i]) for i in keep)), (o, o, reads),
             (c.extent.start.offset, c.extent.end.offset, sets + f"{ROOT}({', '.join(_txt(src, a[i]) for i in keep)})")]
    _apply(path, src, edits)
    return len(fl)


def inner_assigns(path, flags):
    """`s += i == (j = n / i) ? 0 : j;` becomes `j = n / i; s += i == (j) ? 0 : j;`. The assignment always runs,
    and every other use of j in the statement comes after it (in a branch of the ?: whose test it is in)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            scan = _kids(st)[0] if st.kind == K.IF_STMT else st
            if st.kind in LOOPS or st.kind in (K.COMPOUND_STMT, K.SWITCH_STMT, K.CASE_STMT, K.DEFAULT_STMT, K.LABEL_STMT) or st.kind != K.IF_STMT and _has_block(st): continue
            up = {x.hash: p for x, p in _walk(scan)}
            hits = [x for x, _ in _walk(scan) if _op(x) == "=" and x.hash != _strip(scan).hash and _strip(_kids(x)[0]).kind == K.DECL_REF_EXPR]
            if len(hits) != 1: continue
            x = hits[0]; v = _strip(_kids(x)[0]).referenced
            if v is None or v.kind not in (K.VAR_DECL, K.PARM_DECL) or v.type.get_canonical().kind not in (*NUM, TK.POINTER): continue
            if any(y.kind in (K.CALL_EXPR, K.LAMBDA_EXPR) or y.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or y.kind == K.UNARY_OPERATOR and re.match(r"(\+\+|--)|.*(\+\+|--)$", _txt(src, y)) for y, _ in _walk(x)): continue
            y, tern, bad = x, None, False
            while y.hash != scan.hash:
                p = up.get(y.hash)
                if p is None: bad = True; break
                if p.kind == K.CONDITIONAL_OPERATOR and _kids(p)[0].hash == y.hash: tern = tern or p
                elif p.kind == K.CONDITIONAL_OPERATOR or _op(p) in ("&&", "||") and _kids(p)[1].hash == y.hash or p.kind == K.LAMBDA_EXPR: bad = True; break
                y = p
            if bad: continue
            inside = {z.hash for z, _ in _walk(x)}; after = {z.hash for k in _kids(tern)[1:] for z, _ in _walk(k)} if tern is not None else set()
            others = [z for z, _ in _walk(scan) if z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash == v.hash and z.hash not in inside]
            if any(z.hash not in after for z in others): continue
            # nothing the value reads may change before it in the statement
            reads = {z.referenced.hash for z, _ in _walk(_kids(x)[1]) if z.kind == K.DECL_REF_EXPR and z.referenced is not None}
            if any(z.kind == K.UNARY_OPERATOR and re.search(r"\+\+|--", _txt(src, z)) or z.kind == K.CALL_EXPR and z.hash not in inside for z, _ in _walk(scan)): continue
            if st.kind != K.IF_STMT and _strip(scan).kind == K.COMPOUND_ASSIGNMENT_OPERATOR and any(z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash in reads for z, _ in _walk(_kids(_strip(scan))[0])): continue
            a = st.extent.start.offset
            edits += [(a, a, _txt(src, x) + ";\n" + _indent_at(src, a)), (x.extent.start.offset, x.extent.end.offset, v.spelling)]
    if edits: _apply(path, src, edits)
    return len(edits) // 2


_NUMBERS = {"pi": "3.141592653589793", "e": "2.718281828459045", "sqrt2": "1.4142135623730951", "sqrt3": "1.7320508075688772", "ln2": "0.6931471805599453",
            "ln10": "2.302585092994046", "log2e": "1.4426950408889634", "log10e": "0.4342944819032518", "phi": "1.618033988749895", "inv_pi": "0.3183098861837907"}


def named_numbers(path, flags):
    """`std::numbers::pi` is written out."""
    t = path.read_text(errors="surrogateescape")
    new, n = re.subn(r"\bstd::numbers::(\w+)\b(?!\s*[<:])", lambda m: _NUMBERS.get(m[1], m[0]), t)
    if new == t: return 0
    path.write_text(new, errors="surrogateescape"); return n


def struct_then_vars(path, flags):
    """V75: `struct node { ... } *head, *tmp;` is the struct, and then the variables."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for s, p in _walk(tu.cursor):
        if s.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not s.is_definition() or not _mine(s, path) or not re.fullmatch(r"\w+", s.spelling or "") or p.kind != K.TRANSLATION_UNIT: continue
        e = s.extent.end.offset; z = src.find(b";", e); rest = src[e:z].decode(errors="replace")
        head = src[:s.extent.start.offset].rsplit(b"\n", 1)[-1].strip()
        if z < 0 or not rest.strip() or re.search(r"[(){}=]", rest) or head: continue
        vs = [x.strip() for x in rest.split(",")]
        if not all(re.fullmatch(r"\**\s*\w+\s*(\[[^\]]*\]\s*)*", re.sub(r"^\*\s+", "*", v)) for v in vs): continue
        edits.append((e, z + 1, ";\n" + "\n".join(f"{s.spelling} {re.sub(r'^([*]+) *', chr(92) + '1', v)};" for v in vs)))
    if not edits: return 0
    _apply(path, src, edits)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)

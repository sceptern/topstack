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
from certify_rewrites import K, ROOT, _parse, _fns, _walk, _kids, _strip, _txt, _apply, _semi_end, _indent_at, _body, _mine, _tmp, _stmt_lists, _in_lambda, _has_block, _is_null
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
        a, b, e = c.extent.start.offset, s.extent.end.offset, _semi_end(src, c.extent.end.offset)
        if src[b:e].strip().rstrip(b";").strip() != c.spelling.encode(): continue             # (`} X, *XP;` stays)
        edits += [(a, a + m.end() - 1, f"struct {c.spelling} "), (b, e, ";")]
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
            return f"{v.spelling}.clear();\n{ind}int {n} = static_cast<int>({m[1]});\n{ind}for (int {k} = 0; {k} < {n}; {k}++) {{\n{ind}    if (!{v.spelling}.push({name}{{}})) {_ret_of(f)}\n{ind}}}"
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
                        and not (i + 1 < len(ks) and ks[i + 1].kind == K.RETURN_STMT):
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
    for f in _fns(tu, path):
        if f.spelling == "main": continue
        for blk, _ in _walk(_body(f)):
            if blk.kind != K.COMPOUND_STMT: continue
            for st in _kids(blk):
                x = _strip(st)
                if _op(x) == "=": x = _strip(_kids(x)[1])
                if x.kind != K.CALL_EXPR or x.spelling not in ("fprintf", "printf") or x.referenced is None or _mine(x.referenced, path): continue
                ind, pre = _indent_at(src, st.extent.start.offset), ""
                for a in list(x.get_arguments())[2 if x.spelling == "fprintf" else 1:]:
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
    gl = {v.spelling for v in tu.cursor.get_children() if v.kind == K.VAR_DECL and _mine(v, path)}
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
    for f in _fns(tu, path):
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

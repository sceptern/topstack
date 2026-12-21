"""Rewrites that bring a converted program closer to the certified subset (V60).

Each pass parses the file again, edits its text and returns how many places it changed.
Every pass keeps the program's meaning; the converter builds and runs the result to check.

  do_while      `do { B } while (C);` -> `while (true) { B if (!(C)) break; }`
                (not when B has a continue: it would skip the test)
  null_flip     `if (p == nullptr) A else B` -> `if (p != nullptr) B else A`, so `p` is
                known non-null in the branch that uses it
  main_root     `int main() { ... return 0; }` -> `void topstack_main() { topstack::Scope s; ... }`
                plus `int main() { topstack_main(); return 0; }`: the checked code needs a
                void root, and its objects belong to the root's Scope
  globals       file-scope pointers become fields of one struct that topstack_main owns and
                passes by reference to the functions that use them (TopStack memory may not
                be reachable from a global)
  static        free functions other than main and the root get internal linkage
  escape        `T* f(...) { T* n = heap_new<T>(...); n->a = x; ...; return n; }` ->
                `{ topstack::Scope s; topstack::Escape<T> n(T{...}); return n; }`: the
                object then belongs to the caller's Scope (V59)
  bool_helpers  void functions that print or read become bool (returning true), and their
                calls made as statements become `if (!f(...)) return;` (or `return false;`):
                ordinary statements are allowed only in roots and bool helpers
  cout_args     `std::cout << a << n->v` copies each operand that is not a literal or a
                plain variable into a local first: an island may not read TopStack memory
"""
from __future__ import annotations
import re
from pathlib import Path
from clang import cindex as cl

K = cl.CursorKind
ROOT = "topstack_main"
GSTRUCT = "TopStackGlobals"
GVAR = "globals"


def _parse(path, flags):
    from topstack_heap_convert import parse
    tu, errs = parse(path, flags)
    return tu, errs


def _walk(c, parent=None):
    yield c, parent
    for x in c.get_children():
        yield from _walk(x, c)


def _mine(c, path):
    f = c.extent.start.file
    return f is not None and Path(f.name).resolve() == path.resolve()


def _kids(c): return list(c.get_children())


def _txt(src, c): return src[c.extent.start.offset:c.extent.end.offset].decode()


def _strip(c):
    while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(c)) == 1: c = _kids(c)[0]
    return c


def _apply(path, src, edits):
    """edits: (start, end, text); applied from the end so offsets stay right. An edit seen twice
    (a cursor reached by two paths) is applied once."""
    seen = set(); uniq = []
    for x in edits:
        if x not in seen: seen.add(x); uniq.append(x)
    edits = uniq
    order = {id(x): i for i, x in enumerate(edits)}
    for s, e, t in sorted(edits, key=lambda x: (x[0], x[1], order[id(x)]), reverse=True):
        src = src[:s] + t.encode() + src[e:]
    path.write_bytes(src)


def _semi_end(src, off):
    """The offset just after the `;` that ends a statement whose extent ends at off."""
    j = off
    while j < len(src) and src[j:j + 1] in (b" ", b"\t"): j += 1
    return j + 1 if src[j:j + 1] == b";" else off


def _fns(tu, path):
    return [c for c, _ in _walk(tu.cursor) if c.kind == K.FUNCTION_DECL and c.is_definition() and _mine(c, path)]


def _body(fn):
    return next((k for k in _kids(fn) if k.kind == K.COMPOUND_STMT), None)


def _is_null(e):
    e = _strip(e)
    if e.kind in (K.CXX_NULL_PTR_LITERAL_EXPR, K.GNU_NULL_EXPR): return True
    toks = [t.spelling for t in e.get_tokens()]
    return toks in (["NULL"], ["nullptr"], ["0"]) and e.type.kind in (cl.TypeKind.POINTER, cl.TypeKind.NULLPTR, cl.TypeKind.INT)


# ---------------------------------------------------------------- do_while

def do_while(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.DO_STMT or not _mine(c, path): continue
        body, cond = _kids(c)[0], _kids(c)[-1]
        if body.kind != K.COMPOUND_STMT: continue
        if any(x.kind == K.CONTINUE_STMT for x, _ in _walk(body)): continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue      # nested: next round
        inner = src[body.extent.start.offset + 1:body.extent.end.offset - 1].decode()
        end = _semi_end(src, c.extent.end.offset)
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        edits.append((c.extent.start.offset, end,
                      "while (true) {" + inner.rstrip() + f"\n{ind}    if (!({_txt(src, cond)})) break;\n{ind}}}"))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- null_flip

def _null_test(cond):
    """The pointer text p when cond is `p == nullptr`, `nullptr == p` or `!p`."""
    c = _strip(cond)
    if c.kind == K.BINARY_OPERATOR:
        a, b = _kids(c)
        toks = [t.spelling for t in c.get_tokens()]
        op_at = len(list(a.get_tokens()))
        if op_at < len(toks) and toks[op_at] == "==":
            if _is_null(b) and _strip(a).type.kind == cl.TypeKind.POINTER: return _strip(a)
            if _is_null(a) and _strip(b).type.kind == cl.TypeKind.POINTER: return _strip(b)
    if c.kind == K.UNARY_OPERATOR:
        toks = [t.spelling for t in c.get_tokens()]
        x = _strip(_kids(c)[0])
        if toks and toks[0] == "!" and x.type.kind == cl.TypeKind.POINTER: return x
    return None


def null_flip(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.IF_STMT or not _mine(c, path): continue
        ks = _kids(c)
        if len(ks) != 3: continue
        cond, then, els = ks
        if els.kind == K.IF_STMT or then.kind != K.COMPOUND_STMT or els.kind != K.COMPOUND_STMT: continue
        p = _null_test(cond)
        if p is None: continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        edits.append((cond.extent.start.offset, cond.extent.end.offset, f"{_txt(src, p)} != nullptr"))
        edits.append((then.extent.start.offset, then.extent.end.offset, _txt(src, els)))
        edits.append((els.extent.start.offset, els.extent.end.offset, _txt(src, then)))
    if edits: _apply(path, src, edits)
    return len(edits) // 3


# ---------------------------------------------------------------- main_root

def main_root(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    m = next((f for f in _fns(tu, path) if f.spelling == "main"), None)
    if m is None or any(k.kind == K.PARM_DECL for k in _kids(m)): return 0
    body = _body(m)
    rets = [x for x, _ in _walk(body) if x.kind == K.RETURN_STMT]
    for r in rets:
        v = [t.spelling for t in r.get_tokens()][1:]
        if v and v[-1] == ";": v = v[:-1]
        if v not in (["0"], ["EXIT_SUCCESS"]): return 0
    edits = [(m.extent.start.offset, body.extent.start.offset, f"void {ROOT}() ")]
    stmts = _kids(body)
    for r in rets:
        end = _semi_end(src, r.extent.end.offset)
        if stmts and r == stmts[-1]:
            ls = src.rfind(b"\n", 0, r.extent.start.offset) + 1
            edits.append((ls if src[ls:r.extent.start.offset].strip() == b"" else r.extent.start.offset, end, ""))
        else:
            edits.append((r.extent.start.offset, end, "return;"))
    edits.append((body.extent.start.offset + 1, body.extent.start.offset + 1, "\n    topstack::Scope topstack_scope;"))
    edits.append((m.extent.end.offset, m.extent.end.offset, f"\n\nint main() {{\n    {ROOT}();\n    return 0;\n}}"))
    _apply(path, src, edits)
    return 1


# ---------------------------------------------------------------- globals

def globals_struct(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    root = next((f for f in _fns(tu, path) if f.spelling == ROOT), None)
    if root is None: return 0
    gl = []
    for c in tu.cursor.get_children():
        if c.kind != K.VAR_DECL or not _mine(c, path): continue
        t = c.type.get_canonical()
        if t.kind != cl.TypeKind.POINTER or t.get_pointee().get_canonical().kind != cl.TypeKind.RECORD: continue
        init = [k for k in _kids(c) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        if init and not _is_null(init[-1]): continue
        if c.storage_class == cl.StorageClass.EXTERN: continue
        gl.append(c)
    if not gl: return 0
    names = {g.spelling for g in gl}
    fns = [f for f in _fns(tu, path) if f.spelling != "main"]
    uses, calls = {}, {}
    for f in fns:
        uses[f.spelling] = any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL
                               and x.referenced.semantic_parent is not None
                               and x.referenced.semantic_parent.kind == K.TRANSLATION_UNIT and x.spelling in names
                               for x, _ in _walk(f))
        calls[f.spelling] = {x.referenced.spelling for x, _ in _walk(f)
                             if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL}
    if sum(1 for f in fns if f.spelling == f.spelling) != len({f.spelling for f in fns}): return 0   # overloads
    need = {n for n, u in uses.items() if u}
    changed = True
    while changed:
        changed = False
        for n, cs in calls.items():
            if n not in need and cs & need: need.add(n); changed = True
    if ROOT not in need: return 0
    # every use of a global outside these functions (main's wrapper, other globals) stops it
    for x, _ in _walk(tu.cursor):
        if x.kind == K.DECL_REF_EXPR and x.spelling in names and x.referenced is not None and x.referenced in gl:
            f = x.semantic_parent
            owner = next((g for g in fns if g.extent.start.offset <= x.extent.start.offset < g.extent.end.offset), None)
            if owner is None or owner.spelling not in need: return 0
    edits = []
    fields = "".join(f"    {g.type.spelling.replace('struct ', '')} {g.spelling} = nullptr;\n" for g in gl)
    first = min(gl, key=lambda g: g.extent.start.offset)
    groups = {}
    for g in gl:
        groups.setdefault(g.extent.start.offset, []).append(g)
    for start, gs in groups.items():
        decl = next((c for c in tu.cursor.get_children() if c.kind == K.VAR_DECL and c.extent.start.offset == start
                     and c.spelling not in names), None)
        if decl is not None: return 0                   # shares a declaration with a variable that stays
        end = _semi_end(src, max(g.extent.end.offset for g in gs))
        edits.append((start, end, f"struct {GSTRUCT} {{\n{fields}}};" if first in gs else ""))
    for f in fns:
        if f.spelling not in need: continue
        body = _body(f)
        if f.spelling == ROOT:
            at = src.find(b"topstack::Scope topstack_scope;", body.extent.start.offset, body.extent.end.offset)
            at = at + len(b"topstack::Scope topstack_scope;") if at >= 0 else body.extent.start.offset + 1
            edits.append((at, at, f"\n    {GSTRUCT} {GVAR};"))
        else:
            ps = [k for k in _kids(f) if k.kind == K.PARM_DECL]
            toks = list(f.get_tokens())
            lp = next(t for t in toks if t.spelling == "(" and t.extent.start.offset > f.location.offset - 1)
            edits.append((lp.extent.end.offset, lp.extent.end.offset, f"{GSTRUCT} &{GVAR}" + (", " if ps else "")))
        for x, _ in _walk(f):
            if x.kind == K.DECL_REF_EXPR and x.spelling in names and x.referenced is not None and x.referenced in gl:
                edits.append((x.extent.start.offset, x.extent.end.offset, f"{GVAR}.{x.spelling}"))
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling in need \
                    and x.referenced.spelling != ROOT and x.referenced.kind == K.FUNCTION_DECL:
                toks = list(x.get_tokens())
                lp = next((t for t in toks if t.spelling == "("), None)
                if lp is None: return 0
                edits.append((lp.extent.end.offset, lp.extent.end.offset,
                              GVAR + (", " if list(x.get_arguments()) else "")))
    # a forward declaration of a changed function would no longer match
    for c, _ in _walk(tu.cursor):
        if c.kind == K.FUNCTION_DECL and not c.is_definition() and _mine(c, path) and c.spelling in need: return 0
    _apply(path, src, edits)
    return len(gl)


# ---------------------------------------------------------------- inline

def inline_once(path, flags):
    """A void helper that takes the globals struct, has no return and is called once, as a
    statement, is copied into its caller: a helper may not re-point a field of a struct it was
    passed, but the root that owns the struct may. Its locals and parameters get the helper's
    name as a prefix."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _fns(tu, path)
    calls = {}
    for f in fns:
        for x, par in _walk(f):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL:
                calls.setdefault(x.referenced.spelling, []).append((f, x, par))
    for h in fns:
        if h.spelling in ("main", ROOT) or h.result_type.kind != cl.TypeKind.VOID: continue
        ps = [k for k in _kids(h) if k.kind == K.PARM_DECL]
        if not ps or ps[0].spelling != GVAR: continue
        body = _body(h)
        if any(x.kind == K.RETURN_STMT for x, _ in _walk(body)): continue
        cs = calls.get(h.spelling, [])
        if len(cs) != 1: continue
        caller, call, par = cs[0]
        if caller == h or par is None or par.kind != K.COMPOUND_STMT: continue
        if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling == h.spelling
               for x, _ in _walk(body)): continue
        args = list(call.get_arguments())
        if len(args) != len(ps) or _txt(src, args[0]).strip() != GVAR: continue
        local = {x.hash for x, _ in _walk(body) if x.kind == K.VAR_DECL} | {q.hash for q in ps[1:]}
        pre = h.spelling + "_"
        edits = []
        for x, _ in _walk(body):
            if x.kind == K.VAR_DECL and x.hash in local:
                edits.append((x.location.offset, x.location.offset + len(x.spelling), pre + x.spelling))
            elif x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in local:
                edits.append((x.extent.start.offset, x.extent.end.offset, pre + x.spelling))
        b0, b1 = body.extent.start.offset + 1, body.extent.end.offset - 1
        piece = bytearray(src[b0:b1])
        for s0, e0, t in sorted(edits, reverse=True):
            piece[s0 - b0:e0 - b0] = t.encode()
        ls = src.rfind(b"\n", 0, call.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        lines = [l.strip() for l in piece.decode().splitlines() if l.strip()]
        # keep the helper's own indentation steps below its first level
        raw = [l for l in piece.decode().splitlines() if l.strip()]
        base = min(len(l) - len(l.lstrip()) for l in raw) if raw else 0
        decl = "".join(f"{q.type.spelling} {pre}{q.spelling} = {_txt(src, a)};\n{ind}" for q, a in zip(ps[1:], args[1:]))
        text = decl + ("\n" + ind).join(l[base:] for l in raw)
        out = [(call.extent.start.offset, _semi_end(src, call.extent.end.offset), text),
               (h.extent.start.offset, _semi_end(src, h.extent.end.offset), "")]
        # a declaration ahead of the helper goes too
        for c, _ in _walk(tu.cursor):
            if c.kind == K.FUNCTION_DECL and not c.is_definition() and c.spelling == h.spelling and _mine(c, path):
                out.append((c.extent.start.offset, _semi_end(src, c.extent.end.offset), ""))
        _apply(path, src, out)
        return 1 + inline_once(path, flags)
    return 0


# ---------------------------------------------------------------- static

def make_static(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _fns(tu, path):
        if f.spelling in ("main", ROOT) or f.semantic_parent.kind != K.TRANSLATION_UNIT: continue
        if f.linkage != cl.LinkageKind.EXTERNAL: continue
        toks = [t.spelling for t in f.get_tokens()][:3]
        if "inline" in toks or "template" in toks: continue
        edits.append((f.extent.start.offset, f.extent.start.offset, "static "))
    for c, _ in _walk(tu.cursor):                      # declarations ahead of the definition
        if c.kind == K.FUNCTION_DECL and not c.is_definition() and _mine(c, path) \
                and c.semantic_parent.kind == K.TRANSLATION_UNIT and c.spelling not in ("main", ROOT) \
                and c.linkage == cl.LinkageKind.EXTERNAL:
            edits.append((c.extent.start.offset, c.extent.start.offset, "static "))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- escape

def _zero(t):
    t = t.get_canonical()
    if t.kind == cl.TypeKind.POINTER: return "nullptr"
    if t.kind == cl.TypeKind.BOOL: return "false"
    if t.kind == cl.TypeKind.RECORD: return "{}"
    return "0"


def _reads_only_params(e):
    for x, _ in _walk(e):
        if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None:
            if x.referenced.kind not in (K.PARM_DECL, K.ENUM_CONSTANT_DECL): return False
        if x.kind in (K.CALL_EXPR, K.CXX_NEW_EXPR): return False
    return True


def _field_default(fd, src):
    ks = [k for k in _kids(fd) if k.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF)]
    return _txt(src, ks[-1]) if ks else _zero(fd.type)


def escape_news(path, flags):
    """`T* n = heap_new<T>(...)` in a helper with no Scope becomes a Scope and an Escape, whose
    values come from the field stores right after it that read only parameters. A later store
    of a pointer that may be null, right after the creation, is guarded: the field is already
    nullptr, so skipping it keeps the program's meaning."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _fns(tu, path):
        if f.spelling in ("main", ROOT): continue
        body = _body(f)
        if body is None or "Scope" in _txt(src, body): continue
        stmts = _kids(body)
        for i, st in enumerate(stmts):
            if st.kind != K.DECL_STMT: continue
            d = _kids(st)
            if len(d) != 1 or d[0].kind != K.VAR_DECL: continue
            t = d[0].type.get_canonical()
            if t.kind != cl.TypeKind.POINTER: continue
            rec = t.get_pointee().get_declaration()
            if rec.kind not in (K.STRUCT_DECL, K.CLASS_DECL): continue
            init = "".join(tk.spelling for tk in d[0].get_tokens())
            m = re.search(r"heap_new<(\w+)>\((.*)\)$", init)
            if not m: continue
            flds = [k for k in _kids(rec) if k.kind == K.FIELD_DECL]
            if not flds or any(k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for k in _kids(rec)): break
            n = d[0].spelling
            vals = {}
            if m.group(2):
                il = next((x for x, _ in _walk(d[0]) if x.kind == K.INIT_LIST_EXPR), None)
                if il is None or not all(_reads_only_params(v) for v in _kids(il)): break
                for fd, v in zip(flds, _kids(il)): vals[fd.spelling] = _txt(src, v)
            j = i + 1; guards = []
            names = {fd.spelling: fd for fd in flds}
            while j < len(stmts):
                s0 = _strip(stmts[j])
                if s0.kind != K.BINARY_OPERATOR: break
                a, b = _kids(s0)
                lt = [tk.spelling for tk in a.get_tokens()]
                toks = [tk.spelling for tk in s0.get_tokens()]
                if len(lt) != 3 or lt[0] != n or lt[1] != "->" or lt[2] not in names or toks[3] != "=": break
                if _reads_only_params(b) and lt[2] not in vals and not guards:
                    vals[lt[2]] = _txt(src, b)
                elif names[lt[2]].type.get_canonical().kind == cl.TypeKind.POINTER and lt[2] not in vals:
                    guards.append((stmts[j], lt[2], b))
                else:
                    break
                j += 1
            tname = rec.spelling
            items = ", ".join(vals.get(fd.spelling, _field_default(fd, src)) for fd in flds)
            ls = src.rfind(b"\n", 0, st.extent.start.offset) + 1
            ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
            text = f"topstack::Scope topstack_scope;\n{ind}topstack::Escape<{tname}> {n}({tname}{{{items}}});"
            last = stmts[i].extent.end.offset
            consumed = [x for x in stmts[i + 1:j] if not any(g[0] == x for g in guards)]
            for k, (g, fld, b) in enumerate(guards):
                v = f"topstack_{n}_{fld}"
                text += f"\n{ind}{names[fld].type.spelling} {v} = {_txt(src, b)};" \
                        f"\n{ind}if ({v} != nullptr) {n}->{fld} = {v};"
            end = _semi_end(src, stmts[j - 1].extent.end.offset) if j > i + 1 else _semi_end(src, last)
            edits.append((st.extent.start.offset, end, text))
            break
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- heap_init

def _pure(e, n):
    for x, _ in _walk(e):
        if x.kind in (K.CALL_EXPR, K.CXX_NEW_EXPR, K.COMPOUND_ASSIGNMENT_OPERATOR): return False
        if x.kind == K.UNARY_OPERATOR and {t.spelling for t in x.get_tokens()} & {"++", "--"}: return False
        if x.kind == K.BINARY_OPERATOR:
            a = _kids(x)[0]
            tk = [t.spelling for t in x.get_tokens()]
            if len(tk) > len(list(a.get_tokens())) and tk[len(list(a.get_tokens()))] == "=": return False
        if x.kind == K.DECL_REF_EXPR and x.spelling == n: return False
    return True


def heap_init(path, flags):
    """`T* n = heap_new<T>(); n->a = x; n->b = y;` -> `T* n = heap_new<T>(T{x, y});`: heap_new
    takes the object's whole first value. Only stores right after the creation, of values with no
    side effects that don't read n, are folded in."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.COMPOUND_STMT or not _mine(c, path): continue
        stmts = _kids(c)
        for i, st in enumerate(stmts):
            if st.kind != K.DECL_STMT: continue
            d = _kids(st)
            if len(d) != 1 or d[0].kind != K.VAR_DECL: continue
            t = d[0].type.get_canonical()
            if t.kind != cl.TypeKind.POINTER: continue
            rec = t.get_pointee().get_declaration()
            if rec.kind not in (K.STRUCT_DECL, K.CLASS_DECL): continue
            toks = list(d[0].get_tokens())
            init = "".join(tk.spelling for tk in toks)
            m = re.search(r"heap_new<(\w+)>\(\)$", init)
            if not m: continue
            flds = [k for k in _kids(rec) if k.kind == K.FIELD_DECL]
            if not flds or any(k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for k in _kids(rec)): continue
            names = {fd.spelling for fd in flds}
            n = d[0].spelling; vals = {}; j = i + 1
            while j < len(stmts):
                s0 = _strip(stmts[j])
                if s0.kind != K.BINARY_OPERATOR: break
                a_, b_ = _kids(s0)
                lt = [tk.spelling for tk in a_.get_tokens()]
                tk = [x.spelling for x in s0.get_tokens()]
                if len(lt) != 3 or lt[0] != n or lt[1] != "->" or lt[2] not in names or lt[2] in vals or tk[3] != "=": break
                if not _pure(b_, n): break
                vals[lt[2]] = _txt(src, b_); j += 1
            items = ", ".join(vals.get(fd.spelling, _field_default(fd, src)) for fd in flds)
            lp = toks[-1]                                   # the closing parenthesis
            if lp.spelling != ")": continue
            edits.append((lp.extent.start.offset, lp.extent.start.offset, f"{rec.spelling}{{{items}}}"))
            for k in range(i + 1, j):
                ls = src.rfind(b"\n", 0, stmts[k].extent.start.offset) + 1
                e = _semi_end(src, stmts[k].extent.end.offset)
                if src[ls:stmts[k].extent.start.offset].strip() == b"" and src[e:e + 1] == b"\n": e += 1
                else: ls = stmts[k].extent.start.offset
                edits.append((ls, e, ""))
    if edits: _apply(path, src, edits)
    return sum(1 for e in edits if e[2])


# ---------------------------------------------------------------- bool_helpers

ORDINARY = re.compile(r"\b(std::)?(cout|cerr|cin|printf|puts|scanf|getline|assert)\b|\bstd::|\.push\(")


def bool_helpers(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = [f for f in _fns(tu, path) if f.spelling not in ("main", ROOT)]
    byname = {f.spelling: f for f in fns}
    if len(byname) != len(fns): return 0
    void = {f.spelling for f in fns if f.result_type.kind == cl.TypeKind.VOID}
    conv = {n for n in void if ORDINARY.search(_txt(src, _body(byname[n])))}
    calls = {f.spelling: [x for x, _ in _walk(f) if x.kind == K.CALL_EXPR and x.referenced is not None
                          and x.referenced.kind == K.FUNCTION_DECL and x.referenced.spelling in byname] for f in fns}
    changed = True
    while changed:
        changed = False
        for n in void - conv:
            if any(c.referenced.spelling in conv for c in calls[n]): conv.add(n); changed = True
    if not conv: return 0
    # declarations ahead of the definition would no longer match
    for c, _ in _walk(tu.cursor):
        if c.kind == K.FUNCTION_DECL and not c.is_definition() and _mine(c, path) and c.spelling in conv: return 0
    edits = []
    allf = _fns(tu, path)
    for f in allf:
        body = _body(f)
        isconv = f.spelling in conv
        if isconv:
            toks = list(f.get_tokens())
            v = next(t for t in toks if t.spelling == "void")
            edits.append((v.extent.start.offset, v.extent.end.offset, "bool"))
            for x, _ in _walk(body):
                if x.kind == K.RETURN_STMT and not _kids(x):
                    e = src.find(b";", x.extent.start.offset) + 1
                    edits.append((x.extent.start.offset, e,
                                  "return false;" if b"topstack:fail" in src[x.extent.start.offset:e] else "return true;"))
            st = _kids(body)
            if not st or st[-1].kind != K.RETURN_STMT:
                edits.append((body.extent.end.offset - 1, body.extent.end.offset - 1, "    return true;\n"))
        fail = "return false;" if isconv else ("return;" if f.result_type.kind == cl.TypeKind.VOID else None)
        for x, parent in _walk(body):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling in conv \
                    and x.referenced.kind == K.FUNCTION_DECL:
                if parent is None or parent.kind not in (K.COMPOUND_STMT, K.IF_STMT, K.CASE_STMT, K.DEFAULT_STMT,
                                                          K.WHILE_STMT, K.FOR_STMT, K.DO_STMT):
                    continue
                if fail is None: continue
                end = _semi_end(src, x.extent.end.offset)
                t = f"if (!{_txt(src, x)}) {fail}"
                edits.append((x.extent.start.offset, end, t if parent.kind == K.COMPOUND_STMT else "{ " + t + " }"))
    _apply(path, src, edits)
    return len(conv)


# ---------------------------------------------------------------- cout_args

def _chain_operands(e):
    """The right-hand operands of an `os << a << b` chain whose head is cout or cerr, or the
    values printf is handed after its format."""
    e = _strip(e)
    if e.kind == K.CALL_EXPR and e.spelling == "printf":   # printf's values after the format
        return True, list(e.get_arguments())[1:]
    if e.kind == K.CALL_EXPR and e.spelling == "operator<<":
        a = list(e.get_arguments())
        if len(a) == 2:
            head, ops = _chain_operands(a[0])
            if head: return True, ops + [a[1]]
        return False, []
    toks = [t.spelling for t in e.get_tokens()]
    return toks in (["std", "::", "cout"], ["cout"], ["std", "::", "cerr"], ["cerr"]), []


def cout_args(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for c, parent in _walk(tu.cursor):
        if not _mine(c, path) or parent is None or parent.kind != K.COMPOUND_STMT: continue
        ok, ops = _chain_operands(c)
        if not ok or not ops: continue
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        indent = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        for a in ops:
            x = _strip(a)
            if x.kind in (K.INTEGER_LITERAL, K.STRING_LITERAL, K.CHARACTER_LITERAL, K.FLOATING_LITERAL): continue
            if x.kind in (K.DECL_REF_EXPR, K.OVERLOADED_DECL_REF): continue
            ty = x.type.get_canonical().spelling.replace("const ", "")
            if x.type.get_canonical().kind not in (cl.TypeKind.INT, cl.TypeKind.UINT, cl.TypeKind.LONG, cl.TypeKind.ULONG,
                                                   cl.TypeKind.LONGLONG, cl.TypeKind.ULONGLONG, cl.TypeKind.SHORT,
                                                   cl.TypeKind.USHORT, cl.TypeKind.CHAR_S, cl.TypeKind.SCHAR,
                                                   cl.TypeKind.UCHAR, cl.TypeKind.BOOL, cl.TypeKind.DOUBLE,
                                                   cl.TypeKind.FLOAT):
                continue
            name = f"shown_c{n}"; n += 1
            if src[ls:c.extent.start.offset].strip():
                edits.append((c.extent.start.offset, c.extent.start.offset, f"{ty} {name} = {_txt(src, a)}; "))
            else:
                edits.append((ls, ls, f"{indent}{ty} {name} = {_txt(src, a)};\n"))
            edits.append((a.extent.start.offset, a.extent.end.offset, name))
    if edits: _apply(path, src, edits)
    return n


# ---------------------------------------------------------------- field_defaults

def field_defaults(path, flags):
    """Plain structs need a default for every field; a field with none gets 0, false or nullptr
    (its value was undefined before, so a program that ran correctly never read it)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path): continue
        if any(k.kind in (K.CONSTRUCTOR, K.CXX_METHOD, K.DESTRUCTOR, K.CXX_BASE_SPECIFIER) for k in _kids(c)): continue
        for f in _kids(c):
            if f.kind != K.FIELD_DECL: continue
            if [k for k in _kids(f) if k.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF)]: continue
            ftoks = [t2.spelling for t2 in f.get_tokens()]
            if "=" in ftoks or "{" in ftoks or "[" in ftoks: continue
            nxt = src[f.extent.end.offset:f.extent.end.offset + 64].lstrip()
            if nxt[:1] in (b"=", b"{", b"["): continue
            t = f.type.get_canonical()
            if t.kind == cl.TypeKind.POINTER: v = "nullptr"
            elif t.kind == cl.TypeKind.BOOL: v = "false"
            elif t.kind in (cl.TypeKind.INT, cl.TypeKind.UINT, cl.TypeKind.LONG, cl.TypeKind.ULONG, cl.TypeKind.LONGLONG,
                            cl.TypeKind.ULONGLONG, cl.TypeKind.SHORT, cl.TypeKind.USHORT, cl.TypeKind.CHAR_S,
                            cl.TypeKind.SCHAR, cl.TypeKind.UCHAR, cl.TypeKind.DOUBLE, cl.TypeKind.FLOAT): v = "0"
            else: continue
            if [t2.spelling for t2 in f.get_tokens()][-1:] == [":"] or f.is_bitfield(): continue
            edits.append((f.extent.end.offset, f.extent.end.offset, f" = {v}"))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- switch

def _case_parts(sw):
    """[(labels or None for default, [statements])] for a switch whose every arm ends in break
    (or return) and has no other break; None when it can't be turned into an if chain."""
    body = _kids(sw)[-1]
    if body.kind != K.COMPOUND_STMT: return None
    arms = []; cur = None
    for st in _kids(body):
        while st.kind in (K.CASE_STMT, K.DEFAULT_STMT):
            if cur is not None and cur[1]: arms.append(cur); cur = None
            if cur is None: cur = ([], [])
            if st.kind == K.CASE_STMT:
                ks = _kids(st)
                cur[0].append(ks[0]); st = ks[1]
            else:
                cur[0].append(None); st = _kids(st)[0]
        if cur is None: return None
        cur[1].append(st)
    if cur is not None: arms.append(cur)
    out = []
    for labels, sts in arms:
        if not sts: return None
        last = sts[-1]
        if last.kind not in (K.BREAK_STMT, K.RETURN_STMT): return None
        for x in sts:
            for y, par in _walk(x):
                if y.kind == K.BREAK_STMT and y != last:
                    # a break inside an inner loop or switch is fine
                    inner = [q for q, _ in _walk(x) if q.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.SWITCH_STMT)
                             and q.extent.start.offset < y.extent.start.offset < q.extent.end.offset]
                    if not inner: return None
        out.append((labels, sts if last.kind == K.RETURN_STMT else sts[:-1]))
    if sum(1 for l, _ in out if any(q is None for q in l)) > 1: return None
    return out


def switch_if(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.SWITCH_STMT or not _mine(c, path): continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        cond = _kids(c)[0]
        if cond.kind in (K.DECL_STMT, K.VAR_DECL): continue
        parts = _case_parts(c)
        if parts is None: continue
        ct = _txt(src, cond)
        simple = _strip(cond).kind == K.DECL_REF_EXPR
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        pre = ""
        if not simple:
            pre = f"auto topstack_sw = {ct};\n{ind}"; ct = "topstack_sw"
        dflt = next((p for p in parts if any(q is None for q in p[0])), None)
        if dflt is not None and len(dflt[0]) > 1:      # default shares an arm with cases
            parts = [p for p in parts if p is not dflt]; dflt = ([None], dflt[1])
        else:
            parts = [p for p in parts if p is not dflt]
        out = ""
        for k, (labels, sts) in enumerate(parts):
            test = " || ".join(f"{ct} == {_txt(src, l)}" for l in labels if l is not None)
            body = "".join(f"\n{ind}    {_txt(src, x)}{';' if not _txt(src, x).rstrip().endswith(('}', ';')) else ''}" for x in sts)
            out += ("if" if k == 0 else " else if") + f" ({test}) {{{body}\n{ind}}}"
        if dflt is not None and dflt[1]:
            body = "".join(f"\n{ind}    {_txt(src, x)}{';' if not _txt(src, x).rstrip().endswith(('}', ';')) else ''}" for x in dflt[1])
            out += (" else {" if parts else "{") + body + f"\n{ind}}}"
        if not out: out = ";"
        edits.append((c.extent.start.offset, c.extent.end.offset, pre + out))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- doc_comments

def doc_comments(path, flags):
    """`/** */`, `/*! */`, `///` and `//!` comments become plain ones: clang attaches doc
    comments to the declarations, and the verifier's subset has no comments."""
    src = path.read_bytes()
    t = re.sub(rb"/\*[*!](?![*/])", b"/*", src)
    t = re.sub(rb"//[/!]", b"//", t)
    if t == src: return 0
    path.write_bytes(t)
    return 1


# ---------------------------------------------------------------- cin_locals

def cin_locals(path, flags):
    """`std::cin >> v;` for an int v becomes `{ int in = v; std::cin >> in; v = in; }`:
    an island may use a variable of the certified code only as a value or a whole assignment.
    Starting `in` at v keeps v as it was when the read fails."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for c, parent in _walk(tu.cursor):
        if not _mine(c, path) or parent is None or parent.kind != K.COMPOUND_STMT: continue
        e = _strip(c)
        if e.kind != K.CALL_EXPR or e.spelling != "operator>>": continue
        a = list(e.get_arguments())
        if len(a) != 2: continue
        head = [t.spelling for t in a[0].get_tokens()]
        if head not in (["std", "::", "cin"], ["cin"]): continue
        v = _strip(a[1])
        if v.kind != K.DECL_REF_EXPR or v.referenced is None or v.referenced.kind != K.VAR_DECL: continue
        if v.type.get_canonical().kind != cl.TypeKind.INT: continue
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        nm = f"topstack_in{n}"; n += 1
        end = _semi_end(src, c.extent.end.offset)
        cin = "cin" if len(head) == 1 else "std::cin"
        # an inner block of ordinary code: its copy is the island's own, so it may be read into
        edits.append((c.extent.start.offset, end,
                      f"{{\n{ind}    int {nm} = {v.spelling};\n{ind}    {cin} >> {nm};\n{ind}    {v.spelling} = {nm};\n{ind}}}"))
    if edits: _apply(path, src, edits)
    return n


# ---------------------------------------------------------------- assert_if

def assert_if(path, flags):
    """`assert(c);` becomes `if (!(c)) { print the same message; std::abort(); }`: the macro's
    expansion can't be compared with the source. Left alone where NDEBUG is mentioned."""
    src = path.read_bytes()
    if b"NDEBUG" in src: return 0
    tu, errs = _parse(path, flags)
    if errs: return 0
    edits = []
    for c, parent in _walk(tu.cursor):
        if not _mine(c, path) or parent is None or parent.kind != K.COMPOUND_STMT: continue
        toks = [t.spelling for t in c.get_tokens()]
        if not toks or toks[0] != "assert" or toks[1:2] != ["("]: continue
        st, en = c.extent.start.offset, c.extent.end.offset
        if src[st:st + 6] != b"assert": continue
        inner = src[st + 7:en - 1].decode() if src[en - 1:en] == b")" else None
        if inner is None: continue
        msg = inner.replace("\\", "\\\\").replace('"', '\\"')
        ls = src.rfind(b"\n", 0, st) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        edits.append((st, _semi_end(src, en),
                      f"if (!({inner})) {{\n{ind}    std::fprintf(stderr, \"Assertion `%s' failed.\\n\", \"{msg}\");\n"
                      f"{ind}    std::abort();\n{ind}}}"))
    if edits:
        _apply(path, src, edits)
        t = path.read_bytes()
        if b"<cstdio>" not in t or b"<cstdlib>" not in t:
            t = b"#include <cstdio>\n#include <cstdlib>\n" + t
            path.write_bytes(t)
    return len(edits)


# ---------------------------------------------------------------- narrow_fields

def narrow_fields(path, flags):
    """`if (a.f != nullptr) { ... a.f->g ... }` -> `T* a_f = a.f; if (a_f != nullptr) { ... a_f->g ... }`:
    Goose narrows a local after a null test, not a field. Reads of a.f are replaced only up to
    the first statement that may change a.f."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for c, parent in _walk(tu.cursor):
        if c.kind != K.IF_STMT or not _mine(c, path) or parent is None or parent.kind != K.COMPOUND_STMT: continue
        ks = _kids(c)
        cond = _strip(ks[0])
        if cond.kind != K.BINARY_OPERATOR: continue
        a, b = _kids(cond)
        tk = [t.spelling for t in cond.get_tokens()]
        al = len(list(a.get_tokens()))
        if tk[al:al + 1] != ["!="] or not _is_null(b): continue
        a = _strip(a)
        if a.kind != K.MEMBER_REF_EXPR or a.type.get_canonical().kind != cl.TypeKind.POINTER: continue
        path_txt = _txt(src, a)
        if not re.fullmatch(r"\w+(\.\w+)+", path_txt): continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        then = ks[1]
        if then.kind != K.COMPOUND_STMT: continue
        nm = "topstack_" + path_txt.replace(".", "_")
        local = []
        for st in _kids(then):
            changes = False
            for x, _ in _walk(st):
                if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR):
                    lhs = _kids(x)[0]
                    lt = [t.spelling for t in x.get_tokens()]
                    if lt[len(list(lhs.get_tokens())):][:1] == ["="] and _txt(src, lhs).replace(" ", "") == path_txt:
                        changes = True
                if x.kind == K.CALL_EXPR and path_txt.split(".")[0] in [t.spelling for t in x.get_tokens()]:
                    changes = True                       # the call is handed the struct
            for x, _ in _walk(st):
                if x.kind == K.MEMBER_REF_EXPR and _txt(src, x) == path_txt:
                    # not the target of the store itself
                    local.append(x)
            if changes:
                # the store's own right-hand side still reads the old value: those reads stay replaced
                break
        targets = []
        for x in local:
            # skip a.f when it is the left side of `a.f = ...`
            par = next((p for p, _ in _walk(then) if x in list(p.get_children()) and p.kind == K.BINARY_OPERATOR
                        and _kids(p)[0] == x), None)
            if par is None: targets.append(x)
        if not targets: continue
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        edits.append((c.extent.start.offset, c.extent.start.offset, f"{a.type.spelling} {nm} = {path_txt};\n{ind}"))
        edits.append((a.extent.start.offset, a.extent.end.offset, nm))
        for x in targets: edits.append((x.extent.start.offset, x.extent.end.offset, nm))
        n += 1
    if edits: _apply(path, src, edits)
    return n


# ---------------------------------------------------------------- narrowed_copies

def _assigned(scope, var_hash, src):
    for x, _ in _walk(scope):
        if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR):
            lhs = _strip(_kids(x)[0])
            tk = [t.spelling for t in x.get_tokens()]
            op = tk[len(list(_kids(x)[0].get_tokens())):][:1]
            if (op == ["="] or x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR) and lhs.kind == K.DECL_REF_EXPR \
                    and lhs.referenced is not None and lhs.referenced.hash == var_hash:
                return True
        if x.kind == K.UNARY_OPERATOR:
            k0 = _strip(_kids(x)[0]) if _kids(x) else None
            if k0 is not None and k0.kind == K.DECL_REF_EXPR and k0.referenced is not None \
                    and k0.referenced.hash == var_hash and {t.spelling for t in x.get_tokens()} & {"++", "--", "&"}:
                return True
    return False


def narrowed_copies(path, flags):
    """In `if (p != nullptr) { T* q = p; ... }`, with neither p nor q assigned in the branch,
    q is p: its uses become p, which the null test has narrowed (a copy would be optional again)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for c, _ in _walk(tu.cursor):
        if c.kind != K.IF_STMT or not _mine(c, path): continue
        ks = _kids(c)
        cond = _strip(ks[0])
        if cond.kind != K.BINARY_OPERATOR: continue
        a, b = _kids(cond)
        tk = [t.spelling for t in cond.get_tokens()]
        if tk[len(list(a.get_tokens())):][:1] != ["!="] or not _is_null(b): continue
        a = _strip(a)
        if a.kind != K.DECL_REF_EXPR or a.referenced is None or a.referenced.kind not in (K.VAR_DECL, K.PARM_DECL): continue
        then = ks[1]
        if then.kind != K.COMPOUND_STMT or _assigned(then, a.referenced.hash, src): continue
        for st in _kids(then):
            if st.kind != K.DECL_STMT: continue
            d = _kids(st)
            if len(d) != 1 or d[0].kind != K.VAR_DECL: continue
            ini = [k for k in _kids(d[0]) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
            if len(ini) != 1: continue
            iv = _strip(ini[0])
            if iv.kind != K.DECL_REF_EXPR or iv.referenced is None or iv.referenced.hash != a.referenced.hash: continue
            if d[0].type.get_canonical() != a.referenced.type.get_canonical(): continue
            q = d[0]
            if _assigned(then, q.hash, src): continue
            if any(e[0] <= st.extent.start.offset < e[1] for e in edits): continue
            ls = src.rfind(b"\n", 0, st.extent.start.offset) + 1
            e = _semi_end(src, st.extent.end.offset)
            if src[ls:st.extent.start.offset].strip() == b"" and src[e:e + 1] == b"\n": e += 1
            else: ls = st.extent.start.offset
            edits.append((ls, e, ""))
            for x, _ in _walk(then):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == q.hash:
                    edits.append((x.extent.start.offset, x.extent.end.offset, a.spelling))
            n += 1
    if edits: _apply(path, src, edits)
    return n


# ---------------------------------------------------------------- unique_locals

def unique_locals(path, flags):
    """Each name is declared once per function in the subset: a second variable of the same name
    (sibling blocks, a copied helper) is renamed name_2, name_3, ..."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f, _ in _walk(tu.cursor):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not f.is_definition() or not _mine(f, path): continue
        seen = {k.spelling: 1 for k in _kids(f) if k.kind == K.PARM_DECL}
        ren = {}
        loops = set()
        for x, par in _walk(f):
            if x.kind == K.VAR_DECL:
                # a for loop's own counter may repeat in sibling loops
                if par is not None and par.kind == K.DECL_STMT:
                    gp = next((g for g, _ in _walk(f) if par in list(g.get_children())), None)
                    if gp is not None and gp.kind == K.FOR_STMT: continue
                k = seen.get(x.spelling, 0)
                if k:
                    nn = f"{x.spelling}_{k + 1}"
                    while nn in seen: k += 1; nn = f"{x.spelling}_{k + 1}"
                    ren[x.hash] = nn
                    edits.append((x.location.offset, x.location.offset + len(x.spelling), nn))
                    seen[nn] = 1
                seen[x.spelling] = k + 1
        for x, _ in _walk(f):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in ren:
                edits.append((x.extent.start.offset, x.extent.end.offset, ren[x.referenced.hash]))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- arrays and vectors (V61)

def main_args(path, flags):
    """`int main(int argc, char** argv)` whose parameters are never used loses them, so
    main_root can make it the root."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    m = next((f for f in _fns(tu, path) if f.spelling == "main"), None)
    if m is None: return 0
    ps = [k for k in _kids(m) if k.kind == K.PARM_DECL]
    if not ps: return 0
    used = {x.referenced.hash for x, _ in _walk(_body(m)) if x.kind == K.DECL_REF_EXPR and x.referenced is not None}
    if any(q.hash in used for q in ps): return 0
    o = src.rfind(b"(", ps[0].extent.start.offset - 40 if ps[0].extent.start.offset > 40 else 0, ps[0].extent.start.offset)
    c = src.find(b")", ps[-1].extent.end.offset)
    if o < 0 or c < 0: return 0
    _apply(path, src, [(o + 1, c, "")])
    return 1


def _init_count(v):
    il = next((k for k in _kids(v) if k.kind == K.INIT_LIST_EXPR), None)
    return None if il is None else len(_kids(il))


def array_len(path, flags):
    """`int a[] = {...}` gets its length written out, and `sizeof(a)/sizeof(a[0])` (or
    `/sizeof(int)`, `/sizeof(*a)`) becomes that number: the checked code has no sizeof."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    edits = []
    lens = {}
    for f in _fns(tu, path):
        for x, _ in _walk(f):
            if x.kind == K.VAR_DECL and x.type.kind in (cl.TypeKind.CONSTANTARRAY,):
                n = x.type.element_count
                lens[x.hash] = n
                t = src[x.location.offset:x.extent.end.offset]
                m = re.match(rb"\w+\s*\[\s*\]", t)
                if m:
                    b = x.location.offset + t.index(b"[")
                    edits.append((b, x.location.offset + t.index(b"]") + 1, f"[{n}]"))
        for x, _ in _walk(f):
            if x.kind == K.BINARY_OPERATOR:
                txt = re.sub(r"\s+", "", _txt(src, x))
                m = re.fullmatch(r"\(?sizeof\(?(\w+)\)?\)?/\(?sizeof\(?(.+?)\)?\)?", txt)
                if not m: continue
                ref = next((y.referenced for y, _ in _walk(x) if y.kind == K.DECL_REF_EXPR and y.spelling == m.group(1)), None)
                if ref is None or ref.hash not in lens: continue
                el = ref.type.element_type.spelling
                if m.group(2) not in (el, f"{m.group(1)}[0]", f"*{m.group(1)}", el.replace(" ", "")): continue
                edits.append((x.extent.start.offset, x.extent.end.offset, str(lens[ref.hash])))
    if edits: _apply(path, src, edits)
    return len(edits)


def _scalar(t):
    return t.get_canonical().kind in (cl.TypeKind.INT, cl.TypeKind.LONG, cl.TypeKind.LONGLONG, cl.TypeKind.UINT,
                                      cl.TypeKind.ULONG, cl.TypeKind.ULONGLONG, cl.TypeKind.SHORT, cl.TypeKind.CHAR_S,
                                      cl.TypeKind.SCHAR, cl.TypeKind.UCHAR, cl.TypeKind.BOOL, cl.TypeKind.DOUBLE,
                                      cl.TypeKind.FLOAT)


def _assigned_in(body, h):
    """Is the variable with hash h assigned, incremented or has its address taken in body?"""
    for x, par in _walk(body):
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == h and par is not None:
            if par.kind == K.UNARY_OPERATOR:
                op = [t.spelling for t in par.get_tokens()]
                if op and op[0] in ("++", "--", "&") or op and op[-1] in ("++", "--"): return True
            if par.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR):
                ks = _kids(par)
                if ks and _strip(ks[0]).hash == x.hash:
                    toks = [t.spelling for t in par.get_tokens()]
                    lhs = len(list(ks[0].get_tokens()))
                    if lhs < len(toks) and toks[lhs] in ("=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^="): return True
    return False


def inline_value(path, flags):
    """A helper that returns a value, ends in its only `return` and is called once, in the root,
    as `T x = f(args);`, is copied into the root: its objects then belong to the root's Scope, and
    an array it was handed is used in place. A parameter that is never assigned and gets a plain
    name or a literal is replaced by it; the others become locals named with the helper's prefix."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _fns(tu, path)
    calls = {}
    for f in fns:
        for x, par in _walk(f):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL:
                calls.setdefault(x.referenced.spelling, []).append((f, x, par))
    for h in fns:
        if h.spelling in ("main", ROOT) or h.result_type.kind == cl.TypeKind.VOID: continue
        body = _body(h)
        if body is None: continue
        stmts = _kids(body)
        rets = [x for x, _ in _walk(body) if x.kind == K.RETURN_STMT]
        if len(rets) != 1 or not stmts or stmts[-1].hash != rets[0].hash or not _kids(rets[0]): continue
        cs = calls.get(h.spelling, [])
        if len(cs) != 1: continue
        caller, call, par = cs[0]
        if caller.spelling != ROOT or caller.hash == h.hash: continue
        # the call is the whole initializer of a declaration
        decl = None
        for x, p2 in _walk(caller):
            if x.kind == K.VAR_DECL and any(_strip(k).hash == call.hash for k in _kids(x)):
                decl = x; break
        if decl is None: continue
        ds = None
        for x, p2 in _walk(caller):
            if x.kind == K.DECL_STMT and any(k.hash == decl.hash for k in _kids(x)) and p2 is not None and p2.kind == K.COMPOUND_STMT:
                ds = x
        if ds is None or len(_kids(ds)) != 1: continue
        if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling == h.spelling
               for x, _ in _walk(body)): continue
        ps = [k for k in _kids(h) if k.kind == K.PARM_DECL]
        args = list(call.get_arguments())
        if len(args) != len(ps): continue
        if any(q.type.kind == cl.TypeKind.LVALUEREFERENCE for q in ps): continue
        subst = {}; decls = []
        pre = h.spelling + "_"
        for q, a in zip(ps, args):
            at = _strip(a)
            plain = at.kind in (K.DECL_REF_EXPR, K.INTEGER_LITERAL) and not _assigned_in(body, q.hash)
            if plain: subst[q.hash] = _txt(src, at)
            elif q.type.kind in (cl.TypeKind.INCOMPLETEARRAY, cl.TypeKind.POINTER) and q.type.get_pointee().kind != cl.TypeKind.RECORD:
                plain = None; break
            else: decls.append(f"{q.type.spelling} {pre}{q.spelling} = {_txt(src, a)};")
        if plain is None: continue
        local = {x.hash for x, _ in _walk(body) if x.kind == K.VAR_DECL} | {q.hash for q in ps if q.hash not in subst}
        edits = []
        for x, _ in _walk(body):
            if x.kind == K.VAR_DECL and x.hash in local:
                edits.append((x.location.offset, x.location.offset + len(x.spelling), pre + x.spelling))
            elif x.kind == K.DECL_REF_EXPR and x.referenced is not None:
                if x.referenced.hash in local:
                    edits.append((x.extent.start.offset, x.extent.end.offset, pre + x.spelling))
                elif x.referenced.hash in subst:
                    edits.append((x.extent.start.offset, x.extent.end.offset, subst[x.referenced.hash]))
        r = rets[0]
        b0, b1 = body.extent.start.offset + 1, r.extent.start.offset
        piece = bytearray(src[b0:b1])
        rv = _kids(r)[0]
        rexpr = bytearray(src[rv.extent.start.offset:rv.extent.end.offset])
        for s0, e0, t in sorted(edits, reverse=True):
            if b0 <= s0 < b1: piece[s0 - b0:e0 - b0] = t.encode()
            elif rv.extent.start.offset <= s0 < rv.extent.end.offset:
                o = rv.extent.start.offset
                rexpr[s0 - o:e0 - o] = t.encode()
        ls = src.rfind(b"\n", 0, ds.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        raw = [l for l in piece.decode().splitlines() if l.strip()]
        base = min(len(l) - len(l.lstrip()) for l in raw) if raw else 0
        head = "".join(d + "\n" + ind for d in decls)
        text = head + ("\n" + ind).join(l[base:] for l in raw)
        text += ("\n" + ind if raw else "") + src[ds.extent.start.offset:call.extent.start.offset].decode() + rexpr.decode() + ";"
        out = [(ds.extent.start.offset, _semi_end(src, ds.extent.end.offset), text),
               (h.extent.start.offset, _semi_end(src, h.extent.end.offset), "")]
        for c, _ in _walk(tu.cursor):
            if c.kind == K.FUNCTION_DECL and not c.is_definition() and c.spelling == h.spelling and _mine(c, path):
                out.append((c.extent.start.offset, _semi_end(src, c.extent.end.offset), ""))
        _apply(path, src, out)
        return 1 + inline_value(path, flags)
    return 0


def split_decls(path, flags):
    """`T *a = x, *b = y;` becomes one declaration per name: the checked code declares one
    variable per statement."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    edits = []
    for f in _fns(tu, path):
        for x, par in _walk(f):
            if x.kind != K.DECL_STMT or par is None or par.kind != K.COMPOUND_STMT: continue
            vs = _kids(x)
            if len(vs) < 2 or any(v.kind != K.VAR_DECL for v in vs): continue
            if any(v.type.kind in (cl.TypeKind.CONSTANTARRAY, cl.TypeKind.INCOMPLETEARRAY) for v in vs): continue
            # `int op, data;` with no initializer stays: the verifier takes it as it is, and a
            # later `cin >> op` must stay next to its declaration
            if not any(src[v.location.offset + len(v.spelling.encode()):v.extent.end.offset].strip() for v in vs): continue
            ls = src.rfind(b"\n", 0, x.extent.start.offset) + 1
            ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
            parts = []
            for v in vs:
                t = v.type.spelling
                d = f"{t}{v.spelling}" if t.endswith(("*", "&")) else f"{t} {v.spelling}"
                # what follows the name in the source (`= e`, `(a, b)`, `{e}`) is copied as written;
                # a class object declared with nothing after its name gets nothing
                a = v.location.offset + len(v.spelling.encode()); e = v.extent.end.offset
                if src[a:e].strip().startswith(b"(") and src[a:e].count(b"(") > src[a:e].count(b")"):
                    e = src.index(b")", e) + 1   # libclang ends `T r(4)` before its `)`
                rest = src[a:e].decode().strip()
                if rest:
                    d += (" " + rest) if rest.startswith("=") else rest
                parts.append(d + ";")
            edits.append((x.extent.start.offset, _semi_end(src, x.extent.end.offset), ("\n" + ind).join(parts)))
    if edits: _apply(path, src, edits)
    return len(edits)


def for_pointer(path, flags):
    """`for (T* p = h; p != nullptr; p = p->next) B` becomes `T* p = h; while (p != nullptr) { B
    p = p->next; }`: the checked code has counting for loops only (not when B has a continue)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, par in _walk(tu.cursor):
        if c.kind != K.FOR_STMT or not _mine(c, path) or par is None or par.kind != K.COMPOUND_STMT: continue
        ks = _kids(c)
        if len(ks) != 4: continue
        init, cond, inc, body = ks
        if init.kind != K.DECL_STMT or len(_kids(init)) != 1: continue
        if _kids(init)[0].type.kind != cl.TypeKind.POINTER: continue
        if any(x.kind == K.CONTINUE_STMT for x, _ in _walk(body)): continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        if body.kind == K.COMPOUND_STMT:
            inner = src[body.extent.start.offset + 1:body.extent.end.offset - 1].decode().rstrip()
            end = body.extent.end.offset
        else:
            inner = f"\n{ind}    " + src[body.extent.start.offset:_semi_end(src, body.extent.end.offset)].decode()
            end = _semi_end(src, body.extent.end.offset)
        edits.append((c.extent.start.offset, end,
                      f"{_txt(src, init).rstrip(';')};\n{ind}while ({_txt(src, cond)}) {{{inner}\n{ind}    {_txt(src, inc)};\n{ind}}}"))
    if edits: _apply(path, src, edits)
    return len(edits)


def _vec_elem(t):
    """The scalar element type of a std::vector<T> (or a reference to one), else None."""
    t = t.get_pointee() if t.kind == cl.TypeKind.LVALUEREFERENCE else t
    c = t.get_canonical()
    if not re.sub(r"^const ", "", c.spelling).startswith("std::vector<") or c.get_num_template_arguments() < 1: return None
    e = c.get_template_argument_type(0)
    return e if _scalar(e) else None


def _vec_use_ok(x, par, gp, fn_can_push):
    """Is this use of a vector variable one a GrowBuf has: v.push_back(e) as a statement,
    v.size(), v.empty(), v[i], v.clear(), a range for, or an argument?"""
    if par is None: return False
    if par.kind == K.ARRAY_SUBSCRIPT_EXPR or par.kind == K.CALL_EXPR and par.spelling == "operator[]": return True
    if par.kind == K.CXX_FOR_RANGE_STMT: return True
    if par.kind == K.MEMBER_REF_EXPR:
        m = par.spelling
        if m in ("size", "empty"): return True
        if m in ("push_back", "clear"): return fn_can_push and gp is not None and gp.kind == K.CALL_EXPR
    return False


def vector_bufs(path, flags):
    """`std::vector<T> v;` of a number type, in a void or bool function, used only as
    v.push_back(e), v.size(), v.empty(), v[i], v.clear() and range for, becomes
    `topstack::GrowBuf<T> v;`; push_back becomes `if (!v.push(e)) return;` (or `return false;`),
    stopping where the vector would have thrown on running out of memory. A `std::vector<T>&`
    parameter used the same way changes too when every caller passes such a vector."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _fns(tu, path)
    # candidate variables: hash -> (decl, fn)
    cands = {}
    for f in fns:
        ret = _return_for(f)
        for x, par in _walk(f):
            if x.kind == K.VAR_DECL and _vec_elem(x.type) is not None and x.type.kind != cl.TypeKind.LVALUEREFERENCE:
                if ret is None: continue
                init = [k for k in _kids(x) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
                if any(k.kind != K.CALL_EXPR or _kids(k) for k in init): continue      # only `vector<T> v;`
                cands[x.hash] = (x, f)
            elif x.kind == K.PARM_DECL and x.type.kind == cl.TypeKind.LVALUEREFERENCE and _vec_elem(x.type) is not None:
                cands[x.hash] = (x, f)
    # uses
    calls = {}
    for f in fns:
        for x, par in _walk(f):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL:
                calls.setdefault((x.referenced.get_definition() or x.referenced).hash, []).append(x)
    changed = True
    passed = {}            # var hash -> set of parameter hashes it is passed to
    while changed:
        changed = False
        for h, (d, f) in list(cands.items()):
            can_push = _return_for(f) is not None
            ok = True
            stack = list(_walk(f))
            parents = {}
            for x, par in stack:
                for k in _kids(x): parents[k.hash] = x
            for x, par in stack:
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != h: continue
                p1 = par
                while p1 is not None and p1.kind == K.UNEXPOSED_EXPR: p1 = parents.get(p1.hash)
                p2 = parents.get(p1.hash) if p1 is not None else None
                if p1 is not None and p1.kind == K.CALL_EXPR and p1.referenced is not None and p1.referenced.kind == K.FUNCTION_DECL:
                    args = [_strip(a).hash for a in p1.get_arguments()]
                    tgt = p1.referenced.get_definition() or p1.referenced
                    ps = [k for k in _kids(tgt) if k.kind == K.PARM_DECL]
                    if x.hash in args and args.index(x.hash) < len(ps) and ps[args.index(x.hash)].hash in cands:
                        passed.setdefault(h, set()).add(ps[args.index(x.hash)].hash); continue
                    ok = False; break
                if not _vec_use_ok(x, p1, p2, can_push): ok = False; break
            if ok and d.kind == K.PARM_DECL:
                # every caller passes a candidate
                for c in calls.get(f.hash, []):
                    ps = [k for k in _kids(f) if k.kind == K.PARM_DECL]
                    i = next(i for i, q in enumerate(ps) if q.hash == h)
                    a = list(c.get_arguments())
                    if i >= len(a): ok = False; break
                    a = _strip(a[i])
                    if a.kind != K.DECL_REF_EXPR or a.referenced is None or a.referenced.hash not in cands: ok = False; break
                if not calls.get(f.hash): ok = False
                if f.canonical.hash != f.hash: ok = False   # declared earlier too: that declaration would keep vector
            if ok:
                for q in passed.get(h, ()):
                    if q not in cands: ok = False
            if not ok:
                del cands[h]; changed = True
    if not cands: return 0
    edits = []
    for h, (d, f) in cands.items():
        e = _vec_elem(d.type).spelling
        ref = "&" if d.kind == K.PARM_DECL else ""
        const = d.kind == K.PARM_DECL and d.type.get_pointee().is_const_qualified()
        edits.append((d.extent.start.offset, d.location.offset, f"topstack::GrowBuf<{e}>{ref} "))
        ret = _return_for(f)
        if ret == "return;" and f.spelling != ROOT: ret = "return /*topstack:fail*/;"   # bool_helpers: return false
        for x, par in _walk(f):
            if x.kind == K.MEMBER_REF_EXPR and x.spelling == "push_back":
                base = next((y for y, _ in _walk(x) if y.kind == K.DECL_REF_EXPR), None)
                if base is None or base.referenced is None or base.referenced.hash != h: continue
                call = par
                arg = list(call.get_arguments())[0]
                edits.append((call.extent.start.offset, _semi_end(src, call.extent.end.offset),
                              f"if (!{base.spelling}.push({_txt(src, arg)})) {ret}"))
    if edits:
        if b"topstack/grow_buf.hpp" not in src: edits.append((0, 0, "#include <topstack/grow_buf.hpp>\n"))
        _apply(path, src, edits)
    return len(cands)


def size_loops(path, flags):
    """`for (int i = 0; i < b.size(); i++)` over a GrowBuf that the loop doesn't grow or shrink
    gets its bound in a variable first: `int b_size = static_cast<int>(b.size());`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for c, par in _walk(tu.cursor):
        if c.kind != K.FOR_STMT or not _mine(c, path) or par is None or par.kind != K.COMPOUND_STMT: continue
        ks = _kids(c)
        if len(ks) != 4: continue
        cond = ks[1]
        m = re.fullmatch(r"(\w+)\s*<\s*(\w+)\.size\(\)", _txt(src, cond).strip())
        if not m: continue
        b = m.group(2)
        bt = next((y.referenced.type for y, _ in _walk(cond) if y.kind == K.DECL_REF_EXPR and y.spelling == b and y.referenced is not None), None)
        if bt is None or "GrowBuf" not in bt.spelling: continue
        body = _txt(src, ks[3])
        if re.search(rf"\b{b}\s*\.\s*(push|truncate|clear)\b", body) or re.search(rf"\b{b}\s*=", body): continue
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        v = f"{b}_size{n}"; n += 1
        edits.append((c.extent.start.offset, c.extent.start.offset, f"int {v} = static_cast<int>({b}.size());\n{ind}"))
        edits.append((cond.extent.start.offset, cond.extent.end.offset, f"{m.group(1)} < {v}"))
        # Goose does not always carry `i < b_size` over to `i < b.len` (it loses it when b was
        # also handed to a recursive function), so the body tests it again; it is always true
        bd = ks[3]
        if bd.kind == K.COMPOUND_STMT and re.search(rf"\b{b}\s*\[", body):
            edits.append((bd.extent.start.offset + 1, bd.extent.start.offset + 1, f" if ({m.group(1)} < {b}.size()) {{"))
            edits.append((bd.extent.end.offset - 1, bd.extent.end.offset - 1, "} "))
    if edits: _apply(path, src, edits)
    return n


def brace_bodies(path, flags):
    """A loop body that is one statement gets braces, so later rewrites can put a statement
    in front of it."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT) or not _mine(c, path): continue
        b = _kids(c)[-1]
        if b.kind in (K.COMPOUND_STMT, K.NULL_STMT): continue
        if b.kind in (K.FOR_STMT, K.WHILE_STMT, K.IF_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT): continue
        end = _semi_end(src, b.extent.end.offset)
        edits.append((b.extent.start.offset, b.extent.start.offset, "{ "))
        edits.append((end, end, " }"))
    if edits: _apply(path, src, edits)
    return len(edits) // 2


def _in_std(d):
    top = None
    while d is not None and d.kind != K.TRANSLATION_UNIT:
        if d.kind == K.NAMESPACE: top = d.spelling
        d = d.semantic_parent
    return top == "std"


def qualify_std(path, flags):
    """`using namespace std;` at file scope goes, and each name it brought in gets `std::`:
    the verifier refuses a using-directive, since it could change which function a call means."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    ud = [c for c in tu.cursor.get_children() if c.kind == K.USING_DIRECTIVE and _mine(c, path)
          and [t.spelling for t in c.get_tokens()][-1:] in (["std"], [";"]) and "std" in [t.spelling for t in c.get_tokens()]]
    if not ud: return 0
    after = ud[0].extent.end.offset
    edits = []; seen = set()
    for x, par in _walk(tu.cursor):
        if not _mine(x, path) or x.extent.start.offset < after: continue
        if x.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.DECL_REF_EXPR, K.OVERLOADED_DECL_REF): continue
        if x.spelling.startswith("operator") or x.spelling.startswith("~"): continue
        ref = x.referenced
        if x.kind == K.OVERLOADED_DECL_REF:
            if x.get_num_overloaded_decls() == 0: continue
            ref = x.get_overloaded_decl(0)
        if ref is None or not _in_std(ref): continue
        if ref.kind in (K.CXX_METHOD, K.FIELD_DECL, K.CONSTRUCTOR, K.DESTRUCTOR): continue
        o = x.location.offset
        name = ref.spelling
        if src[o:o + len(name)].decode(errors="ignore") != name: continue
        j = o
        while j > 0 and src[j - 1:j] in (b" ", b"\t"): j -= 1
        if src[j - 2:j] == b"::": continue
        if o in seen: continue
        seen.add(o)
        edits.append((o, o, "std::"))
    e = _semi_end(src, ud[0].extent.end.offset)
    edits.append((ud[0].extent.start.offset, e, ""))
    _apply(path, src, edits)
    return len(edits) - 1


def _return_for(fn):
    t = fn.result_type.kind
    return "return;" if t == cl.TypeKind.VOID else "return false;" if t == cl.TypeKind.BOOL else None


def array_params(path, flags):
    """`R f(T a[], int n)` that only reads `a[i]` becomes `R f(topstack::GrowBuf<T>& a)` with
    `int n = static_cast<int>(a.size());` first. Each caller passes a local array and its
    length, so it fills a GrowBuf from the array just before the call. Only when every caller
    is void or bool (a failed push stops it the way an exception would) and passes a literal
    length."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _fns(tu, path)
    calls = {}
    for f in fns:
        for x, par in _walk(f):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL:
                calls.setdefault(x.referenced.spelling, []).append((f, x, par))
    done = 0
    edits = []
    for h in fns:
        if h.spelling in ("main", ROOT): continue
        ps = [k for k in _kids(h) if k.kind == K.PARM_DECL]
        isarr = [q.type.kind == cl.TypeKind.INCOMPLETEARRAY and _scalar(q.type.element_type) for q in ps]
        for i, q in enumerate(ps):
            # a group of array parameters that share the length after them: `T a[], U b[], int n`
            if not isarr[i] or (i > 0 and isarr[i - 1]): continue
            j = i
            while j < len(ps) and isarr[j]: j += 1
            if j >= len(ps) or ps[j].type.get_canonical().kind != cl.TypeKind.INT: continue
            grp, nq = ps[i:j], ps[j]
            body = _body(h)
            ok = True
            bases = {_strip(_kids(x)[0]).hash for x, _ in _walk(body) if x.kind == K.ARRAY_SUBSCRIPT_EXPR}
            hs = {g.hash for g in grp}
            for x, par in _walk(body):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in hs:
                    if x.hash not in bases: ok = False
            # a[i] only read: not the left side of an assignment
            for x, par in _walk(body):
                if x.kind == K.ARRAY_SUBSCRIPT_EXPR and par is not None:
                    base = _strip(_kids(x)[0])
                    if base.kind == K.DECL_REF_EXPR and base.referenced is not None and base.referenced.hash in hs:
                        if par.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and _strip(_kids(par)[0]).hash == x.hash:
                            toks = [t.spelling for t in par.get_tokens()]
                            n0 = len(list(x.get_tokens()))
                            if par.kind != K.BINARY_OPERATOR or (n0 < len(toks) and toks[n0] == "="): ok = False
            if not ok or _assigned_in(body, nq.hash): continue
            cs = calls.get(h.spelling, [])
            if not cs: continue
            plan = []
            for caller, call, par in cs:
                ret = _return_for(caller)
                args = list(call.get_arguments())
                if ret is None or caller.hash == h.hash or len(args) != len(ps): ok = False; break
                arrs, n = [_strip(args[m]) for m in range(i, j)], _strip(args[j])
                if any(a.kind != K.DECL_REF_EXPR or a.referenced is None or a.referenced.type.kind != cl.TypeKind.CONSTANTARRAY for a in arrs): ok = False; break
                if n.kind != K.INTEGER_LITERAL: ok = False; break
                k = int(_txt(src, n))
                if any(k > a.referenced.type.element_count for a in arrs): ok = False; break
                stmt = None
                for x, p2 in _walk(caller):
                    if p2 is not None and p2.kind == K.COMPOUND_STMT and x.extent.start.offset <= call.extent.start.offset < x.extent.end.offset:
                        stmt = x
                if stmt is None: ok = False; break
                plan.append((stmt, call, args, arrs, k, ret))
            if not ok: continue
            ets = [re.sub(r"^const\s+|\s+const$", "", g.type.element_type.spelling) for g in grp]   # `const int a[]` too
            # the parameters
            edits.append((grp[0].extent.start.offset, nq.extent.end.offset,
                          ", ".join(f"topstack::GrowBuf<{et}>& {g.spelling}" for et, g in zip(ets, grp))))
            edits.append((body.extent.start.offset + 1, body.extent.start.offset + 1,
                          f"\n    int {nq.spelling} = static_cast<int>({grp[0].spelling}.size());"))
            for stmt, call, args, arrs, k, ret in plan:
                ls = src.rfind(b"\n", 0, stmt.extent.start.offset) + 1
                ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
                fill = ""; bufs = []
                for et, a in zip(ets, arrs):
                    buf = f"{a.spelling}_buf{done}"; bufs.append(buf)
                    fill += (f"topstack::GrowBuf<{et}> {buf};\n{ind}for (int topstack_i = 0; topstack_i < {k}; topstack_i++) {{\n"
                             f"{ind}    if (!{buf}.push({a.spelling}[topstack_i])) {ret}\n{ind}}}\n{ind}")
                    done += 1
                edits.append((stmt.extent.start.offset, stmt.extent.start.offset, fill))
                edits.append((args[i].extent.start.offset, args[j].extent.end.offset, ", ".join(bufs)))
            if "topstack/grow_buf.hpp" not in src.decode(errors="ignore"):
                edits.append((0, 0, "#include <topstack/grow_buf.hpp>\n"))
            _apply(path, src, edits)
            return done + array_params(path, flags)
    return 0


PASSES = [("doc_comments", doc_comments), ("brace_bodies", brace_bodies), ("qualify_std", qualify_std), ("do_while", do_while), ("for_pointer", for_pointer), ("switch", switch_if), ("field_defaults", field_defaults), ("split_decls", split_decls), ("null_flip", null_flip), ("main_args", main_args), ("main_root", main_root), ("array_len", array_len),
          ("globals", globals_struct), ("inline", inline_once), ("inline_value", inline_value), ("array_params", array_params), ("vector_bufs", vector_bufs), ("static", make_static), ("escape", escape_news), ("heap_init", heap_init),
          ("bool_helpers", bool_helpers), ("cout_args", cout_args), ("cin_locals", cin_locals),
          ("assert", assert_if), ("narrow_fields", narrow_fields),
          ("narrowed_copies", narrowed_copies), ("unique_locals", unique_locals), ("size_loops", size_loops)]


def apply_all(path: Path, flags):
    done = []
    for name, fn in PASSES:
        k = fn(path, flags)
        if k: done.append((name, k))
    t = re.sub(rb"\n[ \t]*\n([ \t]*\n)+", b"\n\n", path.read_bytes())
    path.write_bytes(t)
    return done

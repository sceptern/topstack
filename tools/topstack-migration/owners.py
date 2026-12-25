"""V75: one object handed about by pointer, C's way of having a class.

    Stack* s = createStack(8);  push(s, 1);  free(s->items);  free(s);
becomes
    Stack s;  createStack(s, 8);  push(s, 1);

for a struct that holds an array, when every pointer to one is a local or a parameter, never stored anywhere and
never made to point at another object. The object lives where it was made and is passed by reference, so its array
has one owner that is easy to see: arrays_to_vectors can then turn it into a buffer that knows its length.
"""
import re, sys
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, ROOT, _walk, _kids, _strip, _apply, _semi_end, _indent_at, _body, _mine, _scalar, _in_lambda
from array_rewrites import Unit, refused, fresh, nid, _whole, DEBUG

TK = cl.TypeKind
FREE = ("heap_delete", "free")


class Refuse(Exception): pass


def _rec(t):
    """The struct a pointer type points at, or None."""
    t = t.get_canonical()
    if t.kind != TK.POINTER: return None
    p = t.get_pointee().get_canonical()
    return p.get_declaration() if p.kind == TK.RECORD else None


def _core(e):
    e = _strip(e)
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR) and [k for k in _kids(e) if k.kind != K.TYPE_REF]:
        e = _strip([k for k in _kids(e) if k.kind != K.TYPE_REF][-1])
    return e


def _null(u, e): return u.text(_core(e)).strip() in ("nullptr", "NULL", "0", "__null")


def owner_refs(path, flags):
    done = 0
    for _ in range(8):
        u = Unit(path, flags)
        if u.errs or not any(f.spelling in ("main", ROOT) for f in u.fns): return done
        for S in [c for c, p in _walk(u.tu.cursor) if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and _mine(c, path) and c.spelling and p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)]:
            fs = [k for k in _kids(S) if k.kind == K.FIELD_DECL]
            def array(t):
                c = t.get_canonical()
                if c.kind == TK.POINTER:
                    e = c.get_pointee().get_canonical(); r = _rec(c)
                    return _scalar(e) or e.kind == TK.POINTER and _scalar(e.get_pointee()) or r is not None and r.hash != S.hash and not any(_rec(k.type) is not None for k in _kids(r) if k.kind == K.FIELD_DECL)
                return re.match(r"(const )?std::(vector|__cxx11::basic_string|basic_string)<", c.spelling) is not None
            if not any(array(f.type) for f in fs) or any(k.kind in (K.CXX_BASE_SPECIFIER, K.DESTRUCTOR) for k in _kids(S)): continue
            try: edits = _owner(u, path, S)
            except Refuse as e:
                if DEBUG: print(f"    [owner_refs] {S.spelling}: {e}", file=sys.stderr)
                continue
            if not edits: continue
            _apply(path, u.src, sorted(set(edits), key=lambda e: (e[0], e[1])))
            if refused(path, u.src, flags, "owner_refs"): continue
            done += 1; break
        else: return done
    return done


def _owner(u, path, S):
    src, name = u.src, S.spelling
    is_p = lambda t: (lambda r: r is not None and r.canonical.hash == S.canonical.hash)(_rec(t))
    ptrs, makers = {}, {}
    for c, p in _walk(u.tu.cursor):
        if c.kind in (K.FIELD_DECL, K.VAR_DECL, K.PARM_DECL) and _mine(c, path):
            t = c.type.get_canonical()
            if is_p(t):
                if c.kind == K.FIELD_DECL or c.kind == K.VAR_DECL and (p.kind != K.DECL_STMT or "static" in u.text(p).split()): raise Refuse(f"`{c.spelling}` keeps a pointer to one")
                ptrs[c.hash] = c
            elif re.search(rf"\b{re.escape(name)}\b", t.spelling) and "*" in t.spelling: raise Refuse(f"`{c.spelling}` is a {t.spelling}")
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path) and is_p(c.result_type): makers.setdefault(c.canonical.hash, []).append(c)
    if not ptrs: return []
    for h in makers:
        if h not in u.defs or makers[h][0].kind != K.FUNCTION_DECL: raise Refuse("a function gives one back")
    edits, gone = [], set()
    cut = lambda n: gone.update(nid(x) for x, _ in _walk(n))
    def isp(e):
        e = _core(e); return e if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in ptrs else None
    def makes(e):
        e = _core(e)
        if e.kind == K.CALL_EXPR and e.spelling == "heap_new": return "new", e
        if e.kind == K.CXX_NEW_EXPR: return "new", e
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.canonical.hash in makers: return "call", e
        return None
    def test(e):
        """What a test of a pointer to the object for null says: False for `p == NULL`, True for `p`; None otherwise."""
        x = _strip(e)
        while x.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(x)) == 1: x = _strip(_kids(x)[0])
        if isp(x) and x.type.get_canonical().kind == TK.POINTER: return True
        if x.kind == K.UNARY_OPERATOR and u.text(x).startswith("!") and isp(_kids(x)[0]): return False
        if x.kind == K.BINARY_OPERATOR and u.op(x) in ("==", "!="):
            a, b = _kids(x)
            if isp(a) and _null(u, b) or isp(b) and _null(u, a): return u.op(x) == "!="
        return None
    def fresh_array_test(e):
        """`!s->items` right after it was made: running out of memory stops the program by itself."""
        x = _strip(e); a = None
        while x.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(x)) == 1: x = _strip(_kids(x)[0])
        if x.kind == K.UNARY_OPERATOR and u.text(x).startswith("!"): a = _core(_kids(x)[0])
        elif x.kind == K.BINARY_OPERATOR and u.op(x) == "==" and _null(u, _kids(x)[1]): a = _core(_kids(x)[0])
        return a is not None and a.kind == K.MEMBER_REF_EXPR and a.type.get_canonical().kind == TK.POINTER and _kids(a) and isp(_kids(a)[0]) is not None
    made = {}                                             # local -> its one making
    def inner(n): return src[n.extent.start.offset + 1:n.extent.end.offset - 1].decode().strip() if n.kind == K.COMPOUND_STMT else src[n.extent.start.offset:_semi_end(src, n.extent.end.offset)].decode().strip()
    maker = lambda n: u.fn(n) is not None and u.fn(n).canonical.hash in makers
    def visit(x, p):
        if nid(x) in gone: return
        if x.kind == K.IF_STMT and len(_kids(x)) >= 2:
            ks = _kids(x); t = test(ks[0])
            if t is None and maker(x) and len(ks) == 2 and fresh_array_test(ks[0]): t = False
            if t is not None:
                tested.update(y.spelling for y, _ in _walk(ks[0]) if y.kind == K.DECL_REF_EXPR)
                live = ks[1] if t else ks[2] if len(ks) > 2 else None
                lo, hi = x.extent.start.offset, _semi_end(src, x.extent.end.offset)
                if live is None: edits.append((lo, hi, "" if p is not None and p.kind == K.COMPOUND_STMT else ";")); cut(x); return
                a, b = live.extent.start.offset, _semi_end(src, live.extent.end.offset)
                for k in ks:
                    if nid(k) != nid(live): cut(k)
                edits.append((lo, a, "")); edits.append((b, max(hi, b), "")); visit(live, x); return
        t = test(x) if x.kind in (K.BINARY_OPERATOR, K.UNARY_OPERATOR) else None
        if t is not None: tested.update(y.spelling for y, _ in _walk(x) if y.kind == K.DECL_REF_EXPR)
        if t is not None: edits.append((x.extent.start.offset, x.extent.end.offset, "true" if t else "false")); cut(x); return
        if x.kind == K.DECL_STMT and any(k.hash in ptrs for k in _kids(x)):
            ds = _kids(x)
            if len(ds) != 1 or p.kind != K.COMPOUND_STMT: raise Refuse("declared with others")
            v = ds[0]; i = [k for k in _kids(v) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
            lo, hi = _whole(u, x); m = makes(i[-1]) if i else None; own = maker(x)
            if i and m is None and not _null(u, i[-1]): raise Refuse(f"`{v.spelling}` points at another object")
            if m: made.setdefault(v.hash, []).append(m)
            if own: t = "" if m is None or m[0] == "new" else f"{call(m[1], v.spelling)};"            # V78: a maker that has another one make it
            else: t = f"{name} {v.spelling};" + (f"\n{_indent_at(src, lo)}{call(m[1], v.spelling)};" if m and m[0] == "call" else "")
            if m and m[0] == "new" and re.search(r"\w", re.sub(r"^[^(]*\(|\)\s*$", "", u.text(m[1]).split(">", 1)[-1])) and not re.fullmatch(r".*\(\s*\)|.*\(\s*\w+\s*\{\s*\}\s*\)", u.text(m[1]), re.S): raise Refuse("made with values")
            edits.append((lo, hi, t)); cut(x)
            if m and m[0] == "call": [visit(a, m[1]) for a in ()]
            return
        if x.kind == K.BINARY_OPERATOR and u.op(x) == "=" and isp(_kids(x)[0]):
            v = isp(_kids(x)[0]); r = _kids(x)[1]; m = makes(r)
            if not u.is_stmt(x) or v.referenced.kind != K.VAR_DECL: raise Refuse(f"`{v.spelling}` changes")
            lo, hi = _whole(u, x)
            if m is None:
                if _null(u, r): edits.append((lo, hi, "")); cut(x); return
                raise Refuse(f"`{v.spelling}` changes")
            made.setdefault(v.referenced.hash, []).append(m)
            edits.append((lo, hi, "" if m[0] == "new" else f"{call(m[1], v.spelling)};")); cut(x); return
        if x.kind in (K.CALL_EXPR, K.CXX_DELETE_EXPR) and (x.spelling in FREE or x.kind == K.CXX_DELETE_EXPR):
            a = list(x.get_arguments()) if x.kind == K.CALL_EXPR else _kids(x)
            if a and isp(a[0]):
                if not u.is_stmt(x):
                    if u.up(x) is not None and u.up(x).kind == K.IF_STMT: edits.append((x.extent.start.offset, _semi_end(src, x.extent.end.offset), ";")); cut(x); return
                    raise Refuse("freed inside an expression")
                edits.append((*_whole(u, x), "")); cut(x); return
        if x.kind == K.RETURN_STMT and maker(x) and not _in_lambda(x):
            if _kids(x) and _null(u, _kids(x)[0]):              # V78: no object: a caller that does not ask would follow a null pointer next
                nulls.add(u.fn(x).canonical.hash); edits.append((*_whole(u, x), "std::abort();")); cut(x); return
            if not _kids(x) or not isp(_kids(x)[0]) or isp(_kids(x)[0]).referenced.kind != K.VAR_DECL: raise Refuse("a maker gives back something else")
            names.setdefault(u.fn(x).canonical.hash, set()).add(isp(_kids(x)[0]).referenced.hash)
            last = nid(x) == nid(_kids(_body(u.fn(x)))[-1]); edits.append((*_whole(u, x), "" if last else "return;")); cut(x); return
        if x.kind == K.MEMBER_REF_EXPR and _kids(x) and isp(_kids(x)[0]):
            b = _kids(x)[0]; e = x.extent.end.offset - len(x.spelling); gap = src[b.extent.end.offset:e]
            if gap.strip() != b"->": raise Refuse("member")
            edits.append((x.extent.start.offset, e, f"{isp(b).spelling}.")); cut(b); return
        if x.kind == K.UNARY_OPERATOR and u.text(x).startswith("*") and isp(_kids(x)[0]):
            edits.append((x.extent.start.offset, x.extent.end.offset, isp(_kids(x)[0]).spelling)); cut(x); return
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in u.defs:
            if x.referenced.canonical.hash in makers: raise Refuse("a new object is used at once")
            for a, q in zip(x.get_arguments(), x.referenced.get_arguments()):
                if not is_p(q.type): visit(a, x); continue
                c = _core(a)
                if isp(a): cut(a); continue
                if c.kind == K.UNARY_OPERATOR and u.text(c).startswith("&"):
                    o = _core(_kids(c)[0])
                    if o.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): edits.append((a.extent.start.offset, a.extent.end.offset, re.sub(r"^&\s*\(?\s*|\)$", "", u.text(c)) if o.kind == K.DECL_REF_EXPR else re.sub(r"^&\s*", "", u.text(c)))); cut(a); continue
                raise Refuse(f"`{u.text(a)}` handed to {x.spelling}")
            return
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and (x.referenced.hash in ptrs or x.referenced.canonical.hash in makers): raise Refuse(f"use of `{x.spelling}` at line {x.location.line}")
        if x.kind == K.UNARY_OPERATOR and u.text(x).startswith("&") and _kids(x) and _kids(x)[0].type.get_canonical().get_declaration().canonical.hash == S.canonical.hash: raise Refuse("its address is taken")
        for k in _kids(x): visit(k, x)
    names = {}; callers = {}; nulls = set(); tested = set()
    def call(c, v):
        a = [z for z in c.get_arguments()]; t = u.text(c); base = c.extent.start.offset; es = []
        for z in a:                                              # V78: `mul(a, b)`, `create(a->rows)`: the objects are references by then
            if isp(z): continue
            for y, q in _walk(z):
                if y.kind != K.DECL_REF_EXPR or not isp(y): continue
                g = re.match(rb"\s*->\s*", src[y.extent.end.offset:])
                if not g: raise Refuse("a maker takes one")
                es.append((y.extent.end.offset - base, y.extent.end.offset - base + g.end()))
        b = t.encode()
        for x0, x1 in sorted(set(es), reverse=True): b = b[:x0] + b"." + b[x1:]
        t = b.decode(); i = t.index("("); callers.setdefault(c.referenced.canonical.hash, set()).add(v)
        return f"{t[:i + 1]}{v}{', ' if a else ''}{t[i + 1:]}"
    for f in u.fns: visit(_body(f), f)
    for h, vs in made.items():
        if len(vs) > 1: raise Refuse("made more than once")
    for h in nulls:
        if callers.get(h, set()) & tested: raise Refuse("a maker may give back null, and a caller asks")
    for h in makers:
        if len(names.get(h, ())) != 1: raise Refuse("a maker gives back different objects")
    # one made in a loop or a branch would be another object each time; a declaration there is fine, an assignment is not
    for c, p in _walk(u.tu.cursor):
        if c.kind == K.PARM_DECL and c.hash in ptrs:
            f = c.semantic_parent; edits.append((c.extent.start.offset, c.extent.end.offset, f"{name}& {c.spelling}"))
        if c.kind == K.FUNCTION_DECL and _mine(c, path) and c.canonical.hash in makers:
            h = c.canonical.hash; v = next(iter(names[h])); toks = list(c.get_tokens())
            i = next(i for i, t in enumerate(toks) if t.extent.start.offset == c.location.offset)
            pre = re.match(r"(?:(?:static|inline)\s+)*", src[c.extent.start.offset:c.location.offset].decode())[0]
            edits.append((c.extent.start.offset, c.location.offset, pre + "void "))
            o = toks[i + 1].extent.end.offset; empty = src[o:o + 6].replace(b" ", b"").startswith(b"void)")
            if empty: edits.append((o, src.index(b")", o), f"{name}& {ptrs[v].spelling}"))
            else: edits.append((o, o, f"{name}& {ptrs[v].spelling}" + (", " if list(c.get_arguments()) else "")))
    return edits

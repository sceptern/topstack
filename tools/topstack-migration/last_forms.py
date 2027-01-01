"""V105: what the verifier has no form for, written the way it reads it. These run at the end, on code that already uses TopStack.

  number_refs2    `const uint64_t& n` of a number is `uint64_t n`, also in a constructor and where a call gives a field (`f(t.n, out)`): when nothing f reaches can write that field
  const_numbers   `f(const int n)` is `f(int n)`: the const only stops f changing its own copy
  plain_locals    `const Unit u = f(n);` of a plain struct loses the const, which only stops the function changing its own copy
  infinities      `std::numeric_limits<double>::infinity()` in a function is `(1.0 / 0.0)`, the same number
  float_values    `Point{0.5, 1}` with float fields: `Point{static_cast<float>(0.5), ..}`, what C++ does there
  cast_defaults   `uint first = static_cast<uint>(0);` of a field is `uint first = 0;`
  field_params    a parameter or local with the name of a field or method of its class gets a name of its own, and a local of a function one that is no method's (`int count`, `count()`)
  address_params  `void put(Queue* q, int x)` that every call gives `&q`, and that only uses `q->..`, takes a `Queue&`
  argument_steps  `put(q, n++);` of a number: `int k = n; n++; put(q, k);`
  default_values  `int f(int a, int b = 3)`: the 3 is written at the calls that leave it out
  short_names     `uint` is `unsigned int`, the name the checked code has
  constructor_first   a class that has a method in front of its constructor declares the constructor first: the order the checked code is compared in
  struct_choices  `Range r = even ? a : b;` of a plain struct: `Range r = b; if (even) { r = a; }`

What does not compile afterwards is undone."""
import re
import clang.cindex as cl
import aliases, plain_forms
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip, _indent_at, _body
from array_rewrites import Unit, _whole, fresh, refused, no_effects, nid, FUNC

TK = cl.TypeKind
NUMBERS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.DOUBLE, TK.FLOAT, TK.CHAR_S, TK.BOOL, TK.UCHAR, TK.SCHAR, TK.SHORT, TK.USHORT)
REFS = (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE, TK.POINTER)
CLASS = (K.CLASS_DECL, K.STRUCT_DECL)


def _inner(e):
    """e without the conversions and parentheses around it."""
    e = _strip(e)
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
    return e


def _declared(u, f):
    return [d for d, _ in _walk(u.tu.cursor) if d.kind == f.kind and _mine(d, u.path) and d.canonical.hash == f.canonical.hash]


def _lent(u, d):
    """A pointer or a reference to d is kept somewhere, or a lambda holds it."""
    for x, p in _walk(u.tu.cursor):
        if x.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or x.referenced is None or x.referenced.canonical.hash != d.canonical.hash: continue
        c, q = x, u.parent.get(nid(x))
        while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.MEMBER_REF_EXPR, K.CONDITIONAL_OPERATOR, K.CXX_STATIC_CAST_EXPR): c, q = q, u.parent.get(nid(q))
        if q is None: return True
        if q.kind == K.UNARY_OPERATOR and u.text(q).lstrip().startswith("&") or q.kind in (K.VAR_DECL, K.FIELD_DECL) and q.type.kind in REFS or q.kind == K.RETURN_STMT and u.fn(q) is not None and u.fn(q).result_type.kind in REFS: return True
        while q is not None and q.kind not in FUNC:
            if q.kind == K.LAMBDA_EXPR: return True
            q = u.parent.get(nid(q))
    return False


def _sets_objects(u, f):
    """f, or what it calls, may write a whole object that is not its own variable, or runs code that can't be seen."""
    todo, seen = [f], set()
    while todo:
        g = todo.pop()
        if g.canonical.hash in seen: continue
        seen.add(g.canonical.hash); d = u.defs.get(g.canonical.hash)
        if d is None: return True
        for x, _ in _walk(d):
            if x.kind in (K.LAMBDA_EXPR, K.CXX_DELETE_EXPR): return True
            if x.kind == K.CALL_EXPR:
                r = x.referenced
                if r is None or r.kind not in FUNC: return True
                if r.kind == K.CXX_METHOD and r.is_virtual_method(): return True
                if _mine(r, u.path) and r.canonical.hash in u.defs: todo.append(r)
                elif _mine(r, u.path) and r.kind != K.CONSTRUCTOR and x.spelling != "operator=": return True
            l = _kids(x)[0] if x.kind == K.BINARY_OPERATOR and u.op(x) == "=" else list(x.get_arguments())[0] if x.kind == K.CALL_EXPR and x.spelling in ("operator=", "swap") and list(x.get_arguments()) else None
            if l is None: continue
            t = l.type.get_canonical()
            if t.kind != TK.RECORD or not _mine(t.get_declaration(), u.path): continue
            e = _inner(l)
            if e.kind != K.DECL_REF_EXPR or e.referenced is None or e.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or e.referenced.type.kind in REFS or u.fn(e.referenced) is None: return True
    return False


def _writes_field(u, f, d):
    """f, or what it calls, may write the field d of an object that is not its own variable."""
    todo, seen = [f], set()
    while todo:
        g = u.defs.get((h := todo.pop().canonical.hash))
        if g is None or h in seen: continue
        seen.add(h)
        for x, _ in _walk(g):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in FUNC: todo.append(x.referenced)
            if x.kind != K.MEMBER_REF_EXPR or x.referenced is None or x.referenced.canonical.hash != d.canonical.hash or aliases._read_only(u, x): continue
            o = x
            while o.kind == K.MEMBER_REF_EXPR and o.referenced is not None and o.referenced.kind == K.FIELD_DECL and _kids(o): o = _inner(_kids(o)[0])
            if o.kind != K.DECL_REF_EXPR or o.referenced is None or o.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or o.referenced.type.kind in REFS or u.fn(o.referenced) is None or o.referenced.storage_class == cl.StorageClass.STATIC: return True
    return False


def _steady(u, c, k, f, memo):
    """The k-th argument of the call c has one value as long as f runs."""
    a = list(c.get_arguments())
    if k >= len(a): return False
    e = _inner(a[k])
    while e.kind in (K.CXX_STATIC_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.CSTYLE_CAST_EXPR) and e.type.kind not in REFS and _kids(e): return True
    if e.kind in (K.INTEGER_LITERAL, K.FLOATING_LITERAL, K.CHARACTER_LITERAL, K.CXX_BOOL_LITERAL_EXPR): return True
    if e.kind == K.BINARY_OPERATOR: return u.op(e) not in ("=", "")
    if e.kind == K.UNARY_OPERATOR: return u.text(e).lstrip()[:1] in "-!~" and not u.text(e).lstrip().startswith("--")
    if e.kind == K.CALL_EXPR: return e.referenced is not None and e.referenced.kind in FUNC and e.referenced.kind != K.CONSTRUCTOR and e.referenced.result_type.kind not in REFS
    if e.kind == K.DECL_REF_EXPR:
        r = e.referenced
        if r is not None and r.kind == K.ENUM_CONSTANT_DECL: return True
        return r is not None and r.kind in (K.VAR_DECL, K.PARM_DECL) and r.type.kind not in REFS and (r.type.is_const_qualified() or u.fn(r) is not None and r.storage_class != cl.StorageClass.STATIC and not _lent(u, r) and not aliases.meanwhile(u, c, k, f, memo))
    if e.kind != K.MEMBER_REF_EXPR or e.referenced is None or e.referenced.kind != K.FIELD_DECL or e.referenced.type.kind in REFS: return False
    d, o = e.referenced, e
    while o.kind == K.MEMBER_REF_EXPR and o.referenced is not None and o.referenced.kind == K.FIELD_DECL and _kids(o): o = _inner(_kids(o)[0])
    if o.kind != K.DECL_REF_EXPR or o.referenced is None or o.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or o.referenced.type.kind == TK.POINTER: return False
    return not _lent(u, d) and not _writes_field(u, f, d) and not _sets_objects(u, f)


def number_refs2(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None; memo = {}
        if u.errs: return n
        calls, names = {}, {}
        for c, _ in _walk(u.tu.cursor):
            if not _mine(c, path) or c.kind not in (K.CALL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or c.referenced is None or c.referenced.kind not in FUNC: continue
            if c.kind == K.CALL_EXPR: calls.setdefault(c.referenced.canonical.hash, []).append(c)
            else: names[c.referenced.canonical.hash] = names.get(c.referenced.canonical.hash, 0) + 1
        for f in u.fns:
            h = f.canonical.hash; cs = calls.get(h, [])
            if f.kind == K.DESTRUCTOR or f.kind == K.CXX_METHOD and f.is_virtual_method() or f.spelling.startswith("operator") or f.result_type.kind in REFS or names.get(h, 0) > len(cs): continue
            if f.kind == K.CONSTRUCTOR and (re.search(rf"(?:heap_new|make|Escape|emplace\w*)\s*<\s*{re.escape(f.semantic_parent.spelling)}\b|\bemplace".encode(), u.src) or any(x.kind == K.FIELD_DECL and x.type.kind in REFS for x in _kids(f.semantic_parent))): continue
            for k, q in enumerate(f.get_arguments()):
                if (h, k) in skip or not q.spelling or q.type.kind != TK.LVALUEREFERENCE or not q.type.get_pointee().is_const_qualified() or q.type.get_pointee().get_canonical().kind not in (*NUMBERS, TK.ENUM): continue
                if _lent(u, q) or not all(_steady(u, c, k, f, memo) for c in cs): continue
                ed = []
                for d in _declared(u, f):
                    p = list(d.get_arguments())[k]; t = u.text(p); m = re.fullmatch(r"(?:const\s+([\w:\s]+?)|([\w:\s]+?)\s+const)\s*&\s*(\w*)(.*)", t, re.S)
                    if not m: ed = None; break
                    ed.append((p.extent.start.offset, p.extent.end.offset, f"{(m[1] or m[2]).strip()} {m[3]}{m[4]}".rstrip()))
                if ed: skip.add((h, k)); hit = ed; break
            if hit: break
        if hit is None: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "number_refs2"): continue
        n += 1


def const_numbers(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for f, _ in _walk(u.tu.cursor):
        if f.kind not in FUNC or not _mine(f, path) or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
        for q in f.get_arguments():
            if not q.type.is_const_qualified() or q.type.get_canonical().kind not in NUMBERS: continue
            m = re.match(rb"const\s+", u.src[q.extent.start.offset:q.extent.end.offset])
            if m: edits.append((q.extent.start.offset, q.extent.start.offset + len(m[0]), ""))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "const_numbers") else len(edits)


def plain_locals(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or not v.type.is_const_qualified() or v.type.get_canonical().kind != TK.RECORD or not _mine(v.type.get_canonical().get_declaration(), path): continue
        m = re.match(rb"const\s+", u.src[v.extent.start.offset:v.location.offset])
        if m and not any(k.kind in FUNC for k in _kids(v.type.get_canonical().get_declaration())): edits.append((v.extent.start.offset, v.extent.start.offset + len(m[0]), ""))
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "plain_locals") else len(edits)


def infinities(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"infinity" not in u.src: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "infinity" or not _mine(c, path) or u.fn(c) is None or c.referenced is None or c.referenced.kind != K.CXX_METHOD: continue
        T = c.referenced.result_type.get_canonical().kind
        if T in (TK.DOUBLE, TK.FLOAT): edits.append((c.extent.start.offset, c.extent.end.offset, "(1.0 / 0.0)" if T == TK.DOUBLE else "(1.0f / 0.0f)"))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "infinities") else len(edits)


def float_values(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"float" not in u.src: return 0
    for i, _ in _walk(u.tu.cursor):
        if i.kind != K.INIT_LIST_EXPR or not _mine(i, path) or u.fn(i) is None: continue
        d = i.type.get_canonical().get_declaration(); fs = [k for k in _kids(d) if k.kind == K.FIELD_DECL] if i.type.get_canonical().kind == TK.RECORD and _mine(d, path) else []
        for f, v in zip(fs, _kids(i)):
            if f.type.get_canonical().kind == TK.FLOAT and re.fullmatch(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?|-?\d+\.", u.text(v).strip()): edits.append((v.extent.start.offset, v.extent.end.offset, f"static_cast<float>({u.text(v).strip()})"))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "float_values") else len(edits)


def cast_defaults(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.FIELD_DECL or not _mine(c, path) or not _kids(c) or c.type.get_canonical().kind not in (TK.UINT, TK.ULONG, TK.ULONGLONG, TK.UCHAR, TK.USHORT, TK.SHORT, TK.LONG, TK.LONGLONG, TK.INT): continue
        i = _kids(c)[-1]; m = re.fullmatch(r"static_cast<[\w:\s]+>\(\s*(\d+)[uUlL]*\s*\)", u.text(i))
        if m and int(m[1]) < 128: edits.append((i.extent.start.offset, i.extent.end.offset, m[1]))
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "cast_defaults") else len(edits)


def _members(c, seen=()):
    """The names of the fields and methods of the class c and its bases."""
    out = set()
    for x in _kids(c):
        if x.kind in (K.FIELD_DECL, K.CXX_METHOD): out.add(x.spelling)
        if x.kind == K.CXX_BASE_SPECIFIER:
            b = x.type.get_canonical().get_declaration()
            if b.hash not in seen: out |= _members(b.get_definition() or b, (*seen, c.hash))
    return out


def field_params(path, flags):
    u = Unit(path, flags); edits = []; n = 0
    if u.errs: return 0
    methods = {m.spelling for c, _ in _walk(u.tu.cursor) if c.kind in CLASS and c.is_definition() and _mine(c, path) for m in _kids(c) if m.kind == K.CXX_METHOD}
    for f in u.fns:
        c = f.semantic_parent
        if f.kind != K.FUNCTION_DECL and (c is None or c.kind not in CLASS): continue
        names = methods if f.kind == K.FUNCTION_DECL else _members(c.get_definition() or c)
        own = [d for d, _ in _walk(f) if d.kind in (K.PARM_DECL, K.VAR_DECL) and d.spelling in names and u.src[d.location.offset:d.location.offset + len(d.spelling)] == d.spelling.encode()]
        if own and any(x.kind == K.LAMBDA_EXPR for x, _ in _walk(f)): continue
        for d in own:
            w = len(d.spelling); new = f"{d.spelling}_in" if d.kind == K.PARM_DECL else f"{d.spelling}_here"
            if re.search(rb"\b%s\b" % new.encode(), u.src): new = fresh(u.src, d.spelling)
            refs = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
            if any(u.src[x.location.offset:x.location.offset + w] != d.spelling.encode() for x in refs): continue      # (in a macro)
            edits += [(a, a + w, new) for a in {d.location.offset, *(x.location.offset for x in refs)}]; n += 1
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "field_params") else n


def returned_choices(path, flags):
    """`return low ? neg(r) : r;` of a struct or a text: `if (low) { return neg(r); } return r;`"""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for r, p in _walk(u.tu.cursor):
        if r.kind != K.RETURN_STMT or not _mine(r, path) or not _kids(r): continue
        t = _kids(r)[0].type.get_canonical(); i = _inner(_kids(r)[0]); f = u.fn(r)
        while i.kind == K.CALL_EXPR and i.referenced is not None and i.referenced.kind == K.CONSTRUCTOR and len(_kids(i)) == 1: i = _inner(_kids(i)[0])
        if i.kind != K.CONDITIONAL_OPERATOR or t.kind != TK.RECORD or f is None or f.kind not in FUNC or f.result_type.kind in REFS or not _mine(t.get_declaration(), path): continue
        if any(x.kind == K.LAMBDA_EXPR for x, _ in _walk(r)) or any(_inner(k).type.get_canonical().spelling.replace("const ", "") != t.spelling.replace("const ", "") for k in _kids(i)[1:]): continue
        c, a, b = (u.text(k).strip() for k in _kids(i)); s, e = _whole(u, r); ind = _indent_at(u.src, s); block = p is not None and p.kind == K.COMPOUND_STMT
        edits.append((s, e, ("" if block else "{ ") + f"if ({c}) {{\n{ind}    return {a};\n{ind}}}\n{ind}return {b};" + ("" if block else " }")))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "returned_choices") else len(edits)


def named_makes(path, flags):
    """`Point p = Point{x, y};` of a plain struct is `Point p{x, y};`"""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
        d = v.type.get_canonical().get_declaration(); a = v.location.offset + len(v.spelling.encode()); m = re.match(rb"\s*=\s*([\w:]+)\s*(?=\{)", u.src[a:v.extent.end.offset])
        if m is None or v.type.get_canonical().kind != TK.RECORD or not _mine(d, path) or m[1].decode().split("::")[-1] != d.spelling or any(x.kind in (K.CONSTRUCTOR, K.CXX_BASE_SPECIFIER) for x in _kids(d)): continue
        if u.src[v.extent.end.offset - 1:v.extent.end.offset] != b"}" or re.match(r"(?:static|const)\b", u.text(p)): continue
        edits.append((a, a + len(m[0]), ""))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "named_makes") else len(edits)


def returned_empty(path, flags):
    """`return R{};` of a plain struct whose every field has a starting value: `R none; return none;`"""
    u = Unit(path, flags); edits = []; k = 0
    if u.errs: return 0
    for r, p in _walk(u.tu.cursor):
        if r.kind != K.RETURN_STMT or not _mine(r, path) or not _kids(r): continue
        t = _kids(r)[0].type.get_canonical(); d = t.get_declaration(); m = re.fullmatch(r"return\s+([\w:]+)\s*(?:\{\s*\}|\(\s*\))", u.text(r).strip().rstrip(";").strip())
        if m is None or d.kind not in CLASS or not _mine(d, path) or m[1].split("::")[-1] != d.spelling or any(x.kind in (*FUNC, K.CXX_BASE_SPECIFIER) for x in _kids(d)): continue
        fs = [x for x in _kids(d) if x.kind == K.FIELD_DECL]
        if not fs or any(f.type.get_canonical().kind != TK.RECORD and not [x for x in _kids(f) if x.kind.is_expression()] for f in fs): continue
        nm = fresh(u.src, "none") + (str(k) if k else ""); k += 1; s, e = _whole(u, r); block = p is not None and p.kind == K.COMPOUND_STMT
        edits.append((s, e, ("" if block else "{ ") + f"{m[1]} {nm}; return {nm};" + ("" if block else " }")))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "returned_empty") else len(edits)


def struct_choices(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for v, p in _walk(u.tu.cursor):
            if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or v.extent.start.offset in skip or v.storage_class == cl.StorageClass.STATIC: continue
            t = v.type.get_canonical(); up = u.parent.get(nid(p))
            if t.kind != TK.RECORD or not _mine(t.get_declaration(), path) or up is None or up.kind != K.COMPOUND_STMT or any(x.kind in (*FUNC, K.CXX_BASE_SPECIFIER) for x in _kids(t.get_declaration())): continue
            i = _inner(_kids(v)[-1]) if _kids(v) else None
            while i is not None and i.kind == K.CALL_EXPR and i.referenced is not None and i.referenced.kind == K.CONSTRUCTOR and len(_kids(i)) == 1: i = _inner(_kids(i)[0])
            if i is None or i.kind != K.CONDITIONAL_OPERATOR: continue
            c, a, b = _kids(i)
            if not re.fullmatch(r"\w+(?:\.\w+)*", u.text(a).strip()) or not re.fullmatch(r"\w+(?:\.\w+)*", u.text(b).strip()): continue
            skip.add(v.extent.start.offset); s, e = _whole(u, p); nl = "\n" + _indent_at(u.src, s); T = re.sub(r"^const ", "", v.type.spelling); q = u.text(c).strip(); pre = ""
            if not re.fullmatch(r"\w+", q): pre, q = f"bool {(w := fresh(u.src, 'either'))} = {q};{nl}", w
            hit = [(s, e, f"{pre}{T} {v.spelling} = {u.text(b).strip()};{nl}if ({q}) {{ {v.spelling} = {u.text(a).strip()}; }}")]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "struct_choices"): continue
        n += 1
    return n


def address_params(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None; calls, refs = {}, {}
        if u.errs: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path): calls.setdefault(c.referenced.canonical.hash, []).append(c)
            if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and c.referenced is not None and c.referenced.kind in FUNC and _mine(c, path): refs[c.referenced.canonical.hash] = refs.get(c.referenced.canonical.hash, 0) + 1
        for f in u.fns:
            h = f.canonical.hash; cs = calls.get(h, [])
            if f.kind != K.FUNCTION_DECL or not cs or refs.get(h, 0) != len(cs): continue
            for k, q in enumerate(f.get_arguments()):
                t = q.type.get_canonical()
                if (f.spelling, k) in skip or not q.spelling or t.kind != TK.POINTER or t.get_pointee().get_canonical().kind != TK.RECORD or not _mine(t.get_pointee().get_canonical().get_declaration(), path): continue
                skip.add((f.spelling, k)); ed = []; ok = True
                for c in cs:                                                         # `&x` of a variable, or this very parameter handed on by the function itself
                    a = list(c.get_arguments()); e = _inner(a[k]) if k < len(a) else None
                    m = re.fullmatch(r"&\s*(\w+)", u.text(e).strip()) if e is not None and e.kind == K.UNARY_OPERATOR else None
                    if m and (x := _inner(_kids(e)[0])).kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and x.referenced.type.get_canonical().kind != TK.POINTER: ed.append((e.extent.start.offset, e.extent.end.offset, m[1]))
                    elif e is None or e.kind != K.DECL_REF_EXPR or e.referenced is None or e.referenced.hash != q.hash: ok = False; break
                for x, _ in _walk(f) if ok else ():
                    if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != q.hash: continue
                    p = u.up(x); g = re.match(rb"\s*->\s*", u.src[x.extent.end.offset:x.extent.end.offset + 20])
                    if p is not None and p.kind == K.MEMBER_REF_EXPR and g: ed.append((x.extent.end.offset, x.extent.end.offset + g.end(), ".")); continue
                    if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.canonical.hash == h: continue
                    s = u.stmt(x)                                                       # `if (q == nullptr) { std::abort(); }`: an address is never null
                    if s is not None and s.kind == K.IF_STMT and len(_kids(s)) == 2 and re.fullmatch(r"if\((?:%s==(?:nullptr|NULL)|!%s)\)\{?std::abort\(\);\}?" % (q.spelling, q.spelling), re.sub(r"\s", "", u.text(s))): ed.append((*_whole(u, s), "")); continue
                    ok = False; break
                for d in _declared(u, f) if ok else ():
                    p = list(d.get_arguments())[k]; o = u.src.rfind(b"*", p.extent.start.offset, p.extent.end.offset)
                    if o < 0 or "=" in u.text(p): ok = False; break
                    ed.append((o, o + 1, "&"))
                if ok: hit = ed; break
            if hit: break
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "address_params"): continue
        n += 1


def default_values(path, flags):
    u = Unit(path, flags); edits = []; n = 0
    if u.errs: return 0
    LIT = re.compile(r"-?[\d.]+(?:[eE][-+]?\d+)?[uUlLfF]*|true|false|nullptr|'(?:\\.|[^'\\])'|\"(?:\\.|[^\"\\])*\"|static_cast<[\w:\s]+>\(-?[\d.]+[uUlLfF]*\)")
    for f in u.fns:
        if f.kind != K.FUNCTION_DECL or not f.spelling.strip() or b"topstack" not in u.src: continue
        ds = _declared(u, f); vals = {}; h = f.canonical.hash
        for d in ds:
            for i, q in enumerate(d.get_arguments()):
                m = re.search(r"\s*=\s*(.*)$", u.text(q), re.S)
                if m: vals[i] = m[1].strip(); edits.append((q.extent.start.offset + len(u.text(q)[:m.start()].encode()), q.extent.end.offset, "", h))
        if not vals: continue
        cs = [c for c, _ in _walk(u.tu.cursor) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == h and _mine(c, path)]
        names = sum(1 for c, _ in _walk(u.tu.cursor) if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.canonical.hash == h)
        ok = all(LIT.fullmatch(v) for v in vals.values()) and names == len(cs) and sum(1 for g in u.fns if g.spelling == f.spelling) == 1; total = len(list(f.get_arguments()))
        for c in cs if ok else ():
            given = [a for a in c.get_arguments() if u.text(a) and c.extent.start.offset <= a.extent.start.offset and a.extent.end.offset <= c.extent.end.offset - 1]
            more = [vals.get(i) for i in range(len(given), total)]; e = c.extent.end.offset - 1
            if None in more or u.src[e:e + 1] != b")": ok = False; break
            if more: edits.append((e, e, (", " if given else "") + ", ".join(more), h))
        if ok: n += 1
        else: edits = [x for x in edits if x[3] != h]
    if not edits: return 0
    _apply(path, u.src, sorted({x[:3] for x in edits}))
    return 0 if refused(path, u.src, flags, "default_values") else n


def argument_steps(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or b"topstack" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.extent.start.offset in skip or c.referenced is None or c.referenced.kind != K.FUNCTION_DECL or not _mine(c.referenced, path): continue
            p = u.parent.get(nid(c)); top = c
            while p is not None and (p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.VAR_DECL, K.DECL_STMT) or p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and _inner(_kids(p)[0]).kind == K.DECL_REF_EXPR): top, p = p, u.parent.get(nid(p))
            if p is None or p.kind != K.COMPOUND_STMT or top.kind == K.DECL_STMT and len(_kids(top)) != 1: continue
            a = list(c.get_arguments())
            for k, e in enumerate(a):
                x = _inner(e)
                m = re.fullmatch(r"(\+\+|--)?\s*(\w+(?:\.\w+)*)\s*(\+\+|--)?", u.text(x).strip()) if x.kind == K.UNARY_OPERATOR else None
                if not m or bool(m[1]) == bool(m[3]) or x.type.get_canonical().kind not in NUMBERS or list(c.referenced.get_arguments())[k].type.kind in REFS: continue
                last = m[2].split(".")[-1]
                if any(j != k and (not no_effects(o) or re.search(rf"\b{last}\b", u.text(o))) for j, o in enumerate(a)) or re.search(rf"\b{last}\b", u.text(top)[:c.extent.start.offset - top.extent.start.offset]): continue
                s = top.extent.start.offset; nl = "\n" + _indent_at(u.src, s); v = fresh(u.src, "was"); T = x.type.get_canonical().spelling
                hit = [(s, s, f"{T} {v} = {m[2]};{nl}{m[2]}{m[3]};{nl}" if m[3] else f"{m[1]}{m[2]};{nl}{T} {v} = {m[2]};{nl}"), (x.extent.start.offset, x.extent.end.offset, v)]; break
            if hit: break
        if hit is None: return n
        skip.add(c.extent.start.offset); _apply(path, u.src, hit)
        if refused(path, u.src, flags, "argument_steps"): continue
        skip.clear(); n += 1
    return n


def short_names(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.TYPE_REF or not _mine(c, path) or c.spelling not in ("uint", "ulong", "ushort") or c.referenced is None or c.referenced.location.file is None or _mine(c.referenced, path): continue
        a, b = c.extent.start.offset, c.extent.end.offset
        if u.src[a:b] == c.spelling.encode() and not re.match(rb"\s*[({]", u.src[b:b + 20]): edits.append((a, b, {"uint": "unsigned int", "ulong": "unsigned long", "ushort": "unsigned short"}[c.spelling]))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "short_names") else len(edits)


def constructor_first(path, flags):
    u = Unit(path, flags); edits = []; n = 0
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in CLASS or not c.is_definition() or not _mine(c, path): continue
        ms = [k for k in _kids(c) if k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE)]
        if not ms or ms[0].kind != K.CXX_METHOD or any(k.kind == K.FUNCTION_TEMPLATE for k in ms): continue
        late = [k for k in ms if k.kind == K.CONSTRUCTOR]; at = ms[0].extent.start.offset; out = ""
        for k in late:
            a, b = k.extent.start.offset, k.extent.end.offset
            if not u.text(k).endswith("}"): b = _whole(u, k)[1]
            out += f"{k.access_specifier.name.lower()}:\n    {u.text(k) if b == k.extent.end.offset else u.src[a:b].decode(errors='replace')}\n"; edits.append((a, b, ""))
        if late: edits.append((at, at, out + f"{ms[0].access_specifier.name.lower()}:\n    ")); n += 1
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "constructor_first") else n


RULES = [struct_choices, named_makes, returned_empty, address_params, default_values, argument_steps, number_refs2, const_numbers, plain_locals, infinities, float_values, cast_defaults, field_params, plain_forms.ctor_lists, short_names, constructor_first]


if __name__ == "__main__":                    # the rules alone, on a converted file: python3 last_forms.py FILE -- FLAGS
    import sys
    from pathlib import Path
    i = sys.argv.index("--")
    for r in RULES: print(r.__name__, r(Path(sys.argv[1]), sys.argv[i + 1:]))

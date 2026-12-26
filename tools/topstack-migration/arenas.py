"""V77: programs that allocate from an arena of their own.

An arena is a struct (or class) that holds a pointer into a block of bytes, and its allocator is a function (or method) that takes
the arena and a size, moves that pointer and returns untyped memory. Nothing is freed on its own: everything goes with the arena.
That is what a topstack::Scope does, so the arena itself goes: `(T*)alloc(a, n, sizeof(T), ...)` becomes an ordinary
`(T*)calloc(n, sizeof(T))`, `new (arena->Allocate(sizeof(T))) T(x)` an ordinary `new T(x)`, the arena is no longer passed
around, and its reset and free calls go. The other passes then see plain nodes and arrays, and shapes.py puts the nodes
that nothing deletes on the Scope's stack (`topstack::make`). Objects live until the root's Scope closes: a program that resets
its arena in a loop needs more memory than it did.
"""
import re, sys
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _body, _mine
from array_rewrites import Unit, refused, nid, _whole, own_macros, DEBUG

TK = cl.TypeKind
BYTES = (TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.CHAR_U, TK.VOID)
FUNC = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)


class Refuse(Exception): pass


def _split(t):
    """The parts of an argument list, at its own commas."""
    out, d, cur = [], 0, ""
    for ch in t:
        if ch in "([{": d += 1
        elif ch in ")]}": d -= 1
        if ch == "," and d == 0: out.append(cur.strip()); cur = ""
        else: cur += ch
    return [*out, cur.strip()] if cur.strip() or out else []


# ------------------------------------------------------------------ the macros (text, before anything parses the file)
def macros(t):
    """`#define new(a, n, t) (t *)alloc(a, n, sizeof(t), _Alignof(t))`, alloc a function of the file: its uses become
    `((T *)calloc(n, sizeof(T)))`, and the macro goes. Gives (text, uses)."""
    n = 0
    for m in list(re.finditer(r"^[ \t]*#[ \t]*define[ \t]+(\w+)\(([^)\n]*)\)[ \t]+((?:[^\n\\]|\\\n|\\.)*)\n", t, re.M)):
        name, ps, body = m[1], [p.strip() for p in m[2].split(",")], re.sub(r"\\\n", " ", m[3]).strip()
        body = re.sub(r"//.*$|/\*.*?\*/", "", body).strip()
        while re.fullmatch(r"\(.*\)", body, re.S) and _split(body[1:-1]) == [body[1:-1].strip()] and not re.match(r"\(\s*\w+\s*\*\s*\)", body): body = body[1:-1].strip()
        q = re.fullmatch(r"\(\s*(\w+)\s*\*\s*\)\s*(\w+)\s*\((.*)\)", body, re.S)
        if not q or q[1] not in ps or q[2] in ("malloc", "calloc", "realloc") or not re.search(rf"\b{q[2]}\s*\([^;{{}}]*\)\s*\{{", t): continue
        T = q[1]; args = _split(q[3])
        if not any(re.fullmatch(rf"(?:\(\w+\))?\s*sizeof\s*\(\s*{T}\s*\).*|.*sizeof\s*\(\s*{T}\s*\)", a) for a in args): continue
        first = next((p for p in ps if p != T and any(re.fullmatch(rf"&?\(?{p}\)?", a) for a in args)), None)      # the arena
        cnt = [p for p in ps if p not in (T, first)]
        if first is None or len(cnt) > 1 or args[0].strip("&() ") != first: continue
        k = cnt[0] if cnt else None
        if k and not any(re.search(rf"\b{k}\b", a) for a in args): continue
        # each use, the last first
        uses = [u for u in re.finditer(rf"(?<![\w.>]){name}\s*\(", t) if not (m.start() <= u.start() < m.end())]
        for u in reversed(uses):
            d, e = 1, u.end()
            while d and e < len(t): d += {"(": 1, ")": -1}.get(t[e], 0); e += 1
            a = _split(t[u.end():e - 1])
            if len(a) != len(ps): break
            v = dict(zip(ps, a)); c = v[k] if k else "1"
            t = t[:u.start()] + f"(({v[T]} *)calloc({c}, sizeof({v[T]})))" + t[e:]; n += 1
        else:
            m2 = re.search(rf"^[ \t]*#[ \t]*define[ \t]+{name}\(.*?(?<!\\)\n", t, re.M | re.S)
            if m2: t = t[:m2.start()] + t[m2.end():]
    return t, n


# ------------------------------------------------------------------ the rest (parsed)
def _ptr_to_bytes(t):
    t = t.get_canonical()
    return t.kind == TK.POINTER and t.get_pointee().get_canonical().kind in BYTES


def _rec(t):
    t = t.get_canonical()
    while t.kind in (TK.POINTER, TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): t = t.get_pointee().get_canonical()
    return t.get_declaration().canonical.hash if t.kind == TK.RECORD else None


def _blocks(t):
    """V85: blocks of bytes kept in a vector or behind a smart pointer."""
    return re.fullmatch(r"(?:const )?std::(?:vector|unique_ptr|deque|list)<(?:std::unique_ptr<)?(?:unsigned char|char|std::byte)(?: ?\*|\[\])?.*>", t.get_canonical().spelling) is not None and "basic_string" not in t.get_canonical().spelling


def _makes(c, types):
    """V85: c calls the arena's own `template <class T, class... A> T* create(A&&... a) { return new (allocate(sizeof(T), alignof(T))) T(std::forward<A>(a)...); }`
    (or a free one that takes the arena first): (T, the arguments that go to T's constructor)."""
    f = c.referenced
    if f is None or c.type.get_canonical().kind != TK.POINTER: return None
    own = f.kind == K.CXX_METHOD and f.semantic_parent.canonical.hash in types
    a = list(c.get_arguments())
    if not own:
        if f.kind != K.FUNCTION_DECL or not a or _rec(a[0].type) not in types: return None
        a = a[1:]
    T = c.type.get_pointee()
    tmpl = [x for x in (_kids(f.semantic_parent) if own else _kids(c.translation_unit.cursor)) if x.kind == K.FUNCTION_TEMPLATE and x.spelling == f.spelling]
    if len(tmpl) != 1: return None
    t = " ".join(k.spelling for k in tmpl[0].get_tokens()); b = t[t.find("{"):]
    m = re.search(r"\bnew \( .*? \) (\w+) ([({]) (?:(?:std :: )?forward < \w+ > \( (\w+) \) \.\.\.|(\w+) \.\.\.|) ?[)}] ;", b)
    if not m or b.count("new (") != 1 or re.search(r"\b(?:if|for|while)\b(?!.*\bnew \()", b[m.end():]): return None
    if (a and not (m[3] or m[4])): return None
    return T.spelling, a, m[2]


def find(u):
    """The arena types {hash: cursor}, and their allocators {function hash: cursor}."""
    recs = {}
    for c, _ in _walk(u.tu.cursor):
        if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and _mine(c, u.path):
            fs = [k for k in _kids(c) if k.kind == K.FIELD_DECL]
            if any(_ptr_to_bytes(f.type) or _blocks(f.type) for f in fs) and len(fs) <= 8: recs[c.canonical.hash] = c
    allocs, used = {}, {}
    for f in u.fns:
        if not _ptr_to_bytes(f.result_type): continue
        ps = list(f.get_arguments())
        if f.kind == K.CXX_METHOD: a = f.semantic_parent.canonical.hash
        else: a = next((_rec(p.type) for p in ps[:1] if p.type.get_canonical().kind in (TK.POINTER, TK.LVALUEREFERENCE)), None)
        if a not in recs or not any(p.type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG) for p in ps): continue
        # it moves one of the arena's fields, or hands on to a method that does
        moved = any(x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and _strip(_kids(x)[0]).kind == K.MEMBER_REF_EXPR
                    and (u.op(x).endswith("=") and u.op(x) not in ("==", "!=", "<=", ">=")) and _strip(_kids(x)[0]).referenced is not None
                    and _strip(_kids(x)[0]).referenced.semantic_parent.canonical.hash == a for x, _ in _walk(_body(f)))
        if moved: allocs[f.canonical.hash] = f; used[a] = recs[a]
        elif f.kind == K.CXX_METHOD: used.setdefault(None, []).append((a, f))
    for a, f in used.pop(None, []):
        if a in used: allocs[f.canonical.hash] = f
    return used, allocs


def _args(u, call): return [(a, u.text(a)) for a in call.get_arguments()]


def _count(sizes, T, ty):
    """The number of T's that the allocator's integer arguments ask for, as text, or None."""
    sz = rf"(?:\(\s*[\w ]+\s*\)\s*)?sizeof\s*\(?\s*(?:struct\s+)?{re.escape(T)}\s*\)?"
    rest = [s for s in sizes if not re.search(r"\b_?[Aa]lign_?of\b|\balignof\b", s)]
    has = [s for s in rest if re.search(sz, s)]
    if len(has) == 1:
        o = [s for s in rest if s is not has[0]]
        m = re.fullmatch(rf"(?:{sz}\s*\*\s*(.+)|(.+?)\s*\*\s*{sz})", has[0], re.S)
        if m and not o: return (m[1] or m[2]).strip()
        if re.fullmatch(sz, has[0]): return o[0] if len(o) == 1 else "1" if not o else o[0] if len(o) == 2 and re.fullmatch(r"\d+", o[1]) else None
    if not has and ty in BYTES and rest: return rest[0] if len(rest) == 1 or all(re.fullmatch(r"1|\d+", r) for r in rest[1:]) else None
    return None


def lower(path, flags, already=0):
    """The arenas of the file, gone. Gives (allocations rewritten, the arenas' names). already: how many macros() did."""
    u = Unit(path, flags)
    if u.errs: return 0, []
    types, allocs = find(u)
    if not types: return 0, []
    original = u.src                                      # the program's own macros written out: an argument in one has no place
    if own_macros(path, flags):
        u = Unit(path, flags)
        if u.errs: path.write_bytes(original); return 0, []
        types, allocs = find(u)
    names = sorted(c.spelling or "arena" for c in types.values())
    try: edits, n = _edits(u, types, allocs, already)
    except Refuse as e:
        if DEBUG: print(f"    [arenas] {', '.join(names)}: {e}", file=sys.stderr)
        path.write_bytes(original); return 0, []
    was = original
    es = sorted(set(edits), key=lambda e: (e[0], -e[1])); keep, end = [], -1
    for a, b, t in es:                                    # an edit inside a removed stretch goes with it
        if a < end: continue
        keep.append((a, b, t)); end = max(end, b)
    _apply(path, u.src, keep)
    if refused(path, was, flags, "arenas"): return 0, []
    return n, names


def _edits(u, types, allocs, n):
    src, edits = u.src, []
    is_arena = lambda t: _rec(t) in types
    gone = {f.canonical.hash for f in u.fns if f.canonical.hash in allocs or f.kind != K.FUNCTION_DECL and f.semantic_parent.canonical.hash in types}
    gone |= {f.canonical.hash for f in u.fns if is_arena(f.result_type)}
    # a function that only serves the arena: it takes one and no other pointer, and returns nothing or an arena
    for f in u.fns:
        ps = list(f.get_arguments())
        if f.kind == K.FUNCTION_DECL and ps and all(is_arena(p.type) or p.type.get_canonical().kind in (TK.INT, TK.LONG, TK.ULONG, TK.UINT) for p in ps) and \
                any(is_arena(p.type) for p in ps) and (f.result_type.get_canonical().kind == TK.VOID or is_arena(f.result_type)) and \
                not any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, u.path) and x.referenced.canonical.hash not in gone for x, _ in _walk(_body(f))): gone.add(f.canonical.hash)
    # parameters tested against null: `if (!a) return 0;` asks whether it may allocate
    asked = set()
    for f in u.fns:
        for p in f.get_arguments():
            if not is_arena(p.type) or p.type.get_canonical().kind != TK.POINTER: continue
            for x, _ in _walk(_body(f)):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == p.hash:
                    q = u.up(x)
                    if q is not None and (q.kind == K.UNARY_OPERATOR and u.text(q).startswith("!") or q.kind == K.IF_STMT
                                          or q.kind == K.CONDITIONAL_OPERATOR or q.kind == K.BINARY_OPERATOR and u.op(q) in ("==", "!=", "&&", "||")): asked.add(p.hash)
    # the block of bytes behind a local arena
    feeds = set()
    def cut(c): edits.append((*_whole(u, c), ""))
    def drop_param(lst, i, f_ps):
        """The span of the i-th of a list, with one comma."""
        a, b = lst[i]
        if i + 1 < len(lst): return a, lst[i + 1][0]
        k = i
        while k > 0 and f_ps[k - 1]: k -= 1               # those before it go too: from the comma after the last that stays
        return (lst[k - 1][1], b) if k > 0 else (a, b)
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, u.path): continue
        inside = u.fn(c)
        if inside is not None and inside.canonical.hash in gone and inside.hash != c.hash: continue
        if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.canonical.hash in types and p.kind == K.TRANSLATION_UNIT or c.kind == K.CLASS_DECL and c.canonical.hash in types:
            if p.kind == K.TRANSLATION_UNIT or p.kind == K.NAMESPACE: cut(c)
        elif c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) and is_arena(c.underlying_typedef_type): cut(c)
        elif c.kind in FUNC and c.canonical.hash in gone:
            if c.is_definition(): edits.append((c.extent.start.offset, c.extent.end.offset, ""))
            else: cut(c)
        elif c.kind in FUNC:
            ps = list(c.get_arguments()); lst = [(q.extent.start.offset, q.extent.end.offset) for q in ps]
            defn = u.defs.get(c.canonical.hash)
            flag = [is_arena(q.type) for q in ps]
            for i, q in enumerate(ps):
                if not flag[i]: continue
                dq = list(defn.get_arguments())[i] if defn is not None else None
                if dq is not None and dq.hash in asked: edits.append((*lst[i], f"bool {q.spelling}")); flag[i] = False
            for i, q in enumerate(ps):
                if flag[i]: edits.append((*drop_param(lst, i, flag), ""))
            if c.kind == K.CONSTRUCTOR and c.is_definition():              # V85: `: arena(a), src(s)`
                ks = _kids(c); b = _body(c).extent.start.offset; ins = [k for k in ks if k.kind == K.MEMBER_REF and c.location.offset < k.extent.start.offset < b]
                for k in ins:
                    if not is_arena(k.type) and not (k.referenced is not None and is_arena(k.referenced.type)): continue
                    y = k.extent.end.offset; d = 0
                    while y < b:
                        d += src[y:y + 1] in b"({"; d -= src[y:y + 1] in b")}"; y += 1
                        if d == 0 and src[y - 1:y] in b")}": break
                    a0 = k.extent.start.offset
                    if len(ins) == 1: a0 = src.rindex(b":", 0, a0)
                    elif src[y:b].lstrip().startswith(b","): y = src.index(b",", y) + 1
                    else: a0 = src.rindex(b",", 0, a0)
                    edits.append((a0, y, ""))
        elif c.kind == K.FIELD_DECL and is_arena(c.type) and c.semantic_parent.canonical.hash not in types: cut(c)
        elif c.kind == K.VAR_DECL and is_arena(c.type):
            if p.kind != K.DECL_STMT and p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): raise Refuse("declared in a loop's head")
            if p.kind == K.DECL_STMT and not all(is_arena(k.type) for k in _kids(p) if k.kind == K.VAR_DECL): raise Refuse("declared with other variables")
            cut(p if p.kind == K.DECL_STMT else c)
            for x, _ in _walk(c):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and _ptr_to_bytes(x.type): feeds.add(x.referenced.hash)
        elif c.kind == K.CALL_EXPR and c.referenced is not None and (mk := _makes(c, types)):
            T, a, br = mk
            edits.append((c.extent.start.offset, c.extent.end.offset, f"new {T}" + (f"{br}{', '.join(u.text(x) for x in a)}{')' if br == '(' else '}'}" if a else "()"))); n += 1
        elif c.kind == K.CALL_EXPR and c.referenced is not None:
            h = c.referenced.canonical.hash
            if h in allocs:
                q = u.up(c); sizes = [t for a, t in _args(u, c) if not is_arena(a.type)]
                if q is not None and q.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR, K.CXX_REINTERPRET_CAST_EXPR):
                    pt = q.type.get_pointee(); T = pt.spelling; k = _count(sizes, T, pt.get_canonical().kind)
                    if k is None: raise Refuse(f"the size of `{u.text(q)[:60]}`")
                    edits.append((q.extent.start.offset, q.extent.end.offset, f"(({T}*)calloc({k}, sizeof({T})))")); n += 1
                elif q is not None and q.kind == K.CXX_NEW_EXPR:
                    m = re.match(r"new\s*\(", u.text(q)); T = q.type.get_pointee().spelling
                    if not m or _count(sizes, T, None) != "1": raise Refuse(f"placement new of `{T}`")
                    o = q.extent.start.offset; e = src.index(b")", c.extent.end.offset) + 1
                    edits.append((o, e, "new")); n += 1
                elif _ptr_to_bytes(c.type) and c.type.get_canonical().get_pointee().get_canonical().kind != TK.VOID:
                    k = _count(sizes, "char", TK.CHAR_S)
                    if k is None: raise Refuse(f"the size of `{u.text(c)[:60]}`")
                    T = c.type.get_canonical().get_pointee().spelling
                    edits.append((c.extent.start.offset, c.extent.end.offset, f"(({T}*)calloc({k}, 1))")); n += 1
                elif q is not None and q.kind in (K.VAR_DECL, K.BINARY_OPERATOR):
                    ty = (q.type if q.kind == K.VAR_DECL else _strip(_kids(q)[0]).type)
                    if ty.get_canonical().kind != TK.POINTER: raise Refuse(f"`{u.text(q)[:60]}`")
                    T = ty.get_pointee().spelling; k = _count(sizes, T, ty.get_canonical().get_pointee().kind)
                    if k is None: raise Refuse(f"the size of `{u.text(q)[:60]}`")
                    edits.append((c.extent.start.offset, c.extent.end.offset, f"({T}*)calloc({k}, sizeof({T}))")); n += 1
                else: raise Refuse(f"`{u.text(q)[:60] if q is not None else u.text(c)[:60]}`")
            elif h in gone:
                if c.referenced.kind == K.CONSTRUCTOR: continue
                q = u.up(c)
                if q is not None and (q.kind == K.VAR_DECL and is_arena(q.type) or q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and is_arena(_strip(_kids(q)[0]).type)): continue
                if not u.is_stmt(c): raise Refuse(f"`{u.text(c)[:50]}` in an expression")
                cut(u.stmt(c))
            elif _mine(c.referenced, u.path):
                a = list(c.get_arguments()); ps = list(c.referenced.get_arguments()); d = u.defs.get(h); dps = list(d.get_arguments()) if d is not None else ps
                lst = [(x.extent.start.offset, x.extent.end.offset) for x in a]
                flag = [i < len(ps) and is_arena(ps[i].type) for i in range(len(a))]
                for i in range(len(a)):
                    if flag[i] and dps[i].hash in asked:
                        s = _strip(a[i]); t = u.text(a[i]).strip(); own = s.kind == K.DECL_REF_EXPR and s.referenced is not None and s.referenced.hash in asked
                        edits.append((*lst[i], "false" if t in ("0", "NULL", "nullptr") else t if own else "true")); flag[i] = False
                for i in range(len(a)):
                    if flag[i]: edits.append((*drop_param(lst, i, flag), ""))
            elif c.spelling in ("free", "munmap") and any(is_arena(y.type) for a in c.get_arguments() for y, _ in _walk(a)): cut(u.stmt(c))
        elif c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and is_arena(c.type):
            # `*a = saved;`, `perm = scratch;`, `a.beg = mem;`: a statement about arenas alone goes
            q = c; top = None
            while q is not None and q.kind not in (K.COMPOUND_STMT, *FUNC):
                r = u.parent.get(nid(q))
                if r is not None and r.kind == K.CALL_EXPR: top = "call"; break
                if r is not None and r.kind == K.VAR_DECL and is_arena(r.type): top = "decl"; break
                if r is not None and r.kind == K.COMPOUND_STMT: top = q
                q = r
            if isinstance(top, str): continue
            if inside is not None and inside.kind == K.CONSTRUCTOR and c.extent.start.offset < _body(inside).extent.start.offset: continue      # in the list, above
            if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.hash in asked: continue
            # `size_t mark = a->used;`, given back later: a snapshot, which goes when nothing else reads it
            if top is not None and top.kind == K.DECL_STMT and len(_kids(top)) == 1 and _kids(top)[0].kind == K.VAR_DECL:
                v = _kids(top)[0]
                others = [u.stmt(x) for x, _ in _walk(u.tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
                if all(s is not None and s.kind == K.BINARY_OPERATOR and u.op(s) == "=" and any(is_arena(y.type) for y, _ in _walk(_kids(s)[0])) for s in others): cut(top); continue
            if top is None or top.kind not in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR): raise Refuse(f"`{u.text(top)[:60] if top is not None else u.text(c)}`")
            l = _strip(_kids(top)[0])
            while l.kind in (K.UNARY_OPERATOR, K.MEMBER_REF_EXPR) and _kids(l) and not is_arena(l.type): l = _strip(_kids(l)[0])
            if not is_arena(l.type): raise Refuse(f"`{u.text(top)[:60]}`")
            cut(top)
    # `char* mem = malloc(cap);` that only fed arenas, and its free
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.VAR_DECL or c.hash not in feeds: continue
        us = [x for x, _ in _walk(u.tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == c.hash]
        ok, st = True, []
        for x in us:
            s = u.stmt(x)
            if s is None: ok = False; break
            t = u.text(s).strip()
            if re.match(rf"free\s*\(\s*{c.spelling}\s*\)", t) or re.match(rf"if\s*\(\s*(!\s*{c.spelling}|{c.spelling}\s*==\s*(0|NULL|nullptr))\s*\)", t): st.append(s)
            elif not (s.kind == K.DECL_STMT and all(is_arena(k.type) for k in _kids(s) if k.kind == K.VAR_DECL) or any(a <= s.extent.start.offset < b for a, b, _ in edits)): ok = False; break
        if ok and p.kind == K.DECL_STMT and len(_kids(p)) == 1:
            cut(p); [cut(s) for s in st]
    if not n: raise Refuse("nothing is allocated from it")
    for c in types.values():                              # V85: gone after this; what it was made of is not looked at again
        if any(k.kind == K.CXX_BASE_SPECIFIER for k in _kids(c)): raise Refuse("has a base")
    return edits, n


def standard(t):
    """V85: std::pmr with a monotonic resource, the library's arena, in one file: containers that name it are ordinary ones, `Node* n = alloc.allocate(1); alloc.construct(n, Node{..});`
    and `alloc.new_object<Node>(..)` are `new Node{..}`, and what they are given back with goes. Gives (text, how many)."""
    res = re.findall(r"std::pmr::monotonic_buffer_resource\s+(\w+)\s*(?:\([^;]*\)|\{[^;]*\})?;", t)
    if not res or re.search(r"\b(?:unsynchronized|synchronized)_pool_resource|set_default_resource|memory_resource\s*\*", t): return t, 0
    R = "(?:" + "|".join(res) + ")"; n = 0
    t, k = re.subn(rf"[ \t]*std::pmr::monotonic_buffer_resource\s+{R}\s*(?:\([^;]*\)|\{{[^;]*\}})?;\n?", "", t); n += k
    al = re.findall(rf"std::pmr::polymorphic_allocator<([^<>]*)>\s+(\w+)\s*[({{]\s*&?{R}\s*[)}}];", t)
    t = re.sub(rf"[ \t]*std::pmr::polymorphic_allocator<[^<>]*>\s+\w+\s*[({{]\s*&?{R}\s*[)}}];\n?", "", t)
    for T, a in al:
        t = re.sub(rf"\b(\w+)\s*=\s*{a}\.allocate\(\s*1\s*\);\s*{a}\.construct\(\s*\1\s*,\s*(?={re.escape(T.strip())}\s*[({{])([^;]*)\);", r"\1 = new \2;", t)
        t = re.sub(rf"\b(\w+)\s*=\s*{a}\.allocate\(\s*1\s*\);\s*{a}\.construct\(\s*\1\s*(?:,\s*([^;]*))?\);", lambda m: f"{m[1]} = new {T}({m[2] or ''});", t)
        t = re.sub(rf"\b{a}\.new_object<([^<>]*)>\(", r"new \1(", t)
        t = re.sub(rf"[ \t]*{a}\.(?:deallocate|destroy|delete_object)\([^;]*\);\n?", "", t)
    t = re.sub(rf"(std::pmr::(?:vector|string|list|deque|map|set|unordered_map|unordered_set)(?:<(?:[^<>;]|<[^<>;]*>)*>)?\s+\w+)\s*[({{]\s*&{R}\s*[)}}]", r"\1", t)
    t = re.sub(rf",\s*&{R}\s*(?=[)}}])", "", t); t = re.sub(r"\bstd::pmr::(?=vector|string|list|deque|map|set|unordered_)", "std::", t)
    if "pmr" in re.sub(r"//[^\n]*|/\*.*?\*/", "", t, flags=re.S): return None, 0
    return re.sub(r"[ \t]*#include <memory_resource>\n", "", t), n

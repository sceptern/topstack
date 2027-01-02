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
  include_stop  a failed allocation outside the root is `std::abort();` (V76): <cstdlib> for it
  cout_args     `std::cout << a << n->v` copies each operand that is not a literal or a
                plain variable into a local first: an island may not read TopStack memory
"""
from __future__ import annotations
import ctypes
import functools
import re
import subprocess
from pathlib import Path
from clang import cindex as cl

K = cl.CursorKind
ROOT = "topstack_main"
GSTRUCT = "TopStackGlobals"
GVAR = "globals"


for _k, _n in ((155, "CXX_PAREN_LIST_INIT_EXPR"), (156, "PACK_INDEXING_EXPR")):                          # V95: what this clang has and its Python bindings may not name: without a name every rule stops there
    if len(cl.CursorKind._kinds) <= _k or cl.CursorKind._kinds[_k] is None: setattr(cl.CursorKind, _n, cl.CursorKind(_k))
cl.conf.lib.clang_getNumOverloadedDecls.argtypes = [cl.Cursor]
cl.conf.lib.clang_getOverloadedDecl.argtypes = [cl.Cursor, ctypes.c_uint]
cl.conf.lib.clang_getOverloadedDecl.restype = cl.Cursor
cl.conf.lib.clang_getOverloadedDecl.errcheck = cl.Cursor.from_cursor_result


def _parse(path, flags):
    from topstack_heap_convert import parse
    tu, errs = parse(path, flags)
    return tu, errs


def _walk(c, parent=None):
    from topstack_heap_convert import children
    yield c, parent
    for x in children(c):
        yield from _walk(x, c)


_LAMBDAS: dict = {}


def _in_lambda(x) -> bool:
    """V69: is x inside a lambda of the file? Its `return` is not the enclosing function's."""
    tu = x.translation_unit
    f = x.location.file
    key = (id(tu), f.name if f else "")
    if key not in _LAMBDAS:
        _LAMBDAS.clear()
        _LAMBDAS[key] = (tu, [(c.extent.start.offset, c.extent.end.offset) for c, _ in _walk(tu.cursor) if c.kind == K.LAMBDA_EXPR])
    return any(a <= x.location.offset < b for a, b in _LAMBDAS[key][1])


@functools.lru_cache(None)
def _resolved(name): return str(Path(name).resolve())


def _mine(c, path):
    f = c.extent.start.file
    return f is not None and _resolved(f.name) == _resolved(str(path))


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


def _bodies(tu, path):
    """V75: free functions and methods: what a rewrite inside one body looks at."""
    return [c for c, _ in _walk(tu.cursor) if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and c.is_definition() and _mine(c, path)]


def _member_fns(tu, path):
    return [c for c, _ in _walk(tu.cursor) if c.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and c.is_definition() and _mine(c, path)]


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
    if m is None or any(k.kind == K.PARM_DECL for k in _kids(m)) or any(f.spelling == ROOT for f in _fns(tu, path)): return 0
    body = _body(m)
    rets = [x for x, _ in _walk(body) if (x.kind == K.RETURN_STMT and not _in_lambda(x))]
    status = "0"
    for r in rets:
        v = [t.spelling for t in r.get_tokens()][1:]
        if v and v[-1] == ";": v = v[:-1]
        if v in (["0"], ["EXIT_SUCCESS"]): continue
        # V105: `return system("pause");` at the end: it reads nothing of main's, so the new main can work it out afterwards
        own = lambda x: x.kind in (K.LAMBDA_EXPR, K.MEMBER_REF_EXPR) or x.kind == K.DECL_REF_EXPR and (x.referenced is None or x.referenced.kind != K.FUNCTION_DECL or _mine(x.referenced, path))
        def says(t, deep=0):                                                     # something runs when it ends
            while t.kind == cl.TypeKind.CONSTANTARRAY: t = t.element_type.get_canonical()
            r = t.get_declaration()
            if r.kind not in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE): return False
            if not _mine(r, path): return any(says(t.get_template_argument_type(i).get_canonical(), deep + 1) for i in range(max(0, t.get_num_template_arguments()))) if deep < 9 else True
            return deep > 8 or any(k.kind == K.DESTRUCTOR or k.kind in (K.FIELD_DECL, K.CXX_BASE_SPECIFIER) and says(k.type.get_canonical(), deep + 1) for k in _kids(r))
        quiet = lambda d: not says(d.type.get_canonical())
        if len(rets) > 1 or not v or _kids(body)[-1] != r or any(own(x) for x, _ in _walk(r)) or not all(quiet(x) for x, _ in _walk(body) if x.kind == K.VAR_DECL): return 0
        status = _txt(src, _kids(r)[0])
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
    edits.append((m.extent.end.offset, m.extent.end.offset, f"\n\nint main() {{\n    {ROOT}();\n    return {status};\n}}"))
    if b"topstack/stack.hpp" not in src: edits.append((0, 0, "#include <topstack/stack.hpp>\n"))   # the Scope's
    _apply(path, src, edits)
    return 1


# ---------------------------------------------------------------- globals

_LIBRARY = r"(?:std::)?(?:__cxx11::|__debug::)?(?:map|set|multimap|multiset|unordered_map|unordered_set|list|deque|queue|stack|priority_queue|vector|basic_string|pair|array|optional)<"


def _starts_set(r, path, src, deep=0):
    """An object of the record type r has a value in every field from the start, and nothing the program can see happens when it is made or ends."""
    ks = list(r.get_children())
    if deep > 4 or any(k.kind in (K.DESTRUCTOR, K.CXX_BASE_SPECIFIER) or k.kind == K.CXX_METHOD and (k.is_virtual_method() or k.spelling == "operator=") for k in ks): return None
    plain = not any(k.kind == K.CONSTRUCTOR for k in ks); every = True
    for f in (k for k in ks if k.kind == K.FIELD_DECL):
        t = f.type.get_canonical(); e = t
        while e.kind == cl.TypeKind.CONSTANTARRAY: e = e.element_type.get_canonical()
        if e.kind == cl.TypeKind.LVALUEREFERENCE: return None
        if e.kind == cl.TypeKind.RECORD:
            if re.match(r"(?:const )?" + _LIBRARY, e.spelling): continue
            q = e.get_declaration(); s = _starts_set(q, path, src, deep + 1) if _mine(q, path) else None
            if s is None: return None
            every = every and s == "every"
        elif "=" not in _txt(src, f) and "{" not in _txt(src, f): every = False
    return "every" if every else "plain" if plain else None


def _own_object(d, src, path, tu):
    """V101: an object of the whole file (`Queue queue;`, `std::map<int, Row> table;`) can be the root's own: its type is one of the program's or a
    container, nothing prints when it is made or ends, and every field has a value from the start (a global's fields begin as zeros)."""
    t = d.type.get_canonical(); r = t.get_declaration()
    if t.kind != cl.TypeKind.RECORD or t.is_const_qualified() or d.storage_class == cl.StorageClass.EXTERN or "auto" in d.type.spelling: return None
    text = re.sub(r"^(?:(?:static|inline)\s+)+", "", _txt(src, d).strip())
    if re.match(r"(?:extern|thread_local|constexpr)\b", text) or not re.match(r"(?:struct\s+|class\s+)?[\w:]", text): return None
    if text[len(text) - len(text.lstrip()):].startswith(d.spelling) or not re.search(r"[\w>]\s+" + re.escape(d.spelling) + r"\b", text): return None      # `struct { .. } a, b;`
    if any(x.kind == K.LAMBDA_EXPR or x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind != K.CONSTRUCTOR and _mine(x.referenced, path)
           or x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and _mine(x.referenced, path) and not x.referenced.type.is_const_qualified() for x, _ in _walk(d)): return None
    bare = re.fullmatch(r"(?:struct\s+|class\s+)?[\w:]+\s+" + re.escape(d.spelling), text)
    if not _mine(r, path):
        e = re.match(r"std::vector<(.*?)(?:, std::allocator|>$)", t.spelling)
        if not re.match(_LIBRARY, t.spelling) or e and not re.search(r"[<:]|^[A-Z]|\*", e[1]): return None      # a vector of numbers may stay: the checked code takes it
        return text
    s = _starts_set(r, path, src)
    if s is None: return None
    if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.CONSTRUCTOR and _mine(x.referenced, path) and _calls_out(x.referenced, path) for x, _ in _walk(d)): return None
    return text + "{}" if bare and s == "plain" else text


def _calls_out(c, path):
    """The constructor c does something that shows: it calls a function, prints, or uses a variable of the whole file."""
    c = c.get_definition()
    return c is None or any(x.kind in (K.CALL_EXPR, K.CXX_NEW_EXPR, K.LAMBDA_EXPR) and not (x.referenced is not None and x.referenced.kind == K.CONSTRUCTOR and not _mine(x.referenced, path)) or
        x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and x.referenced.semantic_parent.kind == K.TRANSLATION_UNIT for x, _ in _walk(c))


def globals_struct(path, flags):
    """Pointers of the whole file (`Node* head;`) become the fields of one struct that the root owns, and (V101) an object of the whole file
    (`Queue queue;`) becomes the root's own. The functions and methods that use them, or call one that does, are handed them."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    root = next((f for f in _fns(tu, path) if f.spelling == ROOT), None)
    if root is None: return 0
    gl, own = [], []
    names_seen = {}
    for x, _ in _walk(tu.cursor):
        if x.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and _mine(x, path): names_seen[x.spelling] = names_seen.get(x.spelling, 0) + 1
    for c in tu.cursor.get_children():
        if c.kind != K.VAR_DECL or not _mine(c, path): continue
        t = c.type.get_canonical()
        if re.match(r"std::vector<topstack_\w+_ref\b", t.spelling) and not src[c.location.offset + len(c.spelling):c.extent.end.offset].strip():
            gl.append(c); continue                         # V75: a table of pointers goes with them
        if t.kind == cl.TypeKind.RECORD and names_seen.get(c.spelling) == 1 and _own_object(c, src, path, tu):
            own.append(c); continue
        if t.kind != cl.TypeKind.POINTER or t.get_pointee().get_canonical().kind != cl.TypeKind.RECORD: continue
        init = [k for k in _kids(c) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        if init and not _is_null(init[-1]): continue
        if c.storage_class == cl.StorageClass.EXTERN: continue
        gl.append(c)
    for only in ((gl, own), (gl, []), ([], own)):
        if not (only[0] or only[1]): continue
        n = _hand_over(path, tu, src, *only)
        if n: return n
    return 0


def _hand_over(path, tu, src, gl, own):
    fns = [f for f in _bodies(tu, path) if f.spelling != "main"] + [c for c, _ in _walk(tu.cursor) if c.kind == K.CONSTRUCTOR and c.is_definition() and _mine(c, path)]
    key = lambda f: f.canonical.hash
    by = {key(f): f for f in fns}
    root = next(f for f in fns if f.spelling == ROOT)
    # what is handed on: the pointers together, each object by itself
    items = ([("p", {g.hash for g in gl}, f"{GSTRUCT} &{GVAR}", GVAR)] if gl else []) + \
            [("o", {g.hash}, f"{re.sub(r'^(struct|class) ', '', g.type.spelling)}& {g.spelling}", g.spelling) for g in own]
    every = set().union(*(i[1] for i in items))
    direct, calls = {k: set() for k in by}, {k: set() for k in by}
    called = set()
    for k, f in by.items():
        for x, _ in _walk(f):
            r = x.referenced
            if r is None: continue
            if x.kind == K.DECL_REF_EXPR and r.hash in every: direct[k].add(next(n for n, i in enumerate(items) if r.hash in i[1]))
            if x.kind == K.CALL_EXPR and r.kind == K.CONSTRUCTOR and key(r) in by: calls[k].add(key(r))
            if x.kind == K.CALL_EXPR and r.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and key(r) in by:
                calls[k].add(key(r)); y = _kids(x)[0] if _kids(x) else None
                while y is not None and y.kind == K.UNEXPOSED_EXPR and _kids(y): y = _kids(y)[0]
                if y is not None: called.add(y.hash)
    need = {k: set(v) for k, v in direct.items()}; changed = True
    while changed:
        changed = False
        for k, cs in calls.items():
            for c in cs:
                if not need[c] <= need[k]: need[k] |= need[c]; changed = True
    if not need[key(root)]: return 0
    # every use of a global outside these functions (main's wrapper, other globals) stops it
    for x, _ in _walk(tu.cursor):
        r = x.referenced if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) else None
        if r is None: continue
        owner = next((f for f in fns if f.extent.start.offset <= x.extent.start.offset < f.extent.end.offset), None)
        if r.hash in every and x.kind == K.DECL_REF_EXPR and (owner is None or not need[key(owner)] or owner.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR)): return 0
        if r.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and need.get(key(r)) and key(r) != key(root) and x.hash not in called: return 0      # its address is taken
    for k, n in need.items():
        f = by[k]
        if n and (f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR) or f.spelling.startswith("operator") or f.kind == K.CXX_METHOD and f.is_virtual_method()): return 0
        if n and any(x.kind == K.LAMBDA_EXPR for x, _ in _walk(f)): return 0
    for x, _ in _walk(tu.cursor):
        if x.kind in (K.FUNCTION_TEMPLATE, K.CLASS_TEMPLATE) and _mine(x, path) and any(y.kind == K.DECL_REF_EXPR and y.spelling in {g.spelling for g in gl + own} for y, _ in _walk(x)): return 0
    # a constructor that only sets one (`list() { head = NULL; }`): done where the object is made
    edits, sets = [], {}
    for k, f in by.items():
        if f.kind != K.CONSTRUCTOR or not need[k]: continue
        if calls[k] & {q for q in need if need[q]}: return 0
        sets[k] = []; ks = _kids(_body(f)); all_ = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in every]
        for st in ks:
            q = _kids(_strip(st))
            if _strip(st).kind != K.BINARY_OPERATOR or len(q) != 2 or _strip(q[0]).kind != K.DECL_REF_EXPR or _strip(q[0]).referenced is None or _strip(q[0]).referenced.hash not in {g.hash for g in gl} or not _is_null(q[1]): continue
            if src[q[0].extent.end.offset:q[1].extent.start.offset].strip() != b"=": continue
            sets[k].append(_strip(q[0]).spelling); edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset), ""))
        if len(sets[k]) != len(all_): return 0
    for x, p in _walk(tu.cursor):
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.CONSTRUCTOR and sets.get(key(x.referenced)):
            owner = next((f for f in fns if p is not None and f.extent.start.offset <= p.extent.start.offset < f.extent.end.offset), None)
            e = _semi_end(src, p.extent.end.offset) if p is not None and p.kind == K.VAR_DECL else 0
            if owner is None or not e or src[e - 1:e] != b";" or p.type.kind == cl.TypeKind.CONSTANTARRAY or owner.kind == K.CONSTRUCTOR: return 0
            edits.append((e, e, "".join(f" {GVAR}.{n} = nullptr;" for n in sets[key(x.referenced)])))
    first = min(gl, key=lambda g: g.extent.start.offset) if gl else None
    names = {g.spelling for g in gl + own}
    fields = "".join(f"    {g.type.spelling.replace('struct ', '')} {g.spelling}{' = nullptr' if g.type.get_canonical().kind == cl.TypeKind.POINTER else ''};\n" for g in gl)
    groups = {}
    for g in gl + own: groups.setdefault(g.extent.start.offset, []).append(g)
    for start, gs in groups.items():
        decl = next((c for c in tu.cursor.get_children() if c.kind == K.VAR_DECL and c.extent.start.offset == start
                     and c.spelling not in names), None)
        if decl is not None or len(gs) > 1 and any(g in own for g in gs): return 0                   # shares a declaration with a variable that stays
        end = _semi_end(src, max(g.extent.end.offset for g in gs))
        edits.append((start, end, f"struct {GSTRUCT} {{\n{fields}}};" if first is not None and first in gs else ""))
    def give(k): return ", ".join(items[n][2] for n in sorted(need[k]))
    def hand(k): return ", ".join(items[n][3] for n in sorted(need[k]))
    def params(c, k):
        toks = list(c.get_tokens()); lp = next(t for t in toks if t.spelling == "(" and t.extent.start.offset > c.location.offset - 1)
        e = lp.extent.end.offset; none = re.match(rb"\s*void\s*\)", src[e:e + 40])
        edits.append((e, e + (len(none[0]) - 1 if none else 0), give(k) + (", " if list(c.get_arguments()) else "")))
    for k, f in by.items():
        if not need[k]: continue
        body = _body(f)
        if key(root) == k:
            at = src.find(b"topstack::Scope topstack_scope;", body.extent.start.offset, body.extent.end.offset)
            at = at + len(b"topstack::Scope topstack_scope;") if at >= 0 else body.extent.start.offset + 1
            edits.append((at, at, "".join(f"\n    {GSTRUCT} {GVAR};" if items[n][0] == "p" else
                                          f"\n    {_own_object(next(g for g in own if g.hash in items[n][1]), src, path, tu)};" for n in sorted(need[k]))))
        elif f.kind == K.CONSTRUCTOR: continue
        else: params(f, k)
        for x, _ in _walk(f):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in {g.hash for g in gl}:
                edits.append((x.extent.start.offset, x.extent.end.offset, f"{GVAR}.{x.spelling}"))
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and need.get(key(x.referenced)) and key(x.referenced) != key(root):
                callee = _kids(x)[0]; e = src.find(b"(", callee.extent.end.offset, x.extent.end.offset)
                if e < 0 or src[callee.extent.end.offset:e].strip(): return 0
                edits.append((e + 1, e + 1, hand(key(x.referenced)) + (", " if list(x.get_arguments()) else "")))
    # a declaration changes with its definition
    for c, _ in _walk(tu.cursor):
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and not c.is_definition() and _mine(c, path) and need.get(key(c)):
            if first is not None and c.extent.start.offset < first.extent.start.offset and any(items[n][0] == "p" for n in need[key(c)]): return 0      # V75: a declaration after the struct changes with it
            params(c, key(c))
    if gl and any(f.extent.start.offset < first.extent.start.offset for k, f in by.items() if any(items[n][0] == "p" for n in need[k])): return 0
    _apply(path, src, sorted(edits, key=lambda e: (e[0], e[1])))
    return len(gl) + len(own)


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
        if any(q.type.kind == cl.TypeKind.LVALUEREFERENCE and "std::vector<" in q.type.get_canonical().spelling for q in ps[1:]): continue     # V75: the copy would name a vector twice
        body = _body(h)
        if any((x.kind == K.RETURN_STMT and not _in_lambda(x)) for x, _ in _walk(body)): continue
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
    src = path.read_bytes(); edits = []; import public_names
    here = {f.canonical.hash for f in _fns(tu, path)}; used = {c.referenced.canonical.hash for c, _ in _walk(tu.cursor) if c.kind == K.DECL_REF_EXPR and c.referenced is not None}
    for f in _fns(tu, path):
        if f.spelling in ("main", ROOT) or f.semantic_parent.kind != K.TRANSLATION_UNIT: continue
        if f.linkage != cl.LinkageKind.EXTERNAL or public_names.keeps(f): continue
        toks = [t.spelling for t in f.get_tokens()][:3]
        if "inline" in toks or "template" in toks: continue
        edits.append((f.extent.start.offset, f.extent.start.offset, "static "))
    for c, _ in _walk(tu.cursor):                      # declarations ahead of the definition
        if c.kind == K.FUNCTION_DECL and not c.is_definition() and _mine(c, path) \
                and c.semantic_parent.kind == K.TRANSLATION_UNIT and c.spelling not in ("main", ROOT) \
                and c.linkage == cl.LinkageKind.EXTERNAL and (c.canonical.hash in here or c.canonical.hash not in used) and not public_names.keeps(c):      # V105: not one that another file defines
            edits.append((c.extent.start.offset, c.extent.start.offset, "static "))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- escape

def _zero(t):
    t = t.get_canonical()
    if t.kind == cl.TypeKind.POINTER: return "nullptr"
    if t.kind == cl.TypeKind.BOOL: return "false"
    if t.kind in (cl.TypeKind.RECORD, cl.TypeKind.CONSTANTARRAY): return "{}"
    if t.kind == cl.TypeKind.CHAR_S: return "'\\0'"
    return "0"


def _reads_only_params(e):
    for x, _ in _walk(e):
        if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None:
            if x.referenced.kind not in (K.PARM_DECL, K.ENUM_CONSTANT_DECL): return False
        if x.kind in (K.CALL_EXPR, K.CXX_NEW_EXPR): return False
    return True


def _field_default(fd, src):
    ks = [k for k in _kids(fd) if k.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF)]
    if fd.type.get_canonical().kind == cl.TypeKind.CONSTANTARRAY: ks = [k for k in ks if k.kind == K.INIT_LIST_EXPR]      # (V78: `int a[40]` has its 40 there)
    return _txt(src, ks[-1]) if ks and _txt(src, ks[-1]).replace(" ", "") != "{}" else _zero(fd.type)


_MAKES = re.compile(rb"\bheap_new\s*<|\bmake\s*<|\bEscape\s*<|\bStr\b|\bScope\b")


def _makes_more(tu, path, src, body, calls_only=False):
    """True when a Scope around `body` would own something besides one heap_new written in it: a second one, one in a loop,
    or one a function called here makes (or that function's own calls)."""
    own = _MAKES.findall(re.sub(rb"//[^\n]*|/\*.*?\*/", b"", src[body.extent.start.offset:body.extent.end.offset], flags=re.S))
    if len(own) > 1 and not calls_only: return True
    defs = {f.canonical.hash: f for f in _fns(tu, path)}; todo, seen = [body], set()
    while todo:
        for x, _ in _walk(todo.pop()):
            if x.kind != K.CALL_EXPR or x.referenced is None: continue
            h = x.referenced.canonical.hash
            if h in seen or h not in defs: continue
            seen.add(h); b = _body(defs[h])
            if b is None: continue
            if _MAKES.search(src[b.extent.start.offset:b.extent.end.offset]): return True
            todo.append(b)
    return False


def escape_news(path, flags):
    """`T* n = heap_new<T>(...)` in a helper with no Scope becomes a Scope and an Escape, whose
    values come from the field stores right after it that read only parameters. A later store
    of a pointer that may be null, right after the creation, is guarded: the field is already
    nullptr, so skipping it keeps the program's meaning."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    fns_all = _fns(tu, path)
    for f in fns_all:
        if f.spelling in ("main", ROOT): continue
        # V63: a helper called only from the root is placed at its calls as written; the
        # Scope-and-Escape form is for one also called from a function with no Scope
        callers = {(_enclosing_fn(fns_all, x).spelling if _enclosing_fn(fns_all, x) else None)
                   for x in _calls_to(tu, path, f)}
        if callers <= {ROOT}: continue
        body = _body(f)
        if body is None or "Scope" in _txt(src, body): continue
        if f.spelling in callers: continue             # V73: recursive: its nodes belong to the root's Scope, as they are
        if _makes_more(tu, path, src, body): continue  # V78: the new Scope would own, and free, whatever else is made here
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



ORDINARY = re.compile(r"\b(std::)?(cout|cerr|cin|printf|puts|scanf|getline|assert)\b|\b(?:s?rand|s?random|[sl]rand48|fprintf|fputs|fputc|putchar|fflush|fopen|fclose|fgets|fread|fwrite|[fs]scanf|gettimeofday|clock|time)\s*\(|\bstd::|\.push\(|\.put\(")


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


def whole_const(v):
    """V98: `const int N = 100;` outside the functions: checked code may read it, and what prints it is ordinary code."""
    ks = [x for x in _kids(v) if x.kind.is_expression()]
    return v.type.get_canonical().kind in (cl.TypeKind.INT, cl.TypeKind.UINT, cl.TypeKind.LONG, cl.TypeKind.ULONG, cl.TypeKind.LONGLONG, cl.TypeKind.ULONGLONG) \
        and v.type.is_const_qualified() and v.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) and len(ks) == 1 and _strip(ks[0]).kind == K.INTEGER_LITERAL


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
            # a plain variable is printed as it is; a global the checked code writes is copied first
            glob = x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and _mine(x.referenced, path) \
                and x.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) and (not x.type.is_const_qualified() or whole_const(x.referenced))
            if x.kind in (K.DECL_REF_EXPR, K.OVERLOADED_DECL_REF) and not glob: continue
            ty = x.type.get_canonical().spelling.replace("const ", "")
            if x.type.get_canonical().kind not in (cl.TypeKind.INT, cl.TypeKind.UINT, cl.TypeKind.LONG, cl.TypeKind.ULONG,
                                                   cl.TypeKind.LONGLONG, cl.TypeKind.ULONGLONG, cl.TypeKind.SHORT, cl.TypeKind.USHORT,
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
            m = re.fullmatch(r"\{\s*([^{}]*?)\s*\}", src[f.location.offset + len(f.spelling):f.extent.end.offset].decode().strip())      # V75: `T* p{};`
            if m and (_scalar(f.type) or f.type.get_canonical().kind == cl.TypeKind.POINTER):
                z = "nullptr" if f.type.get_canonical().kind == cl.TypeKind.POINTER else _zero(f.type)
                edits.append((f.location.offset + len(f.spelling), f.extent.end.offset, f" = {m[1] or z}")); continue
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
                            cl.TypeKind.SCHAR, cl.TypeKind.UCHAR, cl.TypeKind.DOUBLE, cl.TypeKind.FLOAT):
                v = {cl.TypeKind.CHAR_S: "'\\0'", cl.TypeKind.DOUBLE: "0.0", cl.TypeKind.FLOAT: "0.0f"}.get(t.kind, "0")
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
    for i, (labels, sts) in enumerate(arms):
        if not sts: return None
        last = sts[-1]
        end = last.kind in (K.BREAK_STMT, K.RETURN_STMT)
        if not end and i + 1 < len(arms): return None              # V73: the last arm may just end
        for x in sts:
            for y, par in _walk(x):
                if y.kind == K.BREAK_STMT and y != last:
                    # a break inside an inner loop or switch is fine
                    inner = [q for q, _ in _walk(x) if q.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT)
                             and q.extent.start.offset < y.extent.start.offset < q.extent.end.offset]
                    if not inner: return None
        out.append((labels, sts[:-1] if last.kind == K.BREAK_STMT else sts))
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
            n = _tmp("sw"); k0 = cond.type.get_canonical()
            pre = f"{k0.spelling if k0.kind in _SCALARS else 'auto'} {n} = {ct};\n{ind}"; ct = n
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
    # V75: comments only; a string with "///" in it is not one
    def plain(m):
        c = m[0]
        if c[:2] == b"/*": return re.sub(rb"\A/\*[*!]+(?=[^*!/])", b"/*", c)
        return re.sub(rb"\A//[/!]+", b"//", c) if c[:2] == b"//" else c
    t = re.sub(rb'R"([^\s()\\]{0,16})\(.*?\)\1"|"(?:\\.|[^"\\\n])*"|(?<![0-9A-Fa-f])\'(?:\\.|[^\'\\\n])+\'|/\*.*?\*/|//[^\n]*', plain, src, flags=re.S)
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
        if v.type.get_canonical().kind != cl.TypeKind.INT or re.match(r"topstack_in[\d_]*$", v.spelling): continue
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
        # a macro's expansion has no tokens of its own here: go by the text
        st, en = c.extent.start.offset, c.extent.end.offset
        if not re.match(rb"assert\s*\(", src[st:en]): continue
        op = src.index(b"(", st)
        inner = src[op + 1:en - 1].decode() if src[en - 1:en] == b")" else None
        if inner is None: continue
        msg = " ".join(inner.split()).replace("\\", "\\\\").replace('"', '\\"')     # one line, as the message shows it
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
        up = {x.hash: p for x, p in _walk(f)}
        plain = set(seen) | {x.spelling for x, p in _walk(f) if x.kind == K.VAR_DECL and not (
            p is not None and p.kind == K.DECL_STMT and up.get(p.hash) is not None and up[p.hash].kind == K.FOR_STMT)}
        for x, par in _walk(f):
            if x.kind == K.VAR_DECL:
                # a for loop's own counter may repeat in sibling loops
                if par is not None and par.kind == K.DECL_STMT:
                    gp = next((g for g, _ in _walk(f) if par in list(g.get_children())), None)
                    if gp is not None and gp.kind == K.FOR_STMT:
                        if x.spelling not in plain: continue
                        nn = f"{x.spelling}_loop"                  # V73: a counter with the name of another local
                        while re.search(rb"\b" + nn.encode() + rb"\b", src) and nn not in ren.values(): nn += "_"
                        ren[x.hash] = nn; edits.append((x.location.offset, x.location.offset + len(x.spelling), nn)); continue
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
    for f in _bodies(tu, path):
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
                                      cl.TypeKind.ULONG, cl.TypeKind.ULONGLONG, cl.TypeKind.SHORT, cl.TypeKind.USHORT, cl.TypeKind.CHAR_S,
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
        rets = [x for x, _ in _walk(body) if (x.kind == K.RETURN_STMT and not _in_lambda(x))]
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
        ds = None
        if decl is not None:
            for x, p2 in _walk(caller):
                if x.kind == K.DECL_STMT and any(k.hash == decl.hash for k in _kids(x)) and p2 is not None and p2.kind == K.COMPOUND_STMT:
                    ds = x
            if ds is None or len(_kids(ds)) != 1: continue
        else:
            # or the call is the whole right side of `x = f(args);`, a statement of its own
            for x, p2 in _walk(caller):
                if x.kind == K.BINARY_OPERATOR and p2 is not None and p2.kind == K.COMPOUND_STMT and \
                        [t.spelling for t in x.get_tokens()][1:2] == ["="] and _strip(_kids(x)[0]).kind == K.DECL_REF_EXPR \
                        and _strip(_kids(x)[1]).hash == call.hash:
                    ds = x
            if ds is None: continue
        if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.spelling == h.spelling
               for x, _ in _walk(body)): continue
        ps = [k for k in _kids(h) if k.kind == K.PARM_DECL]
        args = list(call.get_arguments())
        if len(args) != len(ps): continue
        if any(q.type.kind == cl.TypeKind.LVALUEREFERENCE for q in ps): continue
        subst = {}; decls = []; plain = True
        pre = h.spelling + "_"
        for q, a in zip(ps, args):
            at = _strip(a)
            plain = at.kind in (K.DECL_REF_EXPR, K.INTEGER_LITERAL) and not _assigned_in(body, q.hash)
            if plain: subst[q.hash] = _txt(src, at)
            elif q.type.kind in (cl.TypeKind.INCOMPLETEARRAY, cl.TypeKind.POINTER) and q.type.get_pointee().get_canonical().kind != cl.TypeKind.RECORD:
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
    for f in _bodies(tu, path):
        for x, par in _walk(f):
            if x.kind != K.DECL_STMT or par is None or par.kind != K.COMPOUND_STMT: continue
            vs = _kids(x)
            if len(vs) < 2 or any(v.kind != K.VAR_DECL for v in vs): continue
            if any(v.type.kind in (cl.TypeKind.CONSTANTARRAY, cl.TypeKind.INCOMPLETEARRAY) for v in vs): continue
            # `int op, data;` with no initializer stays: the verifier takes it as it is, and a
            # later `cin >> op` must stay next to its declaration
            if not any(v.type.get_canonical().kind == cl.TypeKind.POINTER or src[v.location.offset + len(v.spelling.encode()):v.extent.end.offset].strip() for v in vs): continue
            ls = src.rfind(b"\n", 0, x.extent.start.offset) + 1
            ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
            parts = []
            for v in vs:
                t = v.type.spelling
                t = " ".join(re.findall(r"\b(?:static|thread_local)\b", src[x.extent.start.offset:vs[0].location.offset].decode(errors="replace")) + [t])      # V100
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
    p = p->next; }`: the checked code has counting for loops only. Each `continue;` of the loop
    becomes `p = p->next; continue;`."""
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
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        # the loop variable moves out to the enclosing block: no other declaration there may share its name
        lv = _kids(init)[0]
        if any(x.kind == K.VAR_DECL and x.spelling == lv.spelling and x.hash != lv.hash for x, _ in _walk(par)):
            # V75: it gets a name of its own, and its turn comes when this pass runs again
            n = _tmp("p"); ren = [(lv.location.offset, lv.location.offset + len(lv.spelling), n)] + [(x.extent.start.offset, x.extent.end.offset, n) for x, _ in _walk(c)
                                  if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == lv.hash]
            _apply(path, src, sorted(set(ren)))
            if _parse(path, flags)[1]: path.write_bytes(src); continue
            return 1 + for_pointer(path, flags)
        # a `continue` of this loop runs the increment first: `p = p->next; continue;`
        conts = []
        bad = False
        def find_conts(n, par):
            nonlocal bad
            for k in _kids(n):
                if k.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT): continue
                if k.kind == K.CONTINUE_STMT:
                    if n.kind != K.COMPOUND_STMT: bad = True
                    conts.append(k)
                find_conts(k, n)
        find_conts(body, c)
        if bad or (conts and body.kind != K.COMPOUND_STMT): continue
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        if body.kind == K.COMPOUND_STMT:
            b0 = body.extent.start.offset + 1
            piece = src[b0:body.extent.end.offset - 1]
            for k in sorted(conts, key=lambda k: k.extent.start.offset, reverse=True):
                o = k.extent.start.offset - b0
                piece = piece[:o] + f"{_txt(src, inc)}; ".encode() + piece[o:]
            inner = piece.decode().rstrip()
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


def _vec_algo(begin_call, parents):
    """V-mig: `std::reverse(v.begin(), v.end());` or `std::sort(...)` as a statement, over all of one
    vector v: (the call, v's declaration hash), else None."""
    c = parents.get(begin_call.hash)
    while c is not None and c.kind == K.UNEXPOSED_EXPR: c = parents.get(c.hash)
    if c is None or c.kind != K.CALL_EXPR or c.spelling not in ("reverse", "sort"): return None
    if c.referenced is None or "std" not in (c.referenced.semantic_parent.spelling if c.referenced.semantic_parent else ""): return None
    p = parents.get(c.hash)
    if p is None or p.kind != K.COMPOUND_STMT: return None
    a = [_strip(x) for x in c.get_arguments()]
    if len(a) != 2: return None
    ms = []
    for x, want in zip(a, ("begin", "end")):
        while x.kind == K.UNEXPOSED_EXPR and _kids(x): x = _strip(_kids(x)[0])
        if x.kind != K.CALL_EXPR or x.spelling != want or not _kids(x): return None
        mr = _strip(_kids(x)[0])
        if mr.kind != K.MEMBER_REF_EXPR or not _kids(mr): return None
        b = _strip(_kids(mr)[0])
        if b.kind != K.DECL_REF_EXPR or b.referenced is None: return None
        ms.append(b.referenced.hash)
    if ms[0] != ms[1]: return None
    return c, ms[0]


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
    algos = {}             # var hash -> {call hash: std::reverse/std::sort call over all of it}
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
                if p1 is not None and p1.kind == K.MEMBER_REF_EXPR and p1.spelling in ("begin", "end") and p2 is not None:
                    alg = _vec_algo(p2, parents)
                    if alg is not None and alg[1] == h:
                        algos.setdefault(h, {})[alg[0].hash] = alg[0]; continue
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
        if d.kind == K.PARM_DECL:
            # a declaration of the function ahead of it takes the same parameter type
            i = [q.hash for q in f.get_arguments()].index(d.hash)
            for pd, _ in _walk(tu.cursor):
                if pd.kind == K.FUNCTION_DECL and not pd.is_definition() and pd.spelling == f.spelling and _mine(pd, path):
                    pps = list(pd.get_arguments())
                    if i < len(pps):
                        q = pps[i]
                        edits.append((q.extent.start.offset, q.location.offset if q.spelling else q.extent.end.offset,
                                      f"topstack::GrowBuf<{e}>& "))
        ret = _return_for(f)
        for call in algos.get(h, {}).values():
            k = len(edits); ind = _indent_at(src, call.extent.start.offset); v = d.spelling
            while f"topstack_lo{k}".encode() in src: k += 100
            lo, hi, t = f"topstack_lo{k}", f"topstack_hi{k}", f"topstack_t{k}"
            if call.spelling == "reverse":
                txt = (f"int {lo} = 0;\n{ind}int {hi} = static_cast<int>({v}.size()) - 1;\n{ind}while ({lo} < {hi}) {{\n{ind}    "
                       f"{e} {t} = {v}[{lo}];\n{ind}    {v}[{lo}] = {v}[{hi}];\n"
                       f"{ind}    {v}[{hi}] = {t};\n{ind}    {lo} = {lo} + 1;\n{ind}    {hi} = {hi} - 1;\n{ind}}}")
            else:   # sort: insertion sort, ascending (equal elements are interchangeable numbers)
                n_, j = f"topstack_n{k}", f"topstack_j{k}"
                txt = (f"int {n_} = static_cast<int>({v}.size());\n{ind}for (int {lo} = 1; {lo} < {n_}; ++{lo}) {{\n{ind}    "
                       f"int {j} = {lo};\n{ind}    while ({j} > 0) {{\n{ind}        int {hi} = {j} - 1;\n{ind}        "
                       f"if (!({v}[{j}] < {v}[{hi}])) break;\n{ind}        "
                       f"{e} {t} = {v}[{j}];\n{ind}        {v}[{j}] = {v}[{hi}];\n{ind}        {v}[{hi}] = {t};\n{ind}        "
                       f"{j} = {j} - 1;\n{ind}    }}\n{ind}}}")
            edits.append((call.extent.start.offset, _semi_end(src, call.extent.end.offset), txt))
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
        m = re.fullmatch(r"(\w+)\s*<\s*(?:\(\s*int\s*\)\s*(\w+)\.size\(\)|static_cast<int>\s*\(\s*(\w+)\.size\(\)\s*\)|(\w+)\.size\(\))",
                         _txt(src, cond).strip())
        if m: m = (m.group(1), m.group(2) or m.group(3) or m.group(4))
        else: m = None
        if not m: continue
        b = m[1]
        bt = next((y.referenced.type for y, _ in _walk(cond) if y.kind == K.DECL_REF_EXPR and y.spelling == b and y.referenced is not None), None)
        if bt is None or "GrowBuf" not in bt.spelling: continue
        body = _txt(src, ks[3])
        if re.search(rf"\b{b}\s*\.\s*(push|truncate|clear)\b", body) or re.search(rf"\b{b}\s*=", body): continue
        # V75: a body that calls the program's functions keeps the test on the size itself, in a while loop
        if any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) for x, _ in _walk(ks[3])) and ks[3].kind == K.COMPOUND_STMT \
                and ks[0].kind == K.DECL_STMT and not any(x.kind == K.CONTINUE_STMT for x, _ in _walk(ks[3])) and not any(x.kind == K.VAR_DECL and x.spelling == m[0] and x.hash != _kids(ks[0])[0].hash for x, _ in _walk(par)) \
                and re.fullmatch(rf"(\+\+\s*{m[0]}|{m[0]}\s*\+\+)", _txt(src, ks[2]).strip()):
            o = c.extent.start.offset; ind = _indent_at(src, o); e = ks[3].extent.end.offset - 1
            edits.append((o, ks[3].extent.start.offset, f"{_txt(src, ks[0]).rstrip().rstrip(';')};\n{ind}while ({m[0]} < static_cast<int>({b}.size())) ")); edits.append((e, e, f"    {m[0]} = {m[0]} + 1;\n{ind}")); n += 1
            continue
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        ind = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        v = f"{b}_size{n}"; n += 1
        edits.append((c.extent.start.offset, c.extent.start.offset, f"int {v} = static_cast<int>({b}.size());\n{ind}"))
        edits.append((cond.extent.start.offset, cond.extent.end.offset, f"{m[0]} < {v}"))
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
            # the Python bindings have no method for this one
            if cl.conf.lib.clang_getNumOverloadedDecls(x) == 0: continue
            ref = cl.conf.lib.clang_getOverloadedDecl(x, 0)
        if ref is None or not _in_std(ref): continue
        if ref.kind in (K.CXX_METHOD, K.FIELD_DECL, K.CONSTRUCTOR, K.DESTRUCTOR): continue
        if ref.kind in (K.PARM_DECL, K.VAR_DECL) and _mine(ref, path): continue                      # V100: a name of a function that the program puts in namespace std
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
    """What a function does when an allocation fails. V76: it stops the program, as C++ does when nothing
    catches std::bad_alloc, so it keeps its result type and its parameters."""
    return "std::abort();"


def include_stop(path, flags):
    """V76: <cstdlib>, for std::abort."""
    src = path.read_bytes()
    if b"std::abort();" not in src or re.search(rb"^[ \t]*#[ \t]*include[ \t]*<(cstdlib|stdlib\.h)>", src, re.M): return 0
    m = re.search(rb"^[ \t]*#[ \t]*include[^\n]*\n", src, re.M); at = m.start() if m else 0
    path.write_bytes(src[:at] + b"#include <cstdlib>\n" + src[at:]); return 1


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
          ("cout_args", cout_args), ("cin_locals", cin_locals),
          ("assert", assert_if), ("narrow_fields", narrow_fields),
          ("narrowed_copies", narrowed_copies), ("unique_locals", unique_locals), ("size_loops", size_loops)]


def compiles(path, flags, cxx="c++"):
    """The compiler the program is built with accepts the file (clang, which parses it for the passes,
    takes some code GCC does not)."""
    return subprocess.run([cxx, "-fsyntax-only", "-w", *flags, str(path)], capture_output=True).returncode == 0


def apply_all(path: Path, flags):
    """Runs the passes. A pass whose result does not compile is undone, so the program stays as it
    was; clang judges that after each pass. If the compiler refuses the final text all the same, the
    passes run again with the compiler judging each one."""
    start = path.read_bytes()
    import small_rewrites
    done = _apply_passes(path, flags, lambda: not _parse(path, flags)[1])
    if not compiles(path, flags):
        last = path.read_bytes()
        path.write_bytes(start)
        if compiles(path, flags): done = _apply_passes(path, flags, lambda: compiles(path, flags) and not _parse(path, flags)[1])
        else: path.write_bytes(last)
    import public_names
    if not public_names.hide_new(path, flags): path.write_bytes(start); done = [("nothing changed: a new struct could not be kept to this file", 1)]       # V105
    return done


def _apply_passes(path, flags, good):
    import array_rewrites
    done = []
    ok = good()
    for name, fn in array_rewrites.install(list(PASSES)):
        before = path.read_bytes()
        try: k = fn(path, flags)
        except Exception as e:       # V78: one rule that fails leaves the text to the others
            if array_rewrites.DEBUG: import traceback; traceback.print_exc()
            path.write_bytes(before); done.append((name + " failed (" + type(e).__name__ + "):", 1)); continue
        if k and ok and not good():
            if array_rewrites.DEBUG: array_rewrites.refused(path, before, flags, name)
            path.write_bytes(before)
            done.append((name + " undone, did not compile:", k))
            continue
        if k: done.append((name, k))
    t = re.sub(rb"\n[ \t]*\n([ \t]*\n)+", b"\n\n", path.read_bytes())
    path.write_bytes(t)
    return done


# ================================================================ V61: more of the usual heap code
#
#   ctor_aggregate  a struct whose constructors only set fields (`T(int x) : v(x), next(NULL) {}`)
#                   becomes a plain struct with field defaults, and each `heap_new<T>(args)` and
#                   `T x(args);` becomes a brace list in field order: the checked code builds
#                   objects from their field values
#   heap_temps      a heap_new stored straight into a field, into two variables at once, or
#                   returned, goes through a pointer variable first; brace-list values that are
#                   not plain names are copied into locals first
#   helper_escape   a function other than the root that makes heap objects and opens no Scope
#                   opens one, and makes each object an Escape owned by the caller's Scope: the
#                   objects live exactly as long as before (until the caller's Scope closes)
#   loop_conds      `while (p && p->next)` -> `while (p != nullptr) { if (!(p->next)) break; ... }`,
#                   and a `for` with no increment -> its init and a `while`: the checker knows a
#                   pointer is set only inside a test of it
#   call_args       a call whose arguments are calls (`f(g(x))`) gets each inner call's result
#                   in a local first

def _has_block(st):
    """st holds a block of its own (a loop, a lambda's body, a statement expression): code in it
    runs at another time than st's other parts, so nothing may be moved out of it to before st."""
    return any(x.kind in (K.COMPOUND_STMT, K.LAMBDA_EXPR) for x, _ in _walk(st) if x.hash != st.hash)


def _tyname(t):
    """A type as written for a new local: its own spelling unless that is a member alias such as
    `value_type`, which means nothing outside its class; then the canonical type."""
    sp = t.spelling
    if re.search(r"(^|[^:\w])(value_type|size_type|reference|difference_type)\b", sp) or "::" in sp and "std::" not in sp:
        return t.get_canonical().spelling
    return sp


def _split_top(s):
    """Splits s on commas outside brackets."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{<": depth += 1
        elif ch in ")]}>": depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip(): out.append(cur.strip())
    return out


def _match_paren(s, i):
    """Index just past the bracket that closes the one at s[i]."""
    pairs = {"(": ")", "{": "}", "[": "]"}
    want = [pairs[s[i]]]
    j = i + 1
    while j < len(s) and want:
        ch = s[j]
        if ch in pairs: want.append(pairs[ch])
        elif ch == want[-1]: want.pop()
        elif ch == '"' or ch == "'":
            q = ch; j += 1
            while j < len(s) and s[j] != q:
                j += 2 if s[j] == "\\" else 1
        j += 1
    return j if not want else -1


def _ctor_spec(ct, src):
    """(params [(name, default or None)], {field: init text}) for a constructor that only sets
    fields, else None."""
    text = _txt(src, ct)
    body = _body(ct)
    if body is None: return None
    # a body that only sets fields from the parameters (`data = d; link = NULL;`) counts too
    sets = {}
    def value(r):                                   # the text of what r is, fields set before it replaced by theirs
        r0 = _strip(r)
        if r0.kind == K.BINARY_OPERATOR and [t.spelling for t in r0.get_tokens()][len(list(_kids(r0)[0].get_tokens())):][:1] == ["="]:
            return store(r0)                        # `left = right = NULL` (V74)
        if r0.kind == K.MEMBER_REF_EXPR and r0.spelling in sets and [t.spelling for t in r0.get_tokens()] in ([r0.spelling], ["this", "->", r0.spelling]):
            return sets[r0.spelling]
        for y, _ in _walk(r):
            if y.kind in (K.MEMBER_REF_EXPR, K.CALL_EXPR, K.CXX_THIS_EXPR): return None
            if y.kind == K.DECL_REF_EXPR and (y.referenced is None or y.referenced.kind != K.PARM_DECL): return None
        return _txt(src, r).strip()
    def store(e):
        ks = _kids(e)
        if len(ks) != 2 or [t.spelling for t in e.get_tokens()][len(list(ks[0].get_tokens())):][:1] != ["="]: return None
        l = _strip(ks[0])
        if l.kind != K.MEMBER_REF_EXPR or l.referenced is None or l.referenced.kind != K.FIELD_DECL: return None
        if [t.spelling for t in l.get_tokens()] not in ([l.spelling], ["this", "->", l.spelling]) or l.spelling in sets: return None
        v = value(ks[1])
        if v is not None: sets[l.spelling] = v
        return v
    for st in _kids(body):
        e = _strip(st)
        if e.kind != K.BINARY_OPERATOR or store(e) is None: return None
    if not _kids(body) and src[body.extent.start.offset:body.extent.end.offset].decode().strip("{} \t\n"): return None
    p0 = text.find("(")
    if p0 < 0: return None
    p1 = _match_paren(text, p0)
    if p1 < 0: return None
    params = []
    for p in _split_top(text[p0 + 1:p1 - 1]):
        if not p or p == "void": continue
        dflt = None
        if "=" in p:
            p, dflt = p.split("=", 1); p = p.strip(); dflt = dflt.strip()
        m = re.search(r"(\w+)\s*$", p)
        if not m: return None
        params.append((m.group(1), dflt))
    rest = text[p1:]
    # the body is the last `{...}`; member initializers sit between `:` and it
    init_part = rest[:len(rest) - len(_txt(src, body))].strip()
    inits = {}
    if init_part:
        if not init_part.startswith(":"): return None
        s = init_part[1:]
        i = 0
        while i < len(s):
            while i < len(s) and s[i] in " \t\n,": i += 1
            if i >= len(s): break
            m = re.match(r"(\w+)\s*([({])", s[i:])
            if not m: return None
            j = i + m.end() - 1
            k = _match_paren(s, j)
            if k < 0: return None
            inits[m.group(1)] = s[j + 1:k - 1].strip()
            i = k
    inits.update(sets)
    return params, inits


def _subst(expr, args):
    for name, val in args.items():
        expr = re.sub(rf"\b{re.escape(name)}\b", f"({val})" if not re.fullmatch(r"[\w.]+", val) else val, expr)
    return expr


def ctor_aggregate(path, flags):
    """V74: where the braces would narrow (`Node{freq[i]}` of an unsigned field), the arguments are
    first converted to the constructor's own parameter types, as its call does."""
    before = path.read_bytes(); n = _ctor_aggregate(path, flags, False)
    if n and _parse(path, flags)[1]:
        path.write_bytes(before); n = _ctor_aggregate(path, flags, True)
    return n


def _ctor_aggregate(path, flags, cast):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    text = src.decode("latin-1")        # one character per byte, so clang's offsets index it
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path): continue
        kids = _kids(c)
        ctors = [k for k in kids if k.kind == K.CONSTRUCTOR]
        if not ctors or not c.spelling: continue
        if any(k.kind in (K.CXX_METHOD, K.DESTRUCTOR, K.CXX_BASE_SPECIFIER, K.FUNCTION_TEMPLATE,
                          K.CONVERSION_FUNCTION) for k in kids): continue
        fields = [k for k in kids if k.kind == K.FIELD_DECL]
        if not fields or any(f.access_specifier != cl.AccessSpecifier.PUBLIC for f in fields): continue
        specs = [_ctor_spec(ct, src) for ct in ctors]
        if any(s is None for s in specs): continue
        if any(set(s[1]) - {f.spelling for f in fields} for s in specs): continue
        name = c.spelling
        ptypes = [[q.type.get_canonical() for q in ct.get_arguments()] for ct in ctors]

        def build(args_txt):
            args0 = _split_top(args_txt) if args_txt.strip() else []
            for (params, inits), pts in zip(specs, ptypes):
                args = [f"static_cast<{t.spelling}>({x})" if cast and t.kind in _SCALARS and not re.fullmatch(r"-?\d+|'[^']+'", x.strip()) else x
                        for x, t in zip(args0, pts)] + args0[len(pts):]
                need = sum(1 for _, d in params if d is None)
                if not (need <= len(args) <= len(params)): continue
                vals = {p: (args[i] if i < len(args) else d) for i, (p, d) in enumerate(params)}
                items = []
                for f in fields:
                    if f.spelling in inits: items.append(_subst(inits[f.spelling], vals) or _zero(f.type))
                    else: items.append(_field_default(f, src))
                return f"{name}{{{', '.join(items)}}}"
            return None

        ok = True
        # heap_new<T>(args) and Escape<T> v(args): the constructor runs inside the library
        for mm in re.finditer(rf"(?:heap_new\s*<\s*{re.escape(name)}\s*>\s*|Escape\s*<\s*{re.escape(name)}\s*>\s*\w+\s*)\(",
                              text):
            po = mm.end() - 1
            pc = _match_paren(text, po)
            if pc < 0: ok = False; break
            inner = text[po + 1:pc - 1]
            if re.match(rf"\s*{re.escape(name)}\s*\{{", inner): continue
            b = build(inner)
            if b is None: ok = False; break
            edits.append((po + 1, pc - 1, b))
        # constructor calls written in the source: `T v(args);`, `T(args)`; a `new T` left as
        # written keeps the struct as it is
        for x, par in _walk(tu.cursor):
            if not ok: break
            if x.extent.start.file is None or not _mine(x, path): continue
            if x.kind == K.CXX_NEW_EXPR and x.type.get_pointee().get_declaration() == c: ok = False; break
            if not (x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.CONSTRUCTOR
                    and x.referenced.semantic_parent == c): continue
            s0, e0 = x.extent.start.offset, x.extent.end.offset
            if par is not None and par.kind == K.VAR_DECL:
                dt = text[par.extent.start.offset:par.extent.end.offset]
                m2 = re.match(rf"\s*(?:struct\s+|class\s+)?{re.escape(name)}\s+(\w+)\s*(?:\((.*)\))?\s*$", dt, re.S)
                if m2 and m2.group(1) == par.spelling:
                    b = build(m2.group(2) or "")
                    if b is None: ok = False; break
                    edits.append((par.extent.start.offset, par.extent.end.offset, f"{name} {par.spelling}{b[len(name):]}"))
                    continue
                ok = False; break
            if s0 == e0: ok = False; break
            m2 = re.fullmatch(rf"{re.escape(name)}\s*\((.*)\)", text[s0:e0].strip(), re.S)
            if not m2: ok = False; break
            b = build(m2.group(1))
            if b is None: ok = False; break
            edits.append((s0, e0, b))
        if not ok:
            edits = []
            continue
        for ct in ctors:
            s, e = ct.extent.start.offset, ct.extent.end.offset
            ls = text.rfind("\n", 0, s) + 1
            if text[ls:s].strip() == "": s = ls
            if text[e:e + 1] == ";": e += 1
            if text[e:e + 1] == "\n": e += 1
            edits.append((s, e, ""))
        for f in fields:
            ftoks = [t.spelling for t in f.get_tokens()]
            if "=" in ftoks or "{" in ftoks or "[" in ftoks: continue
            v = _zero(f.type)
            if v == "{}": continue
            edits.append((f.extent.end.offset, f.extent.end.offset, f" = {v}"))
        break                                          # one struct per round; parse again
    if edits:
        edits = [(a, b, t.encode("latin-1").decode("utf-8", "replace")) for a, b, t in edits]
        _apply(path, src, edits)
        return 1 + ctor_aggregate(path, flags)
    return 0


def _stmt_lists(tu, path):
    """(compound statement, its statements) for each block in the file."""
    for c, _ in _walk(tu.cursor):
        if c.kind == K.COMPOUND_STMT and c.extent.start.file is not None and _mine(c, path):
            yield c, _kids(c)


def _indent_at(src, off):
    ls = src.rfind(b"\n", 0, off) + 1
    return re.match(rb"[ \t]*", src[ls:]).group(0).decode()


def _is_simple(e):
    e = _strip(e)
    if e.kind in (K.INTEGER_LITERAL, K.FLOATING_LITERAL, K.CHARACTER_LITERAL, K.CXX_BOOL_LITERAL_EXPR,
                  K.CXX_NULL_PTR_LITERAL_EXPR, K.GNU_NULL_EXPR, K.STRING_LITERAL): return True
    if e.kind == K.DECL_REF_EXPR: return True
    toks = [t.spelling for t in e.get_tokens()]
    if toks in (["NULL"], ["nullptr"]) or (len(toks) == 2 and toks[0] == "-" and re.fullmatch(r"\d+", toks[1])):
        return True
    if len(toks) == 3 and toks[0] == "(" and toks[2] == ")" and re.fullmatch(r"\w+", toks[1]): return True
    return False


def _heap_calls(c):
    return [x for x, _ in _walk(c) if x.kind == K.CALL_EXPR and x.spelling == "heap_new"]


_tmp_n = [0]


def _tmp(base):
    _tmp_n[0] += 1
    return f"topstack_{base}{_tmp_n[0]}"


def heap_temps(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            calls = _heap_calls(st)
            if not calls: continue
            if any(e[0] <= st.extent.start.offset < e[1] for e in edits): continue
            s0 = st.extent.start.offset
            end = _semi_end(src, st.extent.end.offset) if st.kind not in (K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT,
                                                                             K.COMPOUND_STMT) else st.extent.end.offset
            if st.kind in (K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT):
                continue                      # their own blocks are visited on their own
            if _has_block(st): continue       # a lambda's body runs later, or many times
            ind = _indent_at(src, s0)
            pre = []
            inner = []                        # (start, end, text) relative edits inside the statement
            # 1. brace-list values that are not plain names go into locals first
            for call in calls:
                for il, _ in _walk(call):
                    if il.kind != K.INIT_LIST_EXPR: continue
                    for v in _kids(il):
                        if _is_simple(v) or v.type.kind == cl.TypeKind.INVALID: continue
                        if any(x.kind == K.CALL_EXPR and x.spelling == "heap_new" for x, _ in _walk(v)): continue
                        n = _tmp("v")
                        ty = _tyname(v.type)
                        if not ty or "(" in ty: continue
                        pre.append(f"{ty} {n} = {_txt(src, v)};")
                        inner.append((v.extent.start.offset, v.extent.end.offset, n))
            # 2. where the object goes
            top = _strip(st) if st.kind not in (K.DECL_STMT, K.RETURN_STMT) else st
            single_decl = st.kind == K.DECL_STMT and len(_kids(st)) == 1 and len(calls) == 1 and \
                _strip(_kids(_kids(st)[0])[-1]).kind == K.CALL_EXPR and _strip(_kids(_kids(st)[0])[-1]).spelling == "heap_new" \
                if st.kind == K.DECL_STMT and _kids(_kids(st)[0]) else False
            if not single_decl:
                for call in calls:
                    m = re.match(r"(?:topstack::)?heap_new\s*<\s*([\w:]+)\s*>", _txt(src, call))
                    if not m: continue
                    if any(call.extent.start.offset >= a and call.extent.end.offset <= b for a, b, _ in inner): continue
                    if any(a >= call.extent.start.offset and b <= call.extent.end.offset for a, b, _ in inner):
                        # values inside were renamed: rebuild the call text with them
                        t = src[call.extent.start.offset:call.extent.end.offset].decode()
                        for a, b, r in sorted([x for x in inner if x[0] >= call.extent.start.offset and x[1] <= call.extent.end.offset], reverse=True):
                            t = t[:a - call.extent.start.offset] + r + t[b - call.extent.start.offset:]
                        inner = [x for x in inner if not (x[0] >= call.extent.start.offset and x[1] <= call.extent.end.offset)]
                    else:
                        t = _txt(src, call)
                    n = _tmp("p")
                    pre.append(f"{m.group(1)}* {n} = {t};")
                    inner.append((call.extent.start.offset, call.extent.end.offset, n))
            if not pre: continue
            body = src[s0:end].decode()
            for a, b, r in sorted(inner, reverse=True):
                body = body[:a - s0] + r + body[b - s0:]
            # `x = y = t;` -> `y = t; x = t;`
            m = re.fullmatch(r"\s*([\w>.\-\[\]]+)\s*=\s*([\w>.\-\[\]]+)\s*=\s*(topstack_p\d+)\s*;\s*", body)
            if m: body = f"{m.group(2)} = {m.group(3)};\n{ind}{m.group(1)} = {m.group(3)};"
            edits.append((s0, end, ("\n" + ind).join(pre) + "\n" + ind + body.strip()))
    if edits: _apply(path, src, edits)
    return len(edits)


def _calls_to(tu, path, fn):
    return [x for x, _ in _walk(tu.cursor) if x.kind == K.CALL_EXPR and x.referenced is not None
            and x.referenced.canonical == fn.canonical and x.extent.start.file is not None and _mine(x, path)]


def _enclosing_fn(fns, x):
    for f in fns:
        if f.extent.start.offset <= x.extent.start.offset <= f.extent.end.offset: return f
    return None


def helper_escape(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    fns = _fns(tu, path)
    for f in fns:
        if f.spelling in ("main", ROOT): continue
        body = _body(f)
        if body is None or "Scope" in _txt(src, body): continue
        if not _heap_calls(body): continue
        callers = {(_enclosing_fn(fns, x).spelling if _enclosing_fn(fns, x) else None) for x in _calls_to(tu, path, f)}
        # the objects keep their lifetime only when every call is made from the root, whose
        # Scope owns them both before and after
        if not callers or callers != {ROOT} or _makes_more(tu, path, src, body, True): continue
        decls = []
        ok = True
        for call in _heap_calls(body):
            # each must be the whole initializer of `T* x = heap_new<T>(...)`
            vd = next((x for x, p in _walk(body) if x.kind == K.VAR_DECL and any(y == call for y, _ in _walk(x))), None)
            if vd is None or _strip(_kids(vd)[-1]).spelling != "heap_new": ok = False; break
            m = re.match(r"(?:topstack::)?heap_new\s*<\s*([\w:]+)\s*>\s*\((.*)\)\s*$", _txt(src, call), re.S)
            if not m: ok = False; break
            # plain structs only: an object with methods or a destructor may make or free other
            # objects of its own, which would then belong to a different Scope than it does
            rec = vd.type.get_canonical().get_pointee().get_declaration()
            if rec is None or any(k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE)
                                  for k in _kids(rec)): ok = False; break
            decls.append((vd, m.group(1), m.group(2)))
        if not ok: continue
        for vd, t, args in decls:
            st = vd.semantic_parent
            dstmt = next((x for x, p in _walk(body) if x.kind == K.DECL_STMT and vd in _kids(x)), None)
            if dstmt is None or len(_kids(dstmt)) != 1: ok = False; break
            n = vd.spelling
            ind = _indent_at(src, dstmt.extent.start.offset)
            edits.append((dstmt.extent.start.offset, _semi_end(src, dstmt.extent.end.offset),
                          f"topstack::Escape<{t}> {n}_escape({args if args.strip() else t + '{}'});\n{ind}{t}* {n} = {n}_escape;"))
        if not ok: continue
        edits.append((body.extent.start.offset + 1, body.extent.start.offset + 1,
                      f"\n{_indent_at(src, _kids(body)[0].extent.start.offset) if _kids(body) else '    '}topstack::Scope topstack_scope;"))
    if edits: _apply(path, src, edits)
    return len([e for e in edits if "topstack::Scope" in e[2]])


def _ptr_test(e):
    """The pointer variable p when e is `p`, `p != nullptr`, `p != NULL` or `nullptr != p`."""
    e = _strip(e)
    if e.kind == K.DECL_REF_EXPR and e.type.get_canonical().kind == cl.TypeKind.POINTER: return e.spelling
    if e.kind == K.BINARY_OPERATOR:
        a, b = _kids(e)
        toks = [t.spelling for t in e.get_tokens()]
        op = toks[len(list(a.get_tokens()))] if len(list(a.get_tokens())) < len(toks) else ""
        if op == "!=":
            ptr = lambda x: _strip(x).kind == K.DECL_REF_EXPR and _strip(x).type.get_canonical().kind == cl.TypeKind.POINTER
            if _is_null(b) and ptr(a): return _strip(a).spelling       # not `i != 0` on a number
            if _is_null(a) and ptr(b): return _strip(b).spelling
    return None


def _conj(e):
    e = _strip(e)
    if e.kind == K.BINARY_OPERATOR:
        a, b = _kids(e)
        toks = [t.spelling for t in e.get_tokens()]
        na = len(list(a.get_tokens()))
        if na < len(toks) and toks[na] == "&&": return _conj(a) + _conj(b)
    return [e]


def loop_conds(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.extent.start.file is None or not _mine(c, path): continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        if c.kind == K.FOR_STMT:
            # `for (init; cond; )` -> `{ init; while (cond) body }`
            t = _txt(src, c)
            m = re.match(r"for\s*\((.*?);(.*?);\s*\)\s*", t, re.S)
            if not m or not m.group(2).strip(): continue
            body = _kids(c)[-1]
            if body.kind != K.COMPOUND_STMT: continue
            ind = _indent_at(src, c.extent.start.offset)
            init = m.group(1).strip()
            edits.append((c.extent.start.offset, c.extent.end.offset,
                          f"{init};\n{ind}while ({m.group(2).strip()}) {_txt(src, body)}"))
            continue
        if c.kind != K.WHILE_STMT: continue
        cond, body = _kids(c)[0], _kids(c)[-1]
        if body.kind != K.COMPOUND_STMT: continue
        parts = _conj(cond)
        if len(parts) < 2: continue
        p = _ptr_test(parts[0])
        if p is None: continue
        if not any(x.kind == K.MEMBER_REF_EXPR for x, _ in _walk(parts[1])): continue
        def _test(x):
            x0 = _strip(x)
            if x0.type.get_canonical().kind == cl.TypeKind.POINTER: return f"{_txt(src, x)} != nullptr"
            return _txt(src, x)
        rest = " && ".join(_test(x) for x in parts[1:])
        ind = _indent_at(src, c.extent.start.offset)
        inner = src[body.extent.start.offset + 1:body.extent.end.offset - 1].decode()
        edits.append((c.extent.start.offset, c.extent.end.offset,
                      f"while ({p} != nullptr) {{\n{ind}    if (!({rest})) break;{inner.rstrip()}\n{ind}}}"))
    if edits:
        _apply(path, src, edits)
        return len(edits) + loop_conds(path, flags)
    return 0


def _conditional_part(x, top, parent):
    """True when x is evaluated only sometimes within top: the right side of && or ||, or a branch
    of ?:. Moving it in front of the statement would evaluate it always."""
    c = x
    while c is not None and c.hash != top.hash:
        p = parent.get(c.hash)
        if p is None: return False
        if p.kind == K.CONDITIONAL_OPERATOR and _kids(p)[0].hash != c.hash: return True
        if p.kind == K.BINARY_OPERATOR:
            ks = _kids(p)
            op = [t.spelling for t in p.get_tokens()][len(list(ks[0].get_tokens())):][:1]
            if op in (["&&"], ["||"]) and ks[-1].hash == c.hash: return True
        c = p
    return False


def call_args(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    mine = {f.canonical for f in _bodies(tu, path)}
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT):
                head = _kids(st)[0] if st.kind in (K.IF_STMT, K.SWITCH_STMT) else None
                if head is None: continue
                scan = head
            else:
                scan = st
                if _has_block(st): continue
            hoist = []
            parent = {}
            for x, par in _walk(scan): parent[x.hash] = par
            for x, par in _walk(scan):
                if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical not in mine: continue
                if _conditional_part(x, scan, parent): continue
                for a in x.get_arguments():
                    a0 = _strip(a)
                    if a0.kind == K.CALL_EXPR and a0.referenced is not None and a0.referenced.canonical in mine \
                            and a0.type.kind not in (cl.TypeKind.VOID, cl.TypeKind.INVALID) and a0 not in hoist:
                        hoist.append(a0)
            if not hoist:
                # once no argument is a call: a pointer field read as an argument (`f(root->left)`)
                for x, par in _walk(scan):
                    if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical not in mine: continue
                    if _conditional_part(x, scan, parent): continue
                    ps = [q.type.get_canonical().kind for q in x.referenced.get_arguments()]
                    for i, a in enumerate(x.get_arguments()):
                        # f(Node*& p) writes to the field it is given: a copy would lose that
                        if i >= len(ps) or ps[i] == cl.TypeKind.LVALUEREFERENCE: continue
                        a0 = _strip(a)
                        if a0.kind == K.MEMBER_REF_EXPR and a0.type.kind == cl.TypeKind.POINTER and \
                                "->" in [t.spelling for t in a0.get_tokens()] and a0 not in hoist:
                            hoist.append(a0)
            if not hoist: continue
            # innermost first, so each hoisted call's own arguments are already names
            hoist.sort(key=lambda h: h.extent.start.offset)
            ind = _indent_at(src, st.extent.start.offset)
            pre = []
            names = {}
            for h in sorted(hoist, key=lambda h: (h.extent.end.offset - h.extent.start.offset)):
                pass
            # one level per round: hoist the outermost argument calls whose own arguments have no calls
            ready = [h for h in hoist if h.kind == K.MEMBER_REF_EXPR or not any(_strip(a).kind == K.CALL_EXPR and _strip(a).referenced is not None
                                                 and _strip(a).referenced.canonical in mine for a in h.get_arguments())]
            if not ready: continue
            s0 = st.extent.start.offset
            # the new locals go in front of the statement, and each call's text becomes its local:
            # two separate edits, so statements inside an if's branches can be edited in the same round
            for h in sorted(ready, key=lambda h: h.extent.start.offset, reverse=True):
                n = _tmp("r")
                pre.insert(0, f"{_tyname(h.type)} {n} = {_txt(src, h)};")
                edits.append((h.extent.start.offset, h.extent.end.offset, n))
            edits.append((s0, s0, ("\n" + ind).join(pre) + "\n" + ind))
    if edits:
        _apply(path, src, edits)
        return len(edits) + call_args(path, flags)
    return 0


PASSES = PASSES[:PASSES.index(("for_pointer", for_pointer)) + 1] + [("loop_conds", loop_conds)] + \
    PASSES[PASSES.index(("for_pointer", for_pointer)) + 1:]
PASSES.insert(PASSES.index(("field_defaults", field_defaults)), ("ctor_aggregate", ctor_aggregate))
PASSES.insert(PASSES.index(("static", make_static)), ("call_args", call_args))
PASSES.insert(PASSES.index(("static", make_static)), ("heap_temps", heap_temps))
PASSES.insert(PASSES.index(("escape", escape_news)) + 1, ("helper_escape", helper_escape))


def _chain_base(m):
    """For `a->f->g` (the MEMBER_REF_EXPR for g), the inner `a->f` when it is a pointer field read
    through a plain pointer variable."""
    ks = _kids(m)
    if not ks: return None
    base = _strip(ks[0])
    if base.kind != K.MEMBER_REF_EXPR or base.type.get_canonical().kind != cl.TypeKind.POINTER: return None
    toks = [t.spelling for t in m.get_tokens()]
    if "->" not in toks: return None
    bk = _kids(base)
    if not bk or _strip(bk[0]).kind != K.DECL_REF_EXPR: return None
    if "->" not in [t.spelling for t in base.get_tokens()]: return None
    return base


def _sometimes(top, x, src):
    """V101: x is worked out only on some runs of `top`: right of && or ||, or in a branch of ?:."""
    up = {}
    for c, p in _walk(top):
        if p is not None: up.setdefault((c.kind, c.extent.start.offset, c.extent.end.offset), p)
    c = x
    while (c.extent.start.offset, c.extent.end.offset, c.kind) != (top.extent.start.offset, top.extent.end.offset, top.kind):
        p = up.get((c.kind, c.extent.start.offset, c.extent.end.offset))
        if p is None: return False
        ks = _kids(p); first = bool(ks) and ks[0].extent.start.offset <= c.extent.start.offset < ks[0].extent.end.offset
        if p.kind == K.CONDITIONAL_OPERATOR and not first: return True
        if p.kind == K.BINARY_OPERATOR and len(ks) == 2 and not first and src[ks[0].extent.end.offset:ks[1].extent.start.offset].strip(b" \n\t()") in (b"&&", b"||", b"and", b"or"): return True
        c = p
    return False


def _tested_part(top, x, src):
    """V101: the smallest side of a && or || in `top` that holds x, or None when a ?: comes between."""
    up = {}
    for c, p in _walk(top):
        if p is not None: up.setdefault((c.kind, c.extent.start.offset, c.extent.end.offset), p)
    c = x
    while True:
        p = up.get((c.kind, c.extent.start.offset, c.extent.end.offset))
        if p is None or p.kind == K.CONDITIONAL_OPERATOR: return None
        ks = _kids(p)
        if p.kind == K.BINARY_OPERATOR and len(ks) == 2 and src[ks[0].extent.end.offset:ks[1].extent.start.offset].strip(b" \n\t()") in (b"&&", b"||", b"and", b"or"): return c
        c = p


def chain_reads(path, flags):
    """`p->next->val` reads a field through a pointer that may be null; `T* t = p->next;` first,
    and the statement inside `if (t != nullptr)`: it changes nothing on a run where the original
    does not dereference null."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT, K.RETURN_STMT): continue
            if any(e[0] <= st.extent.start.offset < e[1] or st.extent.start.offset <= e[0] < st.extent.end.offset for e in edits): continue
            scan = _kids(st)[0] if st.kind == K.IF_STMT else st
            if _has_block(scan): continue
            base = None
            for x, _ in _walk(scan):
                if x.kind == K.MEMBER_REF_EXPR:
                    b = _chain_base(x)
                    if b is not None: base = b; break
            if base is None: continue
            bt = _txt(src, base)
            ty = base.type.get_canonical().spelling
            n = _tmp("n")
            s0 = st.extent.start.offset
            end = _semi_end(src, st.extent.end.offset)     # an if whose last branch has no braces ends at its `;`
            body = src[s0:end].decode()
            # every `bt->` in the statement reads through the same pointer (V101: of an `if`, only its test: the branches may change it)
            cut = len(src[s0:scan.extent.end.offset].decode()) if st.kind == K.IF_STMT else len(body)
            new = re.sub(re.escape(bt) + r"\s*->", f"{n}->", body[:cut]) + body[cut:]
            if new == body: continue
            ind = _indent_at(src, s0)
            # V101: `(p->next ? p->next->v : 5)`: read only on some runs, so the statement is not put under a test. The pointer gets its name first
            # when the statement works it out on every run anyway, and nothing in the statement changes it.
            if all(_sometimes(scan, x, src) for x, _ in _walk(scan) if x.kind == K.MEMBER_REF_EXPR and (b := _chain_base(x)) is not None and _txt(src, b) == bt):
                always = any(x.kind in (K.MEMBER_REF_EXPR, K.DECL_REF_EXPR) and _txt(src, x) == bt and not _sometimes(scan, x, src) for x, _ in _walk(scan))
                quiet = not any(x.kind in (K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and re.search(r"\+\+|--", _txt(src, x)) or x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path)
                                for x, _ in _walk(scan))
                if not quiet or st.kind == K.DECL_STMT and len(_kids(st)) != 1: continue
                obj = _strip(_kids(base)[0])
                if not always and obj.type.get_canonical().kind != cl.TypeKind.POINTER: continue
                # Where the original reads through it untested, `(n != nullptr && ...)`: null there was a crash.
                marks = set()
                for x, _ in _walk(scan):
                    if x.kind != K.MEMBER_REF_EXPR or (b := _chain_base(x)) is None or _txt(src, b) != bt: continue
                    o = _tested_part(scan, x, src)
                    if o is None: continue
                    left = src[s0:o.extent.start.offset].decode()
                    if re.search(r"(?<![\w.>])" + re.escape(bt) + r"\s*(&&|\|\||\?|[!=]=\s*(nullptr|NULL|0)\b)", left): continue
                    marks.add((o.extent.start.offset, o.extent.end.offset))
                raw = src[s0:s0 + len(body[:cut].encode())]
                at = sorted([(a - s0, 1, b"\x01") for a, _ in marks] + [(b - s0, 0, b"\x02") for _, b in marks], reverse=True)
                for o, _, t in at: raw = raw[:o] + t + raw[o:]
                named = re.sub(r"(?<![\w.>])" + re.escape(bt) + r"(?!\w|\s*=[^=]|\s*[-+*/%&|^]=|\s*\()", n, raw.decode())
                named = named.replace("\x01", f"({n} != nullptr && ").replace("\x02", ")") + body[cut:]
                first = f"{ty} {n} = {bt};" if always else f"{ty} {n} = nullptr;\n{ind}if ({_txt(src, obj)} != nullptr) {{ {n} = {bt}; }}"
                edits.append((s0, end, f"{first}\n{ind}{named}"))
                continue
            dv = _kids(st)[0] if st.kind == K.DECL_STMT and len(_kids(st)) == 1 else None
            mm = re.fullmatch(rf"(.*?\b{re.escape(dv.spelling)})\s*=\s*(.*?);?\s*", new.strip(), re.S) if dv is not None else None
            if mm and dv.type.get_canonical().kind in (cl.TypeKind.POINTER,) + _SCALARS and not dv.type.is_const_qualified():
                # `T x = a->b->c;` -> `T x = nullptr; U* n = a->b; if (n != nullptr) { x = n->c; }`
                t = dv.type.get_canonical()
                zero = "nullptr" if t.kind == cl.TypeKind.POINTER else ("false" if t.kind == cl.TypeKind.BOOL else "0")
                edits.append((s0, end, f"{mm.group(1)} = {zero};\n{ind}{ty} {n} = {bt};\n{ind}"
                                       f"if ({n} != nullptr) {{ {dv.spelling} = {mm.group(2)}; }}"))
            elif st.kind == K.DECL_STMT:
                # names declared here are used further on: guard to the end of the block
                e2 = blk.extent.end.offset - 1
                while e2 > end and src[e2 - 1:e2] in (b" ", b"\t", b"\n"): e2 -= 1
                rest = src[end:e2].decode()
                edits.append((s0, e2, f"{ty} {n} = {bt};\n{ind}if ({n} != nullptr) {{\n{ind}{new}{rest}\n{ind}}}"))
            else:
                edits.append((s0, end, f"{ty} {n} = {bt};\n{ind}if ({n} != nullptr) {{\n{ind}    {new}\n{ind}}}"))
    if edits:
        _apply(path, src, edits)
        return len(edits) + chain_reads(path, flags)
    return 0


PASSES.insert(PASSES.index(("heap_temps", heap_temps)) + 1, ("chain_reads", chain_reads))


# ---------------------------------------------------------------- flat_namespaces
def _user_ns(d):
    """The outermost namespace d sits in, when it is one of this file's (not std)."""
    top = None
    while d is not None and d.kind != K.TRANSLATION_UNIT:
        if d.kind == K.NAMESPACE: top = d
        d = d.semantic_parent
    return top


def flat_namespaces(path, flags):
    """The program's own namespaces are dropped, with every `a::b::` in front of their names: the
    verifier refuses a qualified call. Done only when no two declarations would then share a name,
    so every name still means the same thing."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    nss = [c for c, _ in _walk(tu.cursor) if c.kind == K.NAMESPACE and _mine(c, path)]
    if not nss: return 0
    # every name declared at namespace or file scope must stay unique once the namespaces are gone
    names = {}
    for c, par in _walk(tu.cursor):
        if not _mine(c, path) or par is None or par.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
        if c.kind in (K.NAMESPACE, K.USING_DIRECTIVE, K.USING_DECLARATION, K.NAMESPACE_ALIAS): continue
        if not c.spelling or c.semantic_parent is not None and c.semantic_parent.kind in (K.CLASS_DECL, K.STRUCT_DECL, K.CLASS_TEMPLATE): continue          # V105: a method written outside its class is no name of the namespace
        key = c.spelling
        # declarations of one function or type (a prototype, then its body) are one name
        ident = c.canonical.hash if c.canonical is not None else c.hash
        if c.kind in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE):
            # overloads in different namespaces would merge: refuse those. V102: those of one namespace stay what they are
            ident = ("in", c.semantic_parent.get_usr() or c.semantic_parent.kind.name)
        names.setdefault(key, set()).add(ident)
    if any(len(v) > 1 for v in names.values()): return 0
    edits = []
    for n in nss:
        toks = list(n.get_tokens())
        brace = next((t for t in toks if t.spelling == "{"), None)
        if brace is None or toks[-1].spelling != "}": return 0
        edits.append((n.extent.start.offset, brace.extent.end.offset, ""))
        e = toks[-1].extent.start.offset
        edits.append((e, e + 1, ""))
    for c, par in _walk(tu.cursor):
        if not _mine(c, path): continue
        if c.kind == K.NAMESPACE_REF:
            ref = c.referenced
            if ref is None or not _mine(ref, path): continue
            o = c.extent.end.offset
            j = o
            while j < len(src) and src[j:j + 1] in (b" ", b"\t", b"\n"): j += 1
            if src[j:j + 2] != b"::": continue
            edits.append((c.extent.start.offset, j + 2, ""))
        elif c.kind in (K.USING_DIRECTIVE, K.USING_DECLARATION, K.NAMESPACE_ALIAS):
            ts = [t.spelling for t in c.get_tokens()]
            if "std" in ts: continue
            edits.append((c.extent.start.offset, _semi_end(src, c.extent.end.offset), ""))
    # a `a::` inside a using-declaration that goes anyway is not cut twice
    edits = [x for x in edits if not any(y is not x and y[0] <= x[0] and x[1] <= y[1] and y[1] - y[0] > x[1] - x[0]
                                         for y in edits)]
    _apply(path, src, edits)
    return len(nss)


PASSES.insert(PASSES.index(("brace_bodies", brace_bodies)), ("flat_namespaces", flat_namespaces))


# ---------------------------------------------------------------- param_const
def param_const(path, flags):
    """`Node *const root` / `const int n` parameters lose their top-level const: it only stops the
    function assigning its own copy (and the original compiles, so it never does), and the checked
    form spells the type without it."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    edits = []
    for fn in _bodies(tu, path):
        for p in fn.get_arguments():
            if not p.type.is_const_qualified() or not _mine(p, path): continue
            toks = list(p.get_tokens())
            sp = [t.spelling for t in toks]
            if p.type.kind == cl.TypeKind.POINTER:
                # the const right after the last `*`
                k = max((i for i, t in enumerate(sp) if t == "*"), default=-1)
                if k < 0 or sp[k + 1:k + 2] != ["const"]: continue
                t = toks[k + 1]
            elif sp[:1] == ["const"]:
                t = toks[0]
            else:
                continue
            e = t.extent.end.offset
            while src[e:e + 1] in (b" ", b"\t"): e += 1
            edits.append((t.extent.start.offset, e, ""))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("field_defaults", field_defaults)), ("param_const", param_const))


# ---------------------------------------------------------------- class_ctors
def class_ctors(path, flags):
    """In a class: `X() = default;` becomes `X() {}`, and a copy constructor or copy assignment
    written `= delete` goes. The program compiles with them deleted, so it never copies the
    object; the checked subset takes one constructor with a body."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not c.is_definition() or not _mine(c, path): continue
        for m in c.get_children():
            if m.kind not in (K.CONSTRUCTOR, K.CXX_METHOD): continue
            toks = [t.spelling for t in m.get_tokens()]
            if toks[-2:] == ["=", "delete"] and (m.kind == K.CONSTRUCTOR or m.spelling == "operator="):
                ls = src.rfind(b"\n", 0, m.extent.start.offset) + 1
                e = _semi_end(src, m.extent.end.offset)
                le = src.find(b"\n", e)
                if src[ls:m.extent.start.offset].strip() == b"" and src[e:le].strip() == b"":
                    edits.append((ls, le + 1, ""))
                else:
                    edits.append((m.extent.start.offset, e, ""))
            elif m.kind == K.CONSTRUCTOR and toks[-2:] == ["=", "default"] and not list(m.get_arguments()):
                t = list(m.get_tokens())
                edits.append((t[-2].extent.start.offset, _semi_end(src, m.extent.end.offset), "{}"))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("field_defaults", field_defaults)), ("class_ctors", class_ctors))


# ---------------------------------------------------------------- brace_fill
def _field_init_text(fd, src):
    t = src[fd.location.offset + len(fd.spelling):fd.extent.end.offset].decode().strip()        # V75: its own part of `int x = 0, y = 0;`
    if t.startswith("="): return t[1:].strip()
    m = re.fullmatch(r"\{(.*)\}", t, re.S)
    return (m[1].strip() or None) if m else None


def brace_fill(path, flags):
    """`T{}` or `T{a}` where a left-out field's default is not a number, character or bool literal
    (a pointer's nullptr, say) gets the rest of the fields written out with their defaults: the
    same values, in the form the checked subset takes."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.INIT_LIST_EXPR or not _mine(c, path): continue
        rec = c.type.get_canonical().get_declaration()
        if rec is None or rec.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not _mine(rec, path): continue
        fields = [f for f in rec.get_children() if f.kind == K.FIELD_DECL]
        given = [k for k in c.get_children()]
        if len(given) >= len(fields): continue
        txt = src[c.extent.start.offset:c.extent.end.offset]
        if not (txt.startswith(b"{") and txt.endswith(b"}")): continue
        rest = []
        for f in fields[len(given):]:
            t = _field_init_text(f, src)
            if t is None: rest = None; break
            rest.append(t)
        if not rest: continue
        if any(not re.fullmatch(r"-?\d+|'.'|true|false|0\.0f?|-?\d+\.\d*f?", t) for t in rest):
            e = c.extent.end.offset - 1
            sep = ", " if given else ""
            edits.append((e, e, sep + ", ".join(rest)))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("helper_escape", helper_escape)) + 1, ("brace_fill", brace_fill))


# ---------------------------------------------------------------- dummy_nodes
def dummy_nodes(path, flags):
    """A local node whose address is taken (`ListNode fake{0, NULL}; head = &fake;`, the usual
    dummy head of a list) becomes a heap object: `ListNode* fake = heap_new<ListNode>(...)`, each
    `fake.f` becomes `fake->f` and `&fake` becomes `fake`. The checked subset can't point at a
    local struct. The object now lives until the root's Scope closes instead of until the end of
    the function, so a program that makes many of these holds on to them a while longer."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    edits = []
    for fn in _bodies(tu, path):
        body = _body(fn)
        if body is None: continue
        for v, par in _walk(body):
            if v.kind != K.VAR_DECL: continue
            rec = v.type.get_canonical().get_declaration()
            if rec is None or rec.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not _mine(rec, path): continue
            # a node type: it has a pointer to its own kind
            if not any(f.kind == K.FIELD_DECL and f.type.kind == cl.TypeKind.POINTER and
                       f.type.get_pointee().get_canonical().spelling == rec.type.get_canonical().spelling
                       for f in rec.get_children()): continue
            if any(m.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for m in rec.get_children()): continue
            uses = [(x, p) for x, p in _walk(fn) if x.kind == K.DECL_REF_EXPR and x.referenced is not None
                    and x.referenced.hash == v.hash]
            addr = False; ok = True; ued = []
            for x, p in uses:
                if p is not None and p.kind == K.UNARY_OPERATOR and [t.spelling for t in p.get_tokens()][:1] == ["&"]:
                    addr = True; ued.append((p.extent.start.offset, p.extent.end.offset, v.spelling)); continue
                if p is not None and p.kind == K.MEMBER_REF_EXPR:
                    # `x.f`: the `.` right after the name
                    e = x.extent.end.offset
                    j = e
                    while src[j:j + 1] in (b" ", b"\t"): j += 1
                    if src[j:j + 1] == b".": ued.append((j, j + 1, "->")); continue
                ok = False; break
            if not ok or not addr: continue
            ks = _kids(v)
            init = ks[-1] if ks else None
            tname = rec.spelling
            if init is not None and init.kind == K.INIT_LIST_EXPR:
                val = _txt(src, init)
                if not val.startswith("{"): continue
                val = tname + val
            elif init is None or init.kind == K.CALL_EXPR and not _kids(init):
                val = tname + "{}"
            else:
                continue
            dstmt = par if par is not None and par.kind == K.DECL_STMT and len(_kids(par)) == 1 else None
            if dstmt is None: continue
            edits.append((dstmt.extent.start.offset, _semi_end(src, dstmt.extent.end.offset),
                          f"{tname}* {v.spelling} = topstack::heap_new<{tname}>({val});"))
            edits += ued
    if edits:
        _apply(path, src, edits)
        t = path.read_bytes()
        if b"topstack/heap_pool.hpp" not in t:
            path.write_bytes(b"#include <topstack/heap_pool.hpp>\n" + t)
    return len([e for e in edits if "heap_new" in e[2]])


PASSES.insert(PASSES.index(("ctor_aggregate", ctor_aggregate)) + 1, ("dummy_nodes", dummy_nodes))


# ---------------------------------------------------------------- field_copies
def field_copies(path, flags):
    """`a->f = b->g;` (a pointer field copied from another object's) goes through a pointer
    variable: `T* t = b->g; a->f = t;`. A field store takes nullptr or a pointer variable."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            s0 = _strip(st)
            if st.kind == K.RETURN_STMT and _kids(st):
                # `return p->f;` of a pointer: `T* r = p->f; return r;`
                rv = _strip(_kids(st)[0])
                if rv.kind == K.MEMBER_REF_EXPR and rv.type.get_canonical().kind == cl.TypeKind.POINTER and \
                        "->" in [t.spelling for t in rv.get_tokens()]:
                    n = _tmp("f")
                    ind = _indent_at(src, st.extent.start.offset)
                    edits.append((st.extent.start.offset, st.extent.start.offset,
                                  f"{rv.type.get_canonical().spelling} {n} = {_txt(src, rv)};\n{ind}"))
                    edits.append((rv.extent.start.offset, rv.extent.end.offset, n))
                continue
            if s0.kind != K.BINARY_OPERATOR: continue
            ks = _kids(s0)
            if len(ks) != 2 or [t.spelling for t in s0.get_tokens()][len(list(ks[0].get_tokens())):][:1] != ["="]: continue
            lhs, rhs = _strip(ks[0]), _strip(ks[1])
            if lhs.kind != K.MEMBER_REF_EXPR or rhs.type.get_canonical().kind != cl.TypeKind.POINTER: continue
            if rhs.kind == K.MEMBER_REF_EXPR:
                if "->" not in [t.spelling for t in rhs.get_tokens()]: continue
            elif rhs.kind == K.CALL_EXPR:
                # `p->left = insert(p->left, v);`: the call's result goes into a local first
                # (the call runs before the store either way)
                if rhs.referenced is None or rhs.referenced.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not _mine(rhs.referenced, path): continue
                if rhs.spelling == "heap_new": continue
            else:
                continue
            n = _tmp("f")
            ind = _indent_at(src, st.extent.start.offset)
            ty = rhs.type.get_canonical().spelling
            edits.append((st.extent.start.offset, st.extent.start.offset, f"{ty} {n} = {_txt(src, rhs)};\n{ind}"))
            edits.append((rhs.extent.start.offset, rhs.extent.end.offset, n))
    if edits: _apply(path, src, edits)
    return len(edits) // 2


PASSES.insert(PASSES.index(("chain_reads", chain_reads)) + 1, ("field_copies", field_copies))


# ---------------------------------------------------------------- method_ops
def method_ops(path, flags):
    """`s += q.pop();` on a local number becomes `int t = q.pop(); s += t;`: the checker reads a
    method's result as a statement of its own."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            s0 = _strip(st)
            if s0.kind != K.COMPOUND_ASSIGNMENT_OPERATOR: continue
            l, r = _strip(_kids(s0)[0]), _strip(_kids(s0)[1])
            if l.kind != K.DECL_REF_EXPR or l.referenced is None or l.referenced.kind != K.VAR_DECL \
                    or l.referenced.semantic_parent.kind == K.TRANSLATION_UNIT: continue
            if r.kind != K.CALL_EXPR or r.referenced is None or r.referenced.kind != K.CXX_METHOD or not _mine(r.referenced, path): continue
            t = r.referenced.result_type.get_canonical()
            if t.kind not in _SCALARS: continue
            n = _tmp("m"); a = st.extent.start.offset
            edits += [(a, a, f"{t.spelling} {n} = {_txt(src, r)};\n{_indent_at(src, a)}"), (r.extent.start.offset, r.extent.end.offset, n)]
    if edits: _apply(path, src, edits)
    return len(edits) // 2


PASSES.insert(PASSES.index(("chain_reads", chain_reads)), ("method_ops", method_ops))


# ---------------------------------------------------------------- tested_fields
def tested_fields(path, flags):
    """A pointer field that is tested and then read again is read once, into a pointer the test is
    about (the checker follows a tested variable, not a tested field):
      `while (p->next != nullptr) { ...; p = p->next; }`  ->
          `while (true) { T* t = p->next; if (t == nullptr) break; ...; p = t; }`
      `if (p->left == nullptr) { ...; return; } p = p->left;`  ->
          `T* t = p->left; if (t == nullptr) { ...; return; } p = t;`
      `if (p->left != nullptr) { p = p->left; ... }`  and the same with else.
    Only where nothing between the two reads can change the field or the pointer."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []

    def test_of(c):
        """(the text of `p->f`, its node, True for `is null`), for a test of one pointer field."""
        c = _strip(c); neg = False
        if c.kind == K.UNARY_OPERATOR and next(iter(c.get_tokens())).spelling == "!":
            c = _strip(_kids(c)[0]); neg = True
        elif c.kind == K.BINARY_OPERATOR and len(_kids(c)) == 2:
            l, r = (_strip(k) for k in _kids(c))
            op = [t.spelling for t in c.get_tokens()][len(list(_kids(c)[0].get_tokens())):][:1]
            if op not in (["=="], ["!="]): return None
            if _is_null(l): l, r = r, l
            if not _is_null(r): return None
            c, neg = l, op == ["=="]
        if c.kind != K.MEMBER_REF_EXPR or c.type.get_canonical().kind != cl.TypeKind.POINTER: return None
        t = re.sub(r"\s", "", _txt(src, c))
        return (t, c, neg) if re.fullmatch(r"(?!this->)\w+->\w+", t) else None

    def reads(st, t):
        """The `p->f` that a statement `x = p->f;` or `T* x = p->f;` reads."""
        s0 = _strip(st)
        if st.kind == K.DECL_STMT and len(_kids(st)) == 1 and _kids(_kids(st)[0]): e = _strip(_kids(_kids(st)[0])[-1])
        elif s0.kind == K.BINARY_OPERATOR and len(_kids(s0)) == 2 and re.match(r"\s*\w+\s*=[^=]", _txt(src, s0)): e = _strip(_kids(s0)[1])
        else: return None
        return e if e.kind == K.MEMBER_REF_EXPR and re.sub(r"\s", "", _txt(src, e)) == t else None

    def leaves(st):
        b = _kids(st) if st.kind == K.COMPOUND_STMT else [st]
        return bool(b) and b[-1].kind in (K.RETURN_STMT, K.BREAK_STMT, K.CONTINUE_STMT)

    def quiet(sts, t):
        """Nothing in [sts] writes `p`, a field `f`, or calls code of the program."""
        p_, f_ = t.split("->")
        for st in sts:
            x = _txt(src, st)
            if re.search(rf"(?:->|\.)\s*{f_}\s*=[^=]", x) or re.search(rf"(?<![\w.>]){p_}\s*=[^=]|&\s*{p_}\b", x): return False
            for c, _ in _walk(st):
                if c.kind in (K.CONTINUE_STMT, K.LAMBDA_EXPR): return False
                if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c.referenced, path): return False
        return True

    def clash(st): return any(a < st.extent.end.offset and st.extent.start.offset < b for a, b, _ in edits)

    for blk, stmts in _stmt_lists(tu, path):
        for i, st in enumerate(stmts):
            if clash(st): continue
            if st.kind == K.WHILE_STMT and len(_kids(st)) == 2 and _kids(st)[1].kind == K.COMPOUND_STMT:
                cond, body = _kids(st); t = test_of(cond); b = _kids(body)
                if t is None or t[2] or not b: continue
                e = reads(b[-1], t[0])
                if e is None or b[-1].kind == K.DECL_STMT or not quiet(b[:-1], t[0]): continue
                n = _tmp("t"); o = body.extent.start.offset + 1; ind = _indent_at(src, b[0].extent.start.offset)
                edits += [(cond.extent.start.offset, cond.extent.end.offset, "true"),
                          (o, o, f"\n{ind}{t[1].type.get_canonical().spelling} {n} = {t[0]};\n{ind}if ({n} == nullptr) {{ break; }}"),
                          (e.extent.start.offset, e.extent.end.offset, n)]
            elif st.kind == K.IF_STMT and len(_kids(st)) in (2, 3):
                ks = _kids(st); t = test_of(ks[0])
                if t is None: continue
                yes, no = (ks[2] if len(ks) == 3 else None, ks[1]) if t[2] else (ks[1], ks[2] if len(ks) == 3 else None)
                e = None
                if yes is not None:
                    b = _kids(yes) if yes.kind == K.COMPOUND_STMT else [yes]
                    if b: e = reads(b[0], t[0])
                elif t[2] and leaves(no) and i + 1 < len(stmts): e = reads(stmts[i + 1], t[0])
                if e is None: continue
                n = _tmp("t"); a = st.extent.start.offset
                edits += [(a, a, f"{t[1].type.get_canonical().spelling} {n} = {t[0]};\n{_indent_at(src, a)}"),
                          (t[1].extent.start.offset, t[1].extent.end.offset, n), (e.extent.start.offset, e.extent.end.offset, n)]
    if edits: _apply(path, src, edits)
    return len(edits) // 3


PASSES.insert(PASSES.index(("chain_reads", chain_reads)), ("tested_fields", tested_fields))


# ---------------------------------------------------------------- dummy_params
_DUMMY = re.compile(r"(\w+)\s*\*\s*(\w+)\s*=\s*topstack::heap_new<\1>\(\1\{([^{}]*)\}\);")


def dummy_params(path, flags):
    """A helper that makes a dummy node from constants (`T* fake = heap_new<T>(T{-1, NULL});`, as
    dummy_nodes leaves it) and is called only from the root gets the node as an extra parameter
    instead: the root makes it right before each call, so each call still gets a fresh node, and
    it belongs to the root's Scope."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    fns = _fns(tu, path)
    calls = {}
    for f in fns:
        for x, par in _walk(f):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL:
                calls.setdefault(x.referenced.spelling, []).append((f, x))
    done = 0
    for h in fns:
        if h.spelling in ("main", ROOT): continue
        body = _body(h)
        if body is None: continue
        dummies = []
        for st in _kids(body):
            if st.kind != K.DECL_STMT: continue
            m = _DUMMY.fullmatch(_txt(src, st).strip() + (";" if not _txt(src, st).strip().endswith(";") else ""))
            if m is None:
                t = src[st.extent.start.offset:_semi_end(src, st.extent.end.offset)].decode().strip()
                m = _DUMMY.fullmatch(t)
            if m and all(re.fullmatch(r"\(?\s*(-?\d+|NULL|nullptr|true|false|'.')\s*\)?", v.strip()) for v in _split_top(m.group(3))):
                dummies.append((st, m))
        if not dummies: continue
        cs = calls.get(h.spelling, [])
        if not cs or any(f.spelling != ROOT for f, _ in cs): continue
        if any(f.hash == h.hash for f, _ in cs): continue
        # each call sits in a statement of a block of the root, and not in a loop's condition
        root = cs[0][0]
        parent = {}
        for x, p in _walk(root): parent[x.hash] = p
        sites = []
        for _, call in cs:
            st = call
            while parent.get(st.hash) is not None and parent[st.hash].kind != K.COMPOUND_STMT:
                st = parent[st.hash]
                if st.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT): st = None; break
            if st is None or parent.get(st.hash) is None: sites = None; break
            sites.append((st, call))
        if not sites: continue
        names = []
        for st, m in dummies:
            n = f"topstack_{m.group(2)}"
            names.append(n)
            edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset), f"{m.group(1)}* {m.group(2)} = {n};"))
        args = list(h.get_arguments())
        pos = (args[-1].extent.end.offset if args else None)
        ptxt = ", ".join(f"{m.group(1)}* {n}" for (st, m), n in zip(dummies, names))
        if pos is None:
            lp = src.index(b"(", h.location.offset); edits.append((lp + 1, lp + 1, ptxt))
        else:
            edits.append((pos, pos, ", " + ptxt))
        for st, call in sites:
            ind = _indent_at(src, st.extent.start.offset)
            made = []
            for (dst, m), n in zip(dummies, names):
                v = _tmp("d")
                made.append(v)
                edits.append((st.extent.start.offset, st.extent.start.offset,
                              f"{m.group(1)}* {v} = topstack::heap_new<{m.group(1)}>({m.group(1)}{{{m.group(3)}}});\n{ind}"))
            e = call.extent.end.offset - 1
            edits.append((e, e, (", " if list(call.get_arguments()) else "") + ", ".join(made)))
        # a declaration of the helper ahead of it takes the parameter too
        for c, _ in _walk(tu.cursor):
            if c.kind == K.FUNCTION_DECL and not c.is_definition() and c.spelling == h.spelling and _mine(c, path):
                rp = src.rindex(b")", c.extent.start.offset, c.extent.end.offset)
                edits.append((rp, rp, (", " if list(c.get_arguments()) else "") + ptxt))
        done += 1
    if edits: _apply(path, src, edits)
    return done


PASSES.insert(PASSES.index(("inline_value", inline_value)) + 1, ("dummy_params", dummy_params))


# ---------------------------------------------------------------- main_split
_SCALARS = (cl.TypeKind.INT, cl.TypeKind.UINT, cl.TypeKind.LONG, cl.TypeKind.ULONG, cl.TypeKind.LONGLONG,
            cl.TypeKind.ULONGLONG, cl.TypeKind.BOOL, cl.TypeKind.DOUBLE, cl.TypeKind.FLOAT, cl.TypeKind.SHORT, cl.TypeKind.USHORT,
            cl.TypeKind.CHAR_S, cl.TypeKind.UCHAR)


def main_split(path, flags):
    """`int main(int argc, char** argv)` that reads its arguments first (`if (argc > 1) n = atoi(argv[1]);`)
    keeps that part; the rest becomes the root `void topstack_main(int n, ...)`, called with the
    numbers main worked out. The root's code is unchanged, and so is what the program does."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    if any(f.spelling == ROOT for f in _fns(tu, path)): return 0
    m = next((f for f in _fns(tu, path) if f.spelling == "main"), None)
    if m is None: return 0
    ps = [k for k in _kids(m) if k.kind == K.PARM_DECL]
    if not ps: return 0
    body = _body(m)
    stmts = _kids(body)
    pset = {q.hash for q in ps}
    def uses_args(x):
        return any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash in pset for y, _ in _walk(x))
    if stmts and re.fullmatch(r"exit\s*\(\s*(0|EXIT_SUCCESS)\s*\)", _txt(src, stmts[-1]).strip().rstrip(";").strip()):    # V73
        _apply(path, src, [(stmts[-1].extent.start.offset, stmts[-1].extent.end.offset, "return 0")])
        return main_split(path, flags) or 1
    last = max((i for i, st in enumerate(stmts) if uses_args(st)), default=-1)
    if last < 0 or last == len(stmts) - 1: return 0
    # V73: a local declared up here that only the rest uses is declared there
    moved = []
    def names_of(x): return {y.referenced.hash for y, _ in _walk(x) if y.kind == K.DECL_REF_EXPR and y.referenced is not None}
    for i, st in enumerate(stmts[:last + 1]):
        vs = _kids(st)
        if st.kind != K.DECL_STMT or len(vs) != 1 or vs[0].kind != K.VAR_DECL: continue
        if any(vs[0].hash in names_of(o) for o in stmts[:last + 1] if o != st) or not any(vs[0].hash in names_of(o) for o in stmts[last + 1:]): continue
        if any(y.kind in (K.CALL_EXPR, K.DECL_REF_EXPR) and (y.referenced is None or y.referenced.kind != K.CONSTRUCTOR) for y, _ in _walk(vs[0])): continue
        moved.append(st)
    if moved:
        at = src.rfind(b"\n", 0, stmts[last + 1].extent.start.offset) + 1; ind = _indent_at(src, stmts[last + 1].extent.start.offset)
        ed = [(at, at, "".join(ind + src[st.extent.start.offset:_semi_end(src, st.extent.end.offset)].decode() + "\n" for st in moved))]
        ed += [(st.extent.start.offset, _semi_end(src, st.extent.end.offset), "") for st in moved]
        _apply(path, src, ed)
        return main_split(path, flags) or 1
    while True:                                  # a pointer the first part sets (a message's argv[1]) stays there, with its uses
        ptrs = {x.hash for st in stmts[:last + 1] for x, _ in _walk(st) if x.kind == K.VAR_DECL and x.type.get_canonical().kind == cl.TypeKind.POINTER}
        more = max((i for i, st in enumerate(stmts) if i > last and any(
            y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash in ptrs for y, _ in _walk(st))), default=last)
        if more == last or more - last > 3: break
        last = more
    if last == len(stmts) - 1: return 0
    pre, rest = stmts[:last + 1], stmts[last + 1:]
    if any(uses_args(st) for st in rest): return 0
    # the part that goes: returns only `return 0;`
    for st in rest:
        for r, _ in _walk(st):
            if (r.kind == K.RETURN_STMT and not _in_lambda(r)):
                v = [t.spelling for t in r.get_tokens()][1:]
                if v and v[-1] == ";": v = v[:-1]
                if v not in (["0"], ["EXIT_SUCCESS"]): return 0
    # the locals of the first part that the rest reads become the root's parameters (numbers only)
    pre_vars = {}
    for st in pre:
        for x, _ in _walk(st):
            if x.kind == K.VAR_DECL: pre_vars[x.hash] = x
    need = []
    for st in rest:
        for x, _ in _walk(st):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in pre_vars:
                v = pre_vars[x.referenced.hash]
                if v not in need: need.append(v)
    for v in need:
        if v.type.get_canonical().kind not in _SCALARS: return 0
        # a parameter is a copy: fine, as main does nothing with it after the call
    params = ", ".join(f"{v.type.spelling} {v.spelling}" for v in need)
    args = ", ".join(v.spelling for v in need)
    r0 = rest[0].extent.start.offset
    ls = src.rfind(b"\n", 0, r0) + 1
    bend = body.extent.end.offset - 1
    rest_txt = src[ls:bend].decode().rstrip()
    # the final `return 0;` of main is not part of the root
    lastst = rest[-1]
    if lastst.kind == K.RETURN_STMT:
        cut = src.rfind(b"\n", 0, lastst.extent.start.offset) + 1
        rest_txt = src[ls:cut].decode().rstrip()
    rest_txt = re.sub(r"return\s+(0|EXIT_SUCCESS)\s*;", "return;", rest_txt)
    root = f"void {ROOT}({params}) {{\n    topstack::Scope topstack_scope;\n{rest_txt}\n}}\n\n"
    main_rest = f"    {ROOT}({args});\n    return 0;\n"
    edits = [(m.extent.start.offset, m.extent.start.offset, root),
             (ls, bend, main_rest)]
    if b"topstack/stack.hpp" not in src: edits.append((0, 0, "#include <topstack/stack.hpp>\n"))   # the Scope's
    _apply(path, src, edits)
    return 1


PASSES.insert(PASSES.index(("main_root", main_root)), ("main_split", main_split))


# ---------------------------------------------------------------- ref_ptr_params
def ref_ptr_params(path, flags):
    """`void f(T*& head, ...)`, which re-points the caller's pointer, becomes `T* f(T* head, ...)`
    returning the pointer's final value, and each call `f(p, ...);` becomes `p = f(p, ...);`. The
    caller's pointer ends up with the same value as before (the checked subset takes no reference
    to a pointer). Only when every call names a plain variable and nothing else reads that
    variable during the call."""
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
    for h in fns:
        if h.spelling in ("main", ROOT) or h.result_type.kind != cl.TypeKind.VOID: continue
        ps = list(h.get_arguments())
        refs = [i for i, q in enumerate(ps) if q.type.kind == cl.TypeKind.LVALUEREFERENCE
                and q.type.get_pointee().get_canonical().kind == cl.TypeKind.POINTER]
        if len(refs) != 1: continue
        k = refs[0]; q = ps[k]
        cs = calls.get(h.spelling, [])
        if not cs: continue
        ok = True; sites = []
        for caller, call, par in cs:
            if par is None or par.kind != K.COMPOUND_STMT: ok = False; break
            args = list(call.get_arguments())
            if len(args) != len(ps): ok = False; break
            a = _strip(args[k])
            if a.kind != K.DECL_REF_EXPR: ok = False; break
            # the variable is not passed twice
            if sum(1 for b in args if any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and a.referenced is not None
                                          and y.referenced.hash == a.referenced.hash for y, _ in _walk(b))) != 1: ok = False; break
            sites.append((call, _txt(src, a)))
        if not ok: continue
        # globals the helper writes could be the same variable: only locals and parameters
        if any(a_ for a_ in cs if _strip(list(a_[1].get_arguments())[k]).referenced is not None and
               _strip(list(a_[1].get_arguments())[k]).referenced.semantic_parent is not None and
               _strip(list(a_[1].get_arguments())[k]).referenced.semantic_parent.kind == K.TRANSLATION_UNIT): continue
        body = _body(h)
        rt = q.type.get_pointee().spelling
        edits = []
        # the type: `void` -> `T*`, the parameter loses its `&`
        rs = h.extent.start.offset
        toks = list(h.get_tokens())
        vt = next((t for t in toks if t.spelling == "void"), None)
        if vt is None or vt.extent.start.offset > h.location.offset: continue
        edits.append((vt.extent.start.offset, vt.extent.end.offset, rt))
        ptoks = list(q.get_tokens())
        amp = next((t for t in ptoks if t.spelling == "&"), None)
        if amp is None: continue
        edits.append((amp.extent.start.offset, amp.extent.end.offset, ""))
        for r, _ in _walk(body):
            if (r.kind == K.RETURN_STMT and not _in_lambda(r)):
                edits.append((r.extent.start.offset, _semi_end(src, r.extent.end.offset), f"return {q.spelling};"))
        stmts = _kids(body)
        if not stmts or stmts[-1].kind != K.RETURN_STMT:
            e = body.extent.end.offset - 1
            edits.append((e, e, f"    return {q.spelling};\n"))
        for call, name in sites:
            edits.append((call.extent.start.offset, call.extent.start.offset, f"{name} = "))
        for c, _ in _walk(tu.cursor):
            if c.kind == K.FUNCTION_DECL and not c.is_definition() and c.spelling == h.spelling and _mine(c, path):
                ct = list(c.get_tokens())
                v2 = next((t for t in ct if t.spelling == "void"), None)
                a2 = next((t for t in ct if t.spelling == "&"), None)
                if v2 is None or a2 is None: ok = False; break
                edits.append((v2.extent.start.offset, v2.extent.end.offset, rt))
                edits.append((a2.extent.start.offset, a2.extent.end.offset, ""))
        if not ok: continue
        _apply(path, src, edits)
        return 1 + ref_ptr_params(path, flags)
    return done


PASSES.insert(PASSES.index(("main_split", main_split)), ("ref_ptr_params", ref_ptr_params))


# ---------------------------------------------------------------- init_scalars
def init_scalars(path, flags):
    """A number or pointer local declared without a value (`int n;`) starts at 0 / nullptr: a
    program whose behaviour is defined never reads it before assigning it, so this changes
    nothing, and the checker then needs no proof that every path assigns it first."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for fn in _fns(tu, path) + _member_fns(tu, path):
        for v, par in _walk(fn):
            if v.kind != K.VAR_DECL or par is None or par.kind != K.DECL_STMT: continue
            if v.storage_class == cl.StorageClass.STATIC: continue
            t = v.type.get_canonical()
            if t.kind not in _SCALARS + (cl.TypeKind.POINTER,) or v.type.is_const_qualified(): continue
            if any(True for _ in v.get_children() if _.kind not in (K.TYPE_REF, K.NAMESPACE_REF)): continue
            toks = [x.spelling for x in v.get_tokens()]
            if "=" in toks or "{" in toks or "(" in toks: continue
            e = v.extent.end.offset
            zero = {cl.TypeKind.POINTER: "nullptr", cl.TypeKind.BOOL: "false", cl.TypeKind.FLOAT: "0.0f", cl.TypeKind.DOUBLE: "0.0", cl.TypeKind.CHAR_S: "'\\0'"}.get(t.kind, "0")
            edits.append((e, e, f" = {zero}"))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("cin_locals", cin_locals)), ("init_scalars", init_scalars))


# ---------------------------------------------------------------- for_assign
def for_assign(path, flags):
    """`for (i = a; cond; inc) body` with an `i` declared earlier becomes `i = a; while (cond) {
    body inc; }`: the checked for loop declares its counter. Not when the body has a `continue`
    of this loop."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, par in _walk(tu.cursor):
        if c.kind != K.FOR_STMT or not _mine(c, path) or par is None or par.kind != K.COMPOUND_STMT: continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        t = _txt(src, c)
        m = re.match(r"for\s*\(\s*([^;{}]*?=[^;{}]*?);([^;{}]*);([^;{}]*)\)\s*", t, re.S)
        if not m or not m.group(2).strip() or not m.group(3).strip(): continue
        if re.match(r"\s*(?:[\w:<>]+\s+)+[\w*&]*\s*\w+\s*=", m.group(1)) and not re.match(r"\s*\w+\s*=", m.group(1)): continue
        if not re.match(r"\s*\w+\s*=", m.group(1)): continue
        body = _kids(c)[-1]
        if body.kind != K.COMPOUND_STMT: continue
        conts = []
        def find(n):
            for k in _kids(n):
                if k.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT): continue
                if k.kind == K.CONTINUE_STMT: conts.append(k)
                find(k)
        find(body)
        if conts: continue
        ind = _indent_at(src, c.extent.start.offset)
        inner = src[body.extent.start.offset + 1:body.extent.end.offset - 1].decode().rstrip()
        edits.append((c.extent.start.offset, body.extent.end.offset,
                      f"{m.group(1).strip()};\n{ind}while ({m.group(2).strip()}) {{{inner}\n{ind}    {m.group(3).strip()};\n{ind}}}"))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("for_pointer", for_pointer)) + 1, ("for_assign", for_assign))


# ---------------------------------------------------------------- min_max
def min_max(path, flags):
    """`std::max(a, b)` / `std::min(a, b)` of numbers becomes a local worked out in front of the
    statement: `T m = a; T o = b; if (o > m) { m = o; }` (for min, `o < m`), what the library
    function returns. The checked subset calls only the program's own functions."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT):
                scan = _kids(st)[0] if st.kind in (K.IF_STMT, K.SWITCH_STMT) else None
                if scan is None: continue
            else:
                scan = st
                if _has_block(st): continue
            parent = {}
            for x, p in _walk(scan): parent[x.hash] = p
            hits = []
            for x, _ in _walk(scan):
                if x.kind != K.CALL_EXPR or x.spelling not in ("max", "min") or x.referenced is None or not _in_std(x.referenced): continue
                args = list(x.get_arguments())
                t = x.type.get_canonical()
                if t.kind == cl.TypeKind.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
                if len(args) != 2 or t.kind not in _SCALARS: continue
                if _conditional_part(x, scan, parent): continue
                # innermost only: no max/min inside its own arguments this round
                if any(y.kind == K.CALL_EXPR and y.spelling in ("max", "min") and y.hash != x.hash for a in args for y, _ in _walk(a)): continue
                hits.append((x, args))
            if not hits: continue
            ind = _indent_at(src, st.extent.start.offset)
            pre = []
            for x, args in sorted(hits, key=lambda h: h[0].extent.start.offset):
                ty = re.sub(r"\bconst\s+|\s*&$", "", x.type.get_canonical().spelling).strip()
                m, o = _tmp("m"), _tmp("o")
                op = ">" if x.spelling == "max" else "<"
                pre.append(f"{ty} {m} = {_txt(src, args[0])}; {ty} {o} = {_txt(src, args[1])}; if ({o} {op} {m}) {{ {m} = {o}; }}")
                edits.append((x.extent.start.offset, x.extent.end.offset, m))
            edits.append((st.extent.start.offset, st.extent.start.offset, ("\n" + ind).join(pre) + "\n" + ind))
    if edits:
        _apply(path, src, edits)
        return len(edits) + min_max(path, flags)
    return 0


PASSES.insert(PASSES.index(("call_args", call_args)), ("min_max", min_max))


# ---------------------------------------------------------------- anon_objects
def anon_objects(path, flags):
    """A class or struct with methods, a constructor or a destructor at file scope, with the
    definitions of its members written after it, goes into an unnamed namespace (V63): the
    verifier certifies an object only there, where no other file can define the same name.
    Only when everything from the class to its last member definition is the class, its
    members, comments and other file-local definitions (no root, no main, no global)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    top = [c for c in tu.cursor.get_children() if _mine(c, path)]
    edits = []; spans = []
    for i, c in enumerate(top):
        if c.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not c.is_definition(): continue
        if not any(k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) for k in c.get_children()): continue
        # its members defined out of line, after it
        last = i
        for j in range(i + 1, len(top)):
            d = top[j]
            if d.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and d.semantic_parent is not None \
                    and d.semantic_parent.hash == c.hash:
                last = j
        ok = True
        for d in top[i + 1:last + 1]:
            if d.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and d.semantic_parent is not None \
                    and d.semantic_parent.hash == c.hash: continue
            if d.kind == K.FUNCTION_DECL and d.spelling not in (ROOT, "main"): continue
            if d.kind in (K.STRUCT_DECL, K.CLASS_DECL): continue
            ok = False; break
        if not ok: continue
        # a variable declared with the class (`struct node {...} *start;`) stays outside: skip
        e = top[last].extent.end.offset
        e = _semi_end(src, e)
        if any(v.kind == K.VAR_DECL and v.extent.start.offset <= c.extent.start.offset < v.extent.end.offset for v in top): continue
        s0 = c.extent.start.offset
        ls = src.rfind(b"\n", 0, s0) + 1
        for d in top:                                                    # V105: `class Node;` in front of it names the same class
            if d.kind == c.kind and not d.is_definition() and d.get_usr() == c.get_usr() and d.semantic_parent.kind == K.TRANSLATION_UNIT and (m := re.compile(rb"\s*(?:class|struct)\s+\w+\s*;").match(src, d.extent.start.offset)):
                edits += [(d.extent.start.offset, d.extent.start.offset, "namespace { "), (m.end(), m.end(), " }")]
        if spans and s0 < spans[-1]: continue                             # V105: it stands between another class and that one's members
        spans.append(e); edits.append((ls, ls, "namespace {\n"))
        le = src.find(b"\n", e)
        le = len(src) if le < 0 else le
        edits.append((le, le, "\n}  // namespace"))
    if edits: _apply(path, src, edits)
    return len(edits) // 2


PASSES.insert(PASSES.index(("static", make_static)) + 1, ("anon_objects", anon_objects))


# ---------------------------------------------------------------- early_returns
def early_returns(path, flags):
    """In a void function or method that makes heap objects and opens no Scope (one the verifier
    copies into each caller, V63), `if (c) { A; return; } B;` at the top of its body becomes
    `if (c) { A; } else { B; }`: the same paths, with no return in the middle, which a copied
    body can't have."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    for fn, _ in _walk(tu.cursor):
        if fn.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not fn.is_definition() or not _mine(fn, path): continue
        if fn.spelling in (ROOT, "main") or fn.result_type.kind != cl.TypeKind.VOID: continue
        body = _body(fn)
        if body is None: continue
        txt = _txt(src, body)
        # V63: one the verifier places at its calls: it makes objects, or it is a method (that
        # may re-point its object's pointer fields)
        if ("heap_new" not in txt and fn.kind != K.CXX_METHOD) or "topstack::Scope" in txt: continue
        # the blocks whose end is the function's end: the body, and the branches of an if
        # that is the last statement of such a block
        def tails(blk):
            yield blk
            ks = _kids(blk)
            if ks and ks[-1].kind == K.IF_STMT:
                for br in _kids(ks[-1])[1:]:
                    if br.kind == K.COMPOUND_STMT: yield from tails(br)
        for stmts, st, i in ((_kids(b_), x, n_) for b_ in tails(body) for n_, x in enumerate(_kids(b_))):
            if st.kind != K.IF_STMT or len(_kids(st)) != 2: continue
            then = _kids(st)[1]
            seq = _kids(then) if then.kind == K.COMPOUND_STMT else [then]
            if not seq or seq[-1].kind != K.RETURN_STMT or _kids(seq[-1]): continue
            if any((x.kind == K.RETURN_STMT and not _in_lambda(x)) for s_ in seq[:-1] for x, _ in _walk(s_)): continue
            rest = stmts[i + 1:]
            if not rest: continue
            ind = _indent_at(src, st.extent.start.offset)
            cond = _txt(src, _kids(st)[0])
            keep = "".join("\n" + ind + "    " + src[s_.extent.start.offset:_semi_end(src, s_.extent.end.offset)].decode()
                           for s_ in seq[:-1])
            r0 = rest[0].extent.start.offset
            r1 = _semi_end(src, rest[-1].extent.end.offset)
            ls = src.rfind(b"\n", 0, r0) + 1
            moved = src[ls:r1].decode()
            moved = "\n".join(("    " + l if l.strip() else l) for l in moved.splitlines())
            new = f"if ({cond}) {{{keep}\n{ind}}} else {{\n{moved}\n{ind}}}" if keep else \
                f"if (!({cond})) {{\n{moved}\n{ind}}}"
            _apply(path, src, [(st.extent.start.offset, r1, new)])
            return 1 + early_returns(path, flags)
    return 0


PASSES.insert(PASSES.index(("anon_objects", anon_objects)), ("early_returns", early_returns))


# ---------------------------------------------------------------- ptr_bufs
_CONT = re.compile(r"^(?:const )?std::(queue|stack|vector)<(.*)>$")


def _cont_kind(t):
    """('queue'|'stack'|'vector', element type) for a std::queue/stack/vector of pointers to a
    struct, or a queue/stack of numbers; else None."""
    c = t.get_canonical()
    m = _CONT.match(c.spelling)
    if not m or c.get_num_template_arguments() < 1: return None
    e = c.get_template_argument_type(0).get_canonical()
    if e.kind == cl.TypeKind.POINTER and e.get_pointee().get_canonical().kind == cl.TypeKind.RECORD:
        return m.group(1), e
    if m.group(1) != "vector" and _scalar(e): return m.group(1), e
    return None


def ptr_bufs(path, flags):
    """V63: a local `std::queue<T*>`, `std::stack<T*>` or `std::vector<T*>` (a queue or stack of
    numbers too), in a void or bool function, becomes a `topstack::GrowBuf`. A pointer element is
    held in a one-field struct `topstack_T_ref { T* p = nullptr; }` (a GrowBuf element is a number
    or a struct), so `v[i]` becomes `v[i].p`.
      push(e) / push_back(e)  ->  `if (!q.push(topstack_T_ref{e})) return;` (as vector_bufs does)
      stack: top() / pop()    ->  `s[k].p` with k = s_n - 1 / `s_n = s_n - 1;` (s_n counts
                              the elements in use; a push reuses a popped slot: a GrowBuf of
                              pointers is never truncated)
      queue: front() / pop()  ->  `q[q_head].p` / `q_head = q_head + 1;`
      empty() / size()        ->  the same counts written with size() (and q_head)
    V75: no index test is added (a front() of a queue that may be empty is reported). A queue keeps its popped elements
    until the function ends (the GrowBuf never shrinks from the front)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _bodies(tu, path)
    done = 0
    for f in fns:
        ret = _return_for(f)
        if ret is None: continue
        parent = {}
        for x, p in _walk(f): parent[x.hash] = p
        for v, par in _walk(f):
            if v.kind != K.VAR_DECL or par is None or par.kind != K.DECL_STMT or len(_kids(par)) != 1: continue
            ck = _cont_kind(v.type)
            if ck is None or v.type.kind == cl.TypeKind.LVALUEREFERENCE: continue
            kind, et = ck
            init = [k for k in _kids(v) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if any(k.kind != K.CALL_EXPR or _kids(k) for k in init): continue          # only `std::queue<T*> q;`
            isptr = et.kind == cl.TypeKind.POINTER
            if isptr:
                rec = et.get_pointee().get_canonical().get_declaration()
                if rec is None or not _mine(rec, path): continue
                tname = rec.spelling
                wrap = f"topstack_{tname}_ref"
            else:
                tname = et.spelling
            name = v.spelling
            head = f"{name}_head"
            edits = []
            ok = True
            # a vector used only as a stack (push_back, back, pop_back, size, empty) is one
            used = {p.spelling for x, p in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None
                    and x.referenced.hash == v.hash and p is not None and p.kind == K.MEMBER_REF_EXPR}
            alias = {}
            if kind == "vector" and "back" in used | {"pop_back"} and used <= {"push_back", "back", "pop_back", "size", "empty"} \
                    and not any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash
                                and p is not None and p.kind == K.CALL_EXPR and p.spelling == "operator[]" for x, p in _walk(f)):
                kind = "stack"
                alias = {"push_back": "push", "back": "top", "pop_back": "pop"}
            for x, p in _walk(f):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
                p1 = p
                while p1 is not None and p1.kind == K.UNEXPOSED_EXPR: p1 = parent.get(p1.hash)
                if p1 is not None and p1.kind == K.CALL_EXPR and p1.spelling == "operator[]" and kind == "vector":
                    if isptr: edits.append((p1.extent.end.offset, p1.extent.end.offset, ".p"))
                    continue
                if p1 is None or p1.kind != K.MEMBER_REF_EXPR: ok = False; break
                m = alias.get(p1.spelling, p1.spelling)
                call = parent.get(p1.hash)
                if call is None or call.kind != K.CALL_EXPR: ok = False; break
                st = parent.get(call.hash)
                while st is not None and st.kind == K.UNEXPOSED_EXPR: st = parent.get(st.hash)
                stmt_level = st is not None and st.kind == K.COMPOUND_STMT
                cs, ce = call.extent.start.offset, call.extent.end.offset
                ind = _indent_at(src, cs)
                if m in ("push", "push_back") and kind == ("vector" if m == "push_back" else kind) and stmt_level:
                    a = list(call.get_arguments())
                    if len(a) != 1: ok = False; break
                    a0 = _strip(a[0]); at = _txt(src, a[0])
                    simple = a0.kind in (K.DECL_REF_EXPR, K.INTEGER_LITERAL, K.CXX_NULL_PTR_LITERAL_EXPR, K.GNU_NULL_EXPR) or at in ("NULL", "nullptr")
                    pre = ""
                    if not simple:
                        t = _tmp("e")
                        pre = f"{et.spelling} {t} = {at};\n{ind}"
                        at = t
                    val = f"{wrap}{{{at}}}" if isptr else at
                    if kind == "stack":
                        # a stack reuses its popped slots: s_n counts the elements in use
                        cnt = f"{name}_n"
                        edits.append((cs, _semi_end(src, ce),
                                      f"{pre}if ({cnt} >= 0 && {cnt} < {name}.size()) {{ {name}[{cnt}]{'.p' if isptr else ''} = {at}; }} "
                                      f"else {{ if (!{name}.push({val})) {ret} }}\n{ind}{cnt} = {cnt} + 1;"))
                    else:
                        edits.append((cs, _semi_end(src, ce), f"{pre}if (!{name}.push({val})) {ret}"))
                elif m == "pop" and stmt_level and kind in ("queue", "stack"):
                    edits.append((cs, _semi_end(src, ce),
                                  f"{head} = {head} + 1;" if kind == "queue" else f"{name}_n = {name}_n - 1;"))
                elif m in ("front", "top") and (m == "front") == (kind == "queue"):
                    # only as the whole right side of `T x = q.front();` or `x = q.front();`
                    if st is None: ok = False; break
                    d = st
                    if d.kind == K.VAR_DECL:
                        ds = parent.get(d.hash)
                        if ds is None or ds.kind != K.DECL_STMT or len(_kids(ds)) != 1 or d.type.is_const_qualified(): ok = False; break
                        s0, s1 = ds.extent.start.offset, _semi_end(src, ds.extent.end.offset)
                        lhs = src[s0:d.location.offset + len(d.spelling)].decode(); first = ""
                    elif d.kind == K.BINARY_OPERATOR and parent.get(d.hash) is not None and parent[d.hash].kind == K.COMPOUND_STMT \
                            and _strip(_kids(d)[0]).kind == K.DECL_REF_EXPR:
                        lhs = _txt(src, _kids(d)[0])
                        s0, s1 = d.extent.start.offset, _semi_end(src, d.extent.end.offset)
                        first = ""
                    else:
                        ok = False; break
                    if kind == "queue":
                        idx = head
                    else:
                        idx = _tmp("k")
                        first += f"int {idx} = {name}_n - 1;\n{ind}"
                    edits.append((s0, s1, f"{first}{lhs} = {name}[{idx}]{'.p' if isptr else ''};"))
                elif m == "empty":
                    edits.append((cs, ce, f"({head} >= {name}.size())" if kind == "queue" else
                                  f"({name}_n <= 0)" if kind == "stack" else f"({name}.size() == 0)"))
                elif m == "size":
                    if kind == "queue": edits.append((cs, ce, f"({name}.size() - {head})"))
                    if kind == "stack": edits.append((cs, ce, f"{name}_n"))
                elif m == "clear" and stmt_level and kind == "vector":
                    pass
                else:
                    ok = False; break
            if not ok: continue
            elt = wrap if isptr else tname
            dpre = f"topstack::GrowBuf<{elt}> {name};"
            if kind == "queue": dpre += f"\n{_indent_at(src, par.extent.start.offset)}int {head} = 0;"
            if kind == "stack": dpre += f"\n{_indent_at(src, par.extent.start.offset)}int {name}_n = 0;"
            edits.append((par.extent.start.offset, _semi_end(src, par.extent.end.offset), dpre))
            if isptr and f"struct {wrap}".encode() not in src:
                # the holder struct, right after the pointee's definition
                rd = rec.get_definition() or rec
                e = _semi_end(src, rd.extent.end.offset)
                edits.append((e, e, f"\nstruct {wrap} {{\n    {tname}* p = nullptr;\n}};"))
            if b"topstack/grow_buf.hpp" not in src: edits.append((0, 0, "#include <topstack/grow_buf.hpp>\n"))
            _apply(path, src, edits)
            return 1 + ptr_bufs(path, flags)
    return done


PASSES.insert(PASSES.index(("vector_bufs", vector_bufs)) + 1, ("ptr_bufs", ptr_bufs))


# ---------------------------------------------------------------- brace_ifs
def brace_ifs(path, flags):
    """An if or else branch that is one statement gets braces too (V63), so later rewrites can put
    a statement in front of it; not an `else if`, and not a bare jump (`return;`, `return false;`,
    `break;`, `continue;`), which the checked forms take either way."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.IF_STMT or not _mine(c, path): continue
        for b in _kids(c)[1:]:
            if b.kind in (K.COMPOUND_STMT, K.NULL_STMT, K.IF_STMT, K.BREAK_STMT, K.CONTINUE_STMT): continue
            if b.kind in (K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT): continue
            if b.kind == K.RETURN_STMT and (not _kids(b) or [t.spelling for t in b.get_tokens()][1:2] in (["false"], ["true"])): continue
            end = _semi_end(src, b.extent.end.offset)
            edits.append((b.extent.start.offset, b.extent.start.offset, "{ "))
            edits.append((end, end, " }"))
    if edits: _apply(path, src, edits)
    return len(edits) // 2


PASSES.insert(PASSES.index(("brace_bodies", brace_bodies)) + 1, ("brace_ifs", brace_ifs))


# ---------------------------------------------------------------- loop_returns
def loop_returns(path, flags):
    """In a void function or method that makes heap objects and opens no Scope, whose body ends
    with a loop, a `return;` inside that loop (not in a loop within it) becomes `break;`: the
    function ends right after the loop either way."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for fn, _ in _walk(tu.cursor):
        if fn.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not fn.is_definition() or not _mine(fn, path): continue
        if fn.spelling in (ROOT, "main") or fn.result_type.kind != cl.TypeKind.VOID: continue
        body = _body(fn)
        if body is None: continue
        txt = _txt(src, body)
        # V63: one the verifier places at its calls: it makes objects, or it is a method (that
        # may re-point its object's pointer fields)
        if ("heap_new" not in txt and fn.kind != K.CXX_METHOD) or "topstack::Scope" in txt: continue
        ks = _kids(body)
        if not ks or ks[-1].kind not in (K.WHILE_STMT, K.FOR_STMT): continue
        loop = ks[-1]
        def find(n):
            for k in _kids(n):
                if k.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.SWITCH_STMT, K.LAMBDA_EXPR): continue
                if (k.kind == K.RETURN_STMT and not _in_lambda(k)) and not _kids(k):
                    edits.append((k.extent.start.offset, _semi_end(src, k.extent.end.offset), "break;"))
                find(k)
        find(_kids(loop)[-1])
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("early_returns", early_returns)), ("loop_returns", loop_returns))
# V63: a function or method that opens no Scope may make heap objects for its caller as it is;
# the Scope-and-Escape forms of V59 are no longer needed
PASSES = [p for p in PASSES if p[0] not in ("helper_escape",)]


# ---------------------------------------------------------------- ptr_ternary
def ptr_ternary(path, flags):
    """`T* x = c ? a : b;` becomes `T* x = nullptr; if (c) { x = a; } else { x = b; }`: the checked
    subset declares a pointer from one value. Only one of a and b is read, as before."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind == K.BINARY_OPERATOR and len(_kids(st)) == 2:                      # V70: x = c ? a : b;
                l, e = _strip(_kids(st)[0]), _strip(_kids(st)[1])
                if l.kind == K.DECL_REF_EXPR and l.type.get_canonical().kind == cl.TypeKind.POINTER and e.kind == K.CONDITIONAL_OPERATOR \
                        and [t.spelling for t in st.get_tokens()][len(list(_kids(st)[0].get_tokens()))] == "=":
                    c, a, b = (_txt(src, z) for z in _kids(e))
                    edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset),
                                  f"if ({c}) {{ {l.spelling} = {a}; }} else {{ {l.spelling} = {b}; }}"))
                continue
            if st.kind != K.DECL_STMT or len(_kids(st)) != 1: continue
            v = _kids(st)[0]
            if v.kind != K.VAR_DECL or v.type.get_canonical().kind != cl.TypeKind.POINTER or v.type.is_const_qualified(): continue
            ks = [k for k in _kids(v) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
            if not ks: continue
            e = _strip(ks[-1])
            if e.kind != K.CONDITIONAL_OPERATOR or len(_kids(e)) != 3: continue
            c, a, b = _kids(e)
            ind = _indent_at(src, st.extent.start.offset)
            head = src[st.extent.start.offset:v.location.offset + len(v.spelling)].decode()
            edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset),
                          f"{head} = nullptr;\n{ind}if ({_txt(src, c)}) {{ {v.spelling} = {_txt(src, a)}; }} "
                          f"else {{ {v.spelling} = {_txt(src, b)}; }}"))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("call_args", call_args)), ("ptr_ternary", ptr_ternary))


# ---------------------------------------------------------------- inline_methods
def inline_methods(path, flags):
    """A void method with no return, called as a statement `m(args);` from another method of its
    class, is copied in at that call: its parameters become locals set from the arguments and
    its locals get a prefix. A method that makes objects for its caller (V63) is placed at a
    call from the caller's own code only, so a method that calls it is copied out first."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    n = 0
    for cls, _ in _walk(tu.cursor):
        if cls.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not cls.is_definition() or not _mine(cls, path): continue
        meths = {}
        for c, _ in _walk(tu.cursor):
            if c.kind == K.CXX_METHOD and c.is_definition() and c.semantic_parent is not None and c.semantic_parent.hash == cls.hash:
                meths[c.spelling] = meths.get(c.spelling, []) + [c]
        for name, defs in meths.items():
            if len(defs) != 1: continue                       # overloads: leave alone
            h = defs[0]
            if h.result_type.kind != cl.TypeKind.VOID or h.is_static_method(): continue
            body = _body(h)
            if body is None or any((x.kind == K.RETURN_STMT and not _in_lambda(x)) for x, _ in _walk(body)): continue
            if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.hash == h.hash for x, _ in _walk(body)): continue
            ps = list(h.get_arguments())
            local = {x.hash for x, _ in _walk(body) if x.kind == K.VAR_DECL} | {q.hash for q in ps}
            for other in [d for ds in meths.values() for d in ds if d.hash != h.hash]:
                ob = _body(other)
                if ob is None: continue
                for call, par in _walk(ob):
                    if call.kind != K.CALL_EXPR or call.referenced is None or call.referenced.hash != h.hash: continue
                    if par is None or par.kind != K.COMPOUND_STMT: continue
                    mref = _kids(call)[0] if _kids(call) else None
                    toks = [t.spelling for t in mref.get_tokens()] if mref is not None else []
                    if toks not in ([name], ["this", "->", name]): continue
                    pre = f"{name}{call.extent.start.line}_"
                    args = list(call.get_arguments())
                    if len(args) != len(ps): continue
                    # V104: a reference to a variable is that variable
                    same = {q.hash: _txt(src, a) for q, a in zip(ps, args) if q.type.kind == cl.TypeKind.LVALUEREFERENCE and _strip(a).kind == K.DECL_REF_EXPR and re.fullmatch(r"\w+", _txt(src, a))
                            and _strip(a).type.get_canonical().spelling.replace("const ", "") == q.type.get_pointee().get_canonical().spelling.replace("const ", "")}
                    ed = []
                    for x, _ in _walk(body):
                        if x.kind == K.VAR_DECL and x.hash in local:
                            ed.append((x.location.offset, x.location.offset + len(x.spelling), pre + x.spelling))
                        elif x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in local:
                            ed.append((x.extent.start.offset, x.extent.end.offset, same.get(x.referenced.hash, pre + x.spelling)))
                    b0, b1 = body.extent.start.offset + 1, body.extent.end.offset - 1
                    # a name inside a macro's arguments (`assert(x)`) has the macro's extent: only
                    # copy a body whose every renamed name is where its text says it is
                    if any(src[s0:e0].decode(errors="replace") != t[len(pre):] and t not in same.values() for s0, e0, t in ed): continue
                    if len(set((s0, e0) for s0, e0, _ in ed)) != len(ed): continue
                    piece = bytearray(src[b0:b1])
                    for s0, e0, t in sorted(ed, reverse=True):
                        piece[s0 - b0:e0 - b0] = t.encode()
                    ind = _indent_at(src, call.extent.start.offset)
                    raw = [l for l in piece.decode().splitlines() if l.strip()]
                    base = min(len(l) - len(l.lstrip()) for l in raw) if raw else 0
                    decl = "".join(f"{q.type.spelling} {pre}{q.spelling} = {_txt(src, a)};\n{ind}" for q, a in zip(ps, args) if q.hash not in same)
                    text = decl + ("\n" + ind).join(l[base:] for l in raw)
                    _apply(path, src, [(call.extent.start.offset, _semi_end(src, call.extent.end.offset), text)])
                    return 1 + inline_methods(path, flags)
    return n


PASSES.insert(PASSES.index(("early_returns", early_returns)), ("inline_methods", inline_methods))


# ---------------------------------------------------------------- quiet_dtors
def quiet_dtors(path, flags):
    """A destructor that only moves the object's own pointers about (it calls nothing but the
    class's own methods, which call nothing else and free nothing: once the deletes are gone,
    `~Queue() { while (front) dequeue(); }` is such a one) goes. It changes nothing a program
    can see: the object is dead right after. The Scope frees the nodes (a `heap_delete` in them
    only frees one earlier)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for cls, _ in _walk(tu.cursor):
        if cls.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not cls.is_definition() or not _mine(cls, path): continue
        dt = next((c for c, _ in _walk(tu.cursor) if c.kind == K.DESTRUCTOR and c.is_definition()
                   and c.semantic_parent is not None and c.semantic_parent.hash == cls.hash), None)
        if dt is None or _body(dt) is None: continue
        seen = set(); todo = [dt]; ok = True
        while todo and ok:
            f = todo.pop()
            if f.hash in seen: continue
            seen.add(f.hash)
            b = _body(f)
            if b is None: ok = False; break
            for x, _ in _walk(b):
                if x.kind == K.CALL_EXPR:
                    r = x.referenced
                    if r is not None and r.spelling == "heap_delete": continue     # the Scope frees it anyway
                    # V75: a list of pointers the destructor keeps for itself, and functions of the file
                    # that do no more than this one may
                    m = _strip(_kids(x)[0]) if _kids(x) else None
                    if m is not None and m.kind == K.MEMBER_REF_EXPR and _kids(m) and r is not None and not _mine(r, path):
                        o = _strip(_kids(m)[0])
                        if o.kind == K.DECL_REF_EXPR and o.referenced is not None and o.referenced.kind == K.VAR_DECL and \
                                re.match(r"(const )?std::(vector|stack|queue|deque|list)<[\w: ]+\*", o.type.get_canonical().spelling): continue
                    if r is not None and r.kind == K.CONSTRUCTOR and re.match(r"std::(vector|stack|queue|deque|list)<[\w: ]+\*", x.type.get_canonical().spelling): continue
                    if r is not None and r.kind == K.FUNCTION_DECL and _mine(r, path) and r.get_definition() is not None:
                        todo.append(r.get_definition()); continue
                    if r is None or r.kind != K.CXX_METHOD or r.semantic_parent is None or r.semantic_parent.hash != cls.hash:
                        ok = False; break
                    todo.append(r.get_definition() or r)
                elif x.kind in (K.CXX_DELETE_EXPR, K.CXX_NEW_EXPR): ok = False; break
                elif x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and \
                        x.referenced.semantic_parent is not None and x.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE):
                    ok = False; break
        if not ok: continue
        # the declaration in the class and a definition outside it both go
        for c, _ in _walk(tu.cursor):
            if c.kind == K.DESTRUCTOR and _mine(c, path) and c.semantic_parent is not None and c.semantic_parent.hash == cls.hash:
                s0, e0 = c.extent.start.offset, _semi_end(src, c.extent.end.offset)
                ls = src.rfind(b"\n", 0, s0) + 1
                le = src.find(b"\n", e0)
                if src[ls:s0].strip() == b"" and src[e0:le].strip() == b"": edits.append((ls, le + 1, ""))
                else: edits.append((s0, e0, ""))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("inline_methods", inline_methods)), ("quiet_dtors", quiet_dtors))


# ---------------------------------------------------------------- const_ptr_locals
def _picks(tu, fn, v, path):
    """Is the pointer v handed to one of several functions of the program, so that its type decides which?"""
    for c, _ in _walk(fn):
        if c.kind != K.CALL_EXPR or c.referenced is None or not _mine(c.referenced, path): continue
        for a in c.get_arguments():
            while a.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(a)) == 1: a = _kids(a)[0]
            if a.kind == K.DECL_REF_EXPR and a.referenced is not None and a.referenced.hash == v.hash:
                r = c.referenced; p = r.semantic_parent
                same = [x for x in _kids(p) if x.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.FUNCTION_TEMPLATE) and x.spelling.split("<")[0] == r.spelling.split("<")[0]] if p is not None else []
                if len({x.canonical.hash for x in same}) > 1 or any(x.kind == K.FUNCTION_TEMPLATE for x in same): return True
    return False


def const_ptr_locals(path, flags):
    """A local `const T* p` (or `T* const p`) loses its const: it only stops the function writing
    through p or re-pointing it, which a program that compiles never does, and the checked
    subset compares and copies pointers of one type, `T*`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for fn in _fns(tu, path) + [c for c, _ in _walk(tu.cursor) if c.kind == K.CXX_METHOD and c.is_definition() and _mine(c, path)]:
        for v, par in _walk(fn):
            if v.kind != K.VAR_DECL or par is None or par.kind != K.DECL_STMT: continue
            t = v.type
            if t.get_canonical().kind != cl.TypeKind.POINTER: continue
            if not (t.is_const_qualified() or t.get_pointee().is_const_qualified()): continue
            # V106: `Value(text)` may be another constructor for a char* than for a const char*, and a literal goes into a char* with no more than a warning
            if t.get_pointee().is_const_qualified() and (t.get_pointee().get_canonical().kind in (cl.TypeKind.CHAR_S, cl.TypeKind.WCHAR) or _picks(tu, fn, v, path)): continue
            toks = list(v.get_tokens())
            for k, tk in enumerate(toks):
                if tk.extent.start.offset >= v.location.offset: break
                if tk.spelling == "const":
                    e = tk.extent.end.offset
                    while src[e:e + 1] in (b" ", b"\t"): e += 1
                    edits.append((tk.extent.start.offset, e, ""))
    edits = sorted(set(edits))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("param_const", param_const)) + 1, ("const_ptr_locals", const_ptr_locals))


def _binop(c, src):
    """The operator of a binary expression, read from the text between its two sides."""
    ks = _kids(c)
    if len(ks) != 2: return ""
    t = src[ks[0].extent.end.offset:ks[1].extent.start.offset].decode("utf-8", "replace")
    return re.sub(r"//[^\n]*|/\*.*?\*/|[\s()]", "", t, flags=re.S)


def field_tests(path, flags):
    """V77: a pointer field that is a condition by itself, `while (p->next && p->next->next)`, is written `p->next != nullptr`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    def cond(c):
        """c is read as a truth value."""
        while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(c)) == 1: c = _kids(c)[0]
        if c.kind == K.BINARY_OPERATOR and _binop(c, src) in ("&&", "||"):
            for k in _kids(c): cond(k)
        elif c.kind == K.UNARY_OPERATOR and _txt(src, c).startswith("!"):
            k = _kids(c)[0]; i = k
            while i.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(i)) == 1: i = _kids(i)[0]
            if i.kind == K.MEMBER_REF_EXPR and i.type.get_canonical().kind == cl.TypeKind.POINTER: edits.append((c.extent.start.offset, c.extent.end.offset, f"({_txt(src, i)} == nullptr)"))
            else: cond(k)
        elif c.kind == K.MEMBER_REF_EXPR and c.type.get_canonical().kind == cl.TypeKind.POINTER: edits.append((c.extent.start.offset, c.extent.end.offset, f"({_txt(src, c)} != nullptr)"))
    for c, _ in _walk(tu.cursor):
        if not _mine(c, path) or not _kids(c): continue
        if c.kind in (K.IF_STMT, K.WHILE_STMT, K.CONDITIONAL_OPERATOR): cond(_kids(c)[0])
        elif c.kind == K.DO_STMT: cond(_kids(c)[-1])
        elif c.kind == K.FOR_STMT:
            t = _txt(src, c); ks = _kids(c); m = re.match(r"for\s*\(([^;]*);([^;]*);", t)
            if m and m[2].strip():
                lo = c.extent.start.offset + len(t[:m.start(2)].encode()); hi = c.extent.start.offset + len(t[:m.end(2)].encode())
                for k in ks:
                    if lo <= k.extent.start.offset and k.extent.end.offset <= hi: cond(k)
    if not edits: return 0
    _apply(path, src, sorted(set(edits)))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def chained_loops(path, flags):
    """V77: `while (p->next != nullptr && p->next->next != nullptr) B` reads through a field its own condition tested. The tests
    come one at a time: `while (true) { T* n = p->next; if (n == nullptr) break; if (!(n->next != nullptr)) break; B }`."""
    done = 0
    while done < 50:
        tu, errs = _parse(path, flags)
        if errs: return done
        src = path.read_bytes(); edit = None
        for c, _ in _walk(tu.cursor):
            if c.kind != K.WHILE_STMT or not _mine(c, path) or len(_kids(c)) != 2 or _kids(c)[1].kind != K.COMPOUND_STMT: continue
            cond, body = _kids(c); parts = []
            def split(e):
                x = _strip(e)
                if x.kind == K.BINARY_OPERATOR and _binop(x, src) == "&&":
                    for k in _kids(x): split(k)
                else: parts.append(x)
            split(cond)
            text = [_txt(src, x) for x in parts]; hit = False; out = []
            if len(parts) < 2 or any(re.search(r"\+\+|--|(?<![=!<>])=(?!=)|\w\s*\(", t) for t in text): continue
            for i, t in enumerate(text):
                m = re.fullmatch(r"\(*\s*(\w+(?:->\w+)+)\s*!=\s*(?:nullptr|NULL)\s*\)*", t)
                if m and any(re.search(rf"(?<![\w>.]){re.escape(m[1])}\s*->", z) for z in text[i + 1:]):
                    l = [k for k in _kids(parts[i])] if parts[i].kind == K.BINARY_OPERATOR else []
                    if l:
                        n = _tmp("n"); ty = l[0].type.get_canonical().get_pointee().spelling.replace("(anonymous namespace)::", ""); hit = True
                        out += [f"{ty}* {n} = {m[1]};", f"if ({n} == nullptr) break;"]
                        text[i + 1:] = [re.sub(rf"(?<![\w>.]){re.escape(m[1])}(?=\s*->)", n, z) for z in text[i + 1:]]
                        continue
                out.append(f"if (!({t})) break;")
            if not hit: continue
            ind = _indent_at(src, c.extent.start.offset)
            edit = (c.extent.start.offset, body.extent.start.offset + 1, "while (true) {" + "".join(f"\n{ind}    {o}" for o in out)); break
        if edit is None: return done
        _apply(path, src, [edit])
        if _parse(path, flags)[1]: path.write_bytes(src); return done
        done += 1
    return done


def tail_loops(path, flags):
    """V77: a function that returns a pointer and calls itself only as `return f(p->left, k);` runs that call as another turn of a
    loop: `while (true) { ... p = p->left; continue; ... }`. The pointer proof follows a loop's result, not a recursive call's."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for f in _bodies(tu, path):
        if f.kind != K.FUNCTION_DECL or f.result_type.get_canonical().kind != cl.TypeKind.POINTER: continue
        ps = list(f.get_arguments()); body = _body(f); h = f.canonical.hash
        if any(p.type.get_canonical().kind in (cl.TypeKind.LVALUEREFERENCE, cl.TypeKind.RVALUEREFERENCE) and not p.type.get_canonical().get_pointee().is_const_qualified() and "GrowBuf" not in p.type.spelling or not p.spelling for p in ps): continue
        mine = lambda c: c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == h
        calls = [c for c, _ in _walk(body) if mine(c)]; tails = []; bad = False
        def go(x, loop):
            nonlocal bad
            for k in _kids(x):
                if k.kind == K.LAMBDA_EXPR or k.kind == K.UNARY_OPERATOR and _txt(src, k).startswith("&") and any(_txt(src, k)[1:].strip(" ()") == p.spelling for p in ps): bad = True
                if k.kind == K.RETURN_STMT and _kids(k):
                    c = _strip(_kids(k)[0])
                    if mine(c) and not loop and not any(mine(z) for q in c.get_arguments() for z, _ in _walk(q)): tails.append((k, c)); continue
                go(k, loop or k.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.SWITCH_STMT))
        go(body, False)
        if bad or not tails or len(tails) != len(calls): continue
        es = []
        for r, c in tails:
            sets = []
            for p, x in zip(ps, c.get_arguments()):
                t = _txt(src, x)
                if t.strip() == p.spelling: continue
                if p.type.get_canonical().kind in (cl.TypeKind.LVALUEREFERENCE, cl.TypeKind.RVALUEREFERENCE) or p.type.is_const_qualified(): sets = None; break
                sets.append((p, t))
            if sets is None or len(list(c.get_arguments())) != len(ps): es = None; break
            if len(sets) == 1: t = f"{sets[0][0].spelling} = {sets[0][1]}; continue;"
            else:
                ts = [(p, x, _tmp("a")) for p, x in sets]
                t = " ".join(f"{p.type.spelling.replace('(anonymous namespace)::', '')} {v} = {x};" for p, x, v in ts) + "".join(f" {p.spelling} = {v};" for p, _, v in ts) + " continue;"
            e = _semi_end(src, r.extent.end.offset)
            es.append((r.extent.start.offset, e, "{ " + t + " }"))
        if es is None: continue
        b0 = body.extent.start.offset + 1; b1 = body.extent.end.offset - 1
        # a run that reaches the end of the body without a return would have been undefined; it does not start another turn
        edits += es + [(b0, b0, "\n    while (true) {"), (b1, b1, "}\n")]; n += 1
    if not edits: return 0
    _apply(path, src, sorted(edits))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return n


def returned_calls(path, flags):
    """V77: `if (c) { root = f(x); } else { ... } return root;` returns f(x) where it is set last: `if (c) { return f(x); } ...`.
    In a recursive function a pointer set from another function's result is a form the checked code does not take."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for f in _bodies(tu, path):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.result_type.get_canonical().kind != cl.TypeKind.POINTER: continue
        if not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash for x, _ in _walk(_body(f))): continue
        ks = _kids(_body(f))
        if len(ks) < 2 or ks[-1].kind != K.RETURN_STMT or ks[-2].kind != K.IF_STMT or not _kids(ks[-1]): continue
        v = _strip(_kids(ks[-1])[0])
        if v.kind != K.DECL_REF_EXPR or v.referenced is None or v.referenced.kind not in (K.VAR_DECL, K.PARM_DECL): continue
        def last(b):
            if b.kind == K.COMPOUND_STMT:
                if _kids(b): last(_kids(b)[-1])
            elif b.kind == K.IF_STMT:
                for k in _kids(b)[1:]: last(k)
            else:
                x = _strip(b)
                if x.kind == K.BINARY_OPERATOR and _binop(x, src) == "=":
                    l, r = _kids(x); l = _strip(l); r0 = _strip(r)
                    if l.kind == K.DECL_REF_EXPR and l.referenced is not None and l.referenced.hash == v.referenced.hash and \
                            (r0.kind == K.CXX_NEW_EXPR or r0.kind == K.CALL_EXPR and not (r0.referenced is not None and r0.referenced.canonical.hash == f.canonical.hash)):
                        edits.append((b.extent.start.offset, r.extent.start.offset, "return "))
        last(ks[-2])
    if not edits: return 0
    _apply(path, src, sorted(set(edits)))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def zero_inits(path, flags):
    """V77: `T t = {0};` and `T t = {};` of a struct whose fields all start as zero by themselves is `T t;`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    def zeros(r):
        fl = [k for k in _kids(r) if k.kind == K.FIELD_DECL]
        if not fl or any(k.kind in (K.CONSTRUCTOR, K.CXX_BASE_SPECIFIER) for k in _kids(r)): return False
        for f in fl:
            t = f.type.get_canonical()
            if t.kind == cl.TypeKind.RECORD:
                d = t.get_declaration().get_definition()
                if d is None or not zeros(d): return False
            elif not re.search(r"(?:=\s*|\{\s*)(?:0[uUlL]*|0\.0f?|0\.f?|false|nullptr|NULL|'\\0')\s*\}?\s*$", _txt(src, f)): return False
        return True
    for c, _ in _walk(tu.cursor):
        if c.kind != K.VAR_DECL or not _mine(c, path) or c.type.get_canonical().kind != cl.TypeKind.RECORD or c.semantic_parent is None or c.semantic_parent.kind == K.TRANSLATION_UNIT: continue
        m = re.fullmatch(r"(.*\w)\s*=\s*\{\s*(?:0\s*)?\}", _txt(src, c), re.S); d = c.type.get_canonical().get_declaration().get_definition()
        if m and d is not None and _mine(d, path) and zeros(d): edits.append((c.extent.start.offset + len(m[1].encode()), c.extent.end.offset, ""))
    if not edits: return 0
    _apply(path, src, edits)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def plain_structs(path, flags):
    """V77: `T() {}` goes from a struct with no other constructor and no method (its fields have their defaults), and a struct of
    fields alone leaves the unnamed namespace it was in: the checked code names it without one."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, p in _walk(tu.cursor):
        if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path) or p is None: continue
        ks = _kids(c); fns = [k for k in ks if k.kind in (K.CONSTRUCTOR, K.DESTRUCTOR, K.CXX_METHOD, K.FUNCTION_TEMPLATE)]
        if any(k.kind in (K.CXX_BASE_SPECIFIER, K.FRIEND_DECL, K.VAR_DECL) for k in ks): continue
        if len(fns) == 1 and fns[0].kind == K.CONSTRUCTOR and re.fullmatch(rf"{re.escape(c.spelling)}\s*\(\s*\)\s*(\{{\s*\}}|=\s*default)", _txt(src, fns[0])):
            f = fns.pop(); e = f.extent.end.offset; e = e + 1 if src[e:e + 1] == b";" else e; edits.append((f.extent.start.offset, e, ""))
        if not fns and c.kind == K.STRUCT_DECL and p.kind == K.NAMESPACE and p.spelling == "" and len([k for k in _kids(p)]) == 1:
            o = p.extent.start.offset; m = re.match(rb"namespace\s*\{", src[o:]); e = p.extent.end.offset
            if m: edits += [(o, o + m.end(), ""), (e - 1, e, "")]
    if not edits: return 0
    _apply(path, src, edits)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def inline_templates(path, flags):
    """V77: `template <typename T> void log(T msg) { std::cout << "x" << msg << "\\n"; }`, one statement that names its parameter once:
    each call `log("...");` with a literal or a plain name is that statement, and the template goes."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []; n = 0
    for f, _ in _walk(tu.cursor):
        if f.kind != K.FUNCTION_TEMPLATE or not _mine(f, path): continue
        t = _txt(src, f); m = re.fullmatch(r"template\s*<\s*(?:typename|class)\s+(\w+)\s*>\s*(?:static\s+|inline\s+)*void\s+(\w+)\s*\(\s*(?:const\s+)?\1\s*&?\s*(\w+)\s*\)\s*(?:const\s*)?\{(.*)\}", t, re.S)
        if not m: continue
        body = re.sub(r"//[^\n]*|/\*.*?\*/", "", m[4], flags=re.S).strip(); x = m[3]
        bare = re.sub(r'"(?:\\.|[^"\\])*"', '""', body)
        if body.count(";") != 1 or not body.endswith(";") or "{" in bare or len(re.findall(rf"\b{x}\b", bare)) != 1: continue
        calls = [c for c, p in _walk(tu.cursor) if c.kind == K.CALL_EXPR and c.spelling == m[2] and _mine(c, path)]
        good = []
        for c in calls:
            a = list(c.get_arguments()); at = _txt(src, a[0]) if len(a) == 1 else ""
            if not re.fullmatch(rf"(?:this\s*->\s*)?{m[2]}\s*\(.*\)", _txt(src, c), re.S) or not re.fullmatch(r'"(?:\\.|[^"\\])*"(?:\s*"(?:\\.|[^"\\])*")*|\w+', at): break
            good.append((c.extent.start.offset, _semi_end(src, c.extent.end.offset), re.sub(rf"\b{x}\b(?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)", lambda _: at, body)))
        else:
            if good: edits += good + [(f.extent.start.offset, f.extent.end.offset, "")]; n += 1
    if not edits: return 0
    _apply(path, src, sorted(edits))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return n


def heap_values(path, flags):
    """V77: `heap_new<T>()` is `heap_new<T>(T{})`, the value the checked code wants to see: every field's own default. A struct
    with a constructor of its own, and one with a base or virtual functions, stays as it is."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("heap_new", "make") or not _mine(c, path) or list(c.get_arguments()): continue
        t = _txt(src, c); m = re.fullmatch(r"(topstack::(?:heap_new|make)<\s*(.+?)\s*>\s*\()\s*\)", t, re.S)
        if not m or c.type.get_canonical().kind != cl.TypeKind.POINTER: continue
        p = c.type.get_canonical().get_pointee().get_canonical()
        if p.kind == cl.TypeKind.RECORD:
            d = p.get_declaration().get_definition()
            if d is None or any(k.kind in (K.CONSTRUCTOR, K.CXX_BASE_SPECIFIER) or k.kind == K.CXX_METHOD and k.is_virtual_method() for k in _kids(d)): continue
            fl = [k for k in _kids(d) if k.kind == K.FIELD_DECL]
            simple = all(f.type.get_canonical().kind not in (cl.TypeKind.RECORD, cl.TypeKind.CONSTANTARRAY) for f in fl)
            v = f"{m[2]}{{{', '.join(_field_default(f, src).strip('{}') or '0' for f in fl) if simple else ''}}}"
        elif p.kind == cl.TypeKind.BOOL: v = "false"
        elif p.kind in (cl.TypeKind.INT, cl.TypeKind.UINT, cl.TypeKind.LONG, cl.TypeKind.ULONG, cl.TypeKind.LONGLONG, cl.TypeKind.ULONGLONG, cl.TypeKind.SHORT, cl.TypeKind.DOUBLE, cl.TypeKind.FLOAT):
            v = {cl.TypeKind.DOUBLE: "0.0", cl.TypeKind.FLOAT: "0.0f", cl.TypeKind.UINT: "0u", cl.TypeKind.LONG: "0L", cl.TypeKind.ULONG: "0ul"}.get(p.kind, "0")
        else: continue
        edits.append((c.extent.start.offset, c.extent.end.offset, f"{m[1]}{v})"))
    if not edits: return 0
    _apply(path, src, edits)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


PASSES.insert(PASSES.index(("cout_args", cout_args)), ("heap_values", heap_values))
PASSES[0:0] = [("inline_templates", inline_templates), ("field_tests", field_tests), ("chained_loops", chained_loops), ("tail_loops", tail_loops), ("returned_calls", returned_calls)]
PASSES.insert(PASSES.index(("heap_values", heap_values)), ("plain_structs", plain_structs))
PASSES.insert(PASSES.index(("heap_values", heap_values)), ("zero_inits", zero_inits))
PASSES.insert(PASSES.index(("cout_args", cout_args)), ("include_stop", include_stop))


def buffer_names(path, flags):
    """V75: a bool function of the program called `push` (or put, resize, make) reads like a GrowBuf's to the checker's
    parser when its result is tested: it gets a `_`."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); fields = {c.spelling for c, _ in _walk(tu.cursor) if c.kind == K.FIELD_DECL and _mine(c, path)}      # nor one with the name of a field
    fs = {f.canonical.hash: f.spelling for f in _fns(tu, path) if f.spelling in ("push", "put", "resize", "make", "extend") and f.result_type.kind == cl.TypeKind.BOOL or f.spelling in fields}
    if not fs: return 0
    edits = []
    for c, _ in _walk(tu.cursor):
        if not _mine(c, path): continue
        d = c if c.kind == K.FUNCTION_DECL else c.referenced if c.kind == K.DECL_REF_EXPR else None
        if d is not None and d.canonical.hash in fs: o = c.location.offset; edits.append((o, o + len(fs[d.canonical.hash]), fs[d.canonical.hash] + "_"))
    _apply(path, src, sorted(set(edits)))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(fs)


PASSES.insert(PASSES.index(("include_stop", include_stop)) + 1, ("buffer_names", buffer_names))


# ---------------------------------------------------------------- struct_kw
def struct_kw(path, flags):
    """`struct node* next;` (C's way of naming a struct type) becomes `node* next;`: the same
    type, spelled as the checked form spells it. Fields, locals, parameters and results."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if not _mine(c, path) or c.kind not in (K.FIELD_DECL, K.VAR_DECL, K.PARM_DECL, K.FUNCTION_DECL, K.CXX_METHOD): continue
        toks = list(c.get_tokens())
        for k in range(len(toks) - 1):
            if toks[k].extent.start.offset >= c.location.offset: break
            if toks[k].spelling in ("struct", "class") and toks[k + 1].kind == cl.TokenKind.IDENTIFIER and \
                    (k + 2 >= len(toks) or toks[k + 2].spelling != "{"):
                e = toks[k].extent.end.offset
                while src[e:e + 1] in (b" ", b"\t"): e += 1
                edits.append((toks[k].extent.start.offset, e, ""))
    edits = sorted(set(edits))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("field_defaults", field_defaults)) + 1, ("struct_kw", struct_kw))


# ---------------------------------------------------------------- chain_assign
def chain_assign(path, flags):
    """`a = b = e;` becomes `b = e; a = b;`: what the chain does, one store at a time (the checked
    subset assigns one variable per statement)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            e = _strip(st)
            if e.kind != K.BINARY_OPERATOR: continue
            ks = _kids(e)
            if len(ks) != 2: continue
            op = [t.spelling for t in e.get_tokens()][len(list(ks[0].get_tokens())):][:1]
            if op != ["="]: continue
            inner = _strip(ks[1])
            if inner.kind != K.BINARY_OPERATOR or len(_kids(inner)) != 2: continue
            op2 = [t.spelling for t in inner.get_tokens()][len(list(_kids(inner)[0].get_tokens())):][:1]
            if op2 != ["="]: continue
            a, b = _txt(src, ks[0]), _txt(src, _kids(inner)[0])
            if not re.fullmatch(r"[\w.]+(->\w+)?", a) or not re.fullmatch(r"[\w.]+(->\w+)?", b): continue
            ind = _indent_at(src, st.extent.start.offset)
            edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset),
                          f"{b} = {_txt(src, _kids(inner)[1])};\n{ind}{a} = {b};"))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- ctor_defaults
def ctor_defaults(path, flags):
    """A class's constructor with no parameters that only sets fields to constants
    (`list() { head = nullptr; }`, `Q() { front = rear = NULL; }`) gives those values to the
    fields' declarations instead and keeps an empty body: the object starts the same."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for cls, _ in _walk(tu.cursor):
        if cls.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not cls.is_definition() or not _mine(cls, path): continue
        fields = {f.spelling: f for f in _kids(cls) if f.kind == K.FIELD_DECL}
        for ct, _ in _walk(tu.cursor):
            if ct.kind != K.CONSTRUCTOR or not ct.is_definition() or ct.semantic_parent is None or ct.semantic_parent.hash != cls.hash: continue
            if list(ct.get_arguments()): continue
            body = _body(ct)
            if body is None or not _kids(body): continue
            vals = {}
            ok = True
            def take(e):
                e = _strip(e)
                if e.kind != K.BINARY_OPERATOR or len(_kids(e)) != 2: return None
                l = _strip(_kids(e)[0])
                if l.kind != K.MEMBER_REF_EXPR or l.spelling not in fields: return None
                r = _strip(_kids(e)[1])
                if r.kind == K.BINARY_OPERATOR:            # a chain: `front = rear = NULL`
                    v = take(r)
                    if v is None: return None
                else:
                    v = _txt(src, r).strip()
                    if not re.fullmatch(r"-?\d+|NULL|nullptr|true|false|'.'", v): return None
                vals[l.spelling] = v
                return v
            for st in _kids(body):
                if take(st) is None: ok = False; break
            if not ok: continue
            for n, v in vals.items():
                f = fields[n]
                ftoks = [t.spelling for t in f.get_tokens()]
                if "=" in ftoks or "{" in ftoks: ok = False; break
            if not ok: continue
            for n, v in vals.items():
                f = fields[n]
                if f.type.get_canonical().kind == cl.TypeKind.POINTER and v in ("NULL", "0"): v = "nullptr"
                edits.append((f.extent.end.offset, f.extent.end.offset, f" = {v}"))
            edits.append((body.extent.start.offset, body.extent.end.offset, "{}"))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("class_ctors", class_ctors)), ("ctor_defaults", ctor_defaults))
PASSES.insert(PASSES.index(("split_decls", split_decls)) + 1, ("chain_assign", chain_assign))

# V63: asserts become plain ifs first, so no later rewrite renames a name inside the macro's
# arguments (whose extent is the macro's)
PASSES = [p for p in PASSES if p[0] != "assert"]
PASSES.insert(PASSES.index(("doc_comments", doc_comments)) + 1, ("assert", assert_if))


# ---------------------------------------------------------------- field_cmp
def field_cmp(path, flags):
    """In an if's test, `p->f == q` (or `!=`) with f a pointer field: the field is read into a
    pointer first, `T* t = p->f; if (t == q)`: the checked comparison takes two pointers. Not
    when the read sits on the right of && or || (it might not run)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind != K.IF_STMT: continue
            cond = _kids(st)[0]
            parent = {}
            for x, p in _walk(cond): parent[x.hash] = p
            hits = []
            # a field the test reads unconditionally anyway (`p->f != NULL && q != p->f`) can be
            # read first wherever else it appears: the read happens either way
            always = {_txt(src, y) for y, _ in _walk(cond) if y.kind == K.MEMBER_REF_EXPR and not _conditional_part(y, cond, parent)}
            for x, _ in _walk(cond):
                if x.kind != K.BINARY_OPERATOR or len(_kids(x)) != 2: continue
                op = [t.spelling for t in x.get_tokens()][len(list(_kids(x)[0].get_tokens())):][:1]
                if op not in (["=="], ["!="]): continue
                for side in _kids(x):
                    s0 = _strip(side)
                    if s0.kind == K.MEMBER_REF_EXPR and s0.type.get_canonical().kind == cl.TypeKind.POINTER and \
                            "->" in [t.spelling for t in s0.get_tokens()] and \
                            (not _conditional_part(s0, cond, parent) or _txt(src, s0) in always):
                        other = _strip([k for k in _kids(x) if k.hash != side.hash][0]) if len(_kids(x)) == 2 else None
                        if other is not None and other.type.get_canonical().kind == cl.TypeKind.POINTER:
                            hits.append(s0)
            if not hits: continue
            ind = _indent_at(src, st.extent.start.offset)
            pre = []
            for h in sorted(hits, key=lambda h: h.extent.start.offset):
                n = _tmp("c")
                pre.append(f"{h.type.get_canonical().spelling} {n} = {_txt(src, h)};")
                edits.append((h.extent.start.offset, h.extent.end.offset, n))
            edits.append((st.extent.start.offset, st.extent.start.offset, ("\n" + ind).join(pre) + "\n" + ind))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("chain_reads", chain_reads)), ("field_cmp", field_cmp))


# ---------------------------------------------------------------- const_ptr_params
def const_ptr_params(path, flags):
    """A parameter `const T* p` (T a struct of the file) becomes `T* p` when every call passes a
    pointer to a non-const T: the function compiles with p const, so it never writes through it,
    and the checked subset passes node pointers of one type."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    fns = _fns(tu, path)
    for f in fns:
        ps = list(f.get_arguments())
        for i, q in enumerate(ps):
            t = q.type
            if t.kind != cl.TypeKind.POINTER or not t.get_pointee().is_const_qualified(): continue
            rec = t.get_pointee().get_canonical().get_declaration()
            if rec is None or rec.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not _mine(rec, path): continue
            ok = True
            for c, _ in _walk(tu.cursor):
                if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.canonical.hash != f.canonical.hash: continue
                args = list(c.get_arguments())
                if i >= len(args): ok = False; break
                a = _strip(args[i])
                at = a.type.get_canonical()
                if at.kind == cl.TypeKind.POINTER and at.get_pointee().is_const_qualified(): ok = False; break
            if not ok: continue
            if any(d.kind == K.FUNCTION_DECL and not d.is_definition() and d.spelling == f.spelling and _mine(d, path)
                   for d, _ in _walk(tu.cursor)): continue
            toks = list(q.get_tokens())
            for tk in toks:
                if tk.extent.start.offset >= q.location.offset: break
                if tk.spelling == "const":
                    e = tk.extent.end.offset
                    while src[e:e + 1] in (b" ", b"\t"): e += 1
                    edits.append((tk.extent.start.offset, e, ""))
                    break
    edits = sorted(set(edits))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- rec_calls
def rec_calls(path, flags):
    """A call of a recursive function of the file inside a larger expression (`return
    height(l) - height(r);`) is read into a local first, in front of the statement: the checked
    subset keeps a recursive call in an expression only in some forms. Not from the right of
    &&, || or ?:, nor out of a statement that has a block of its own."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    fns = _fns(tu, path)
    rec = {f.canonical.hash for f in fns if any(x.kind == K.CALL_EXPR and x.referenced is not None
                                                 and x.referenced.canonical.hash == f.canonical.hash for x, _ in _walk(_body(f) or f))}
    if not rec: return 0
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.IF_STMT, K.SWITCH_STMT):
                scan = _kids(st)[0]
            elif st.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT):
                continue
            else:
                scan = st
                if _has_block(st): continue
            parent = {}
            for x, p in _walk(scan): parent[x.hash] = p
            hits = []
            for x, _ in _walk(scan):
                if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.canonical.hash not in rec: continue
                if x.type.get_canonical().kind not in _SCALARS: continue
                p = parent.get(x.hash)
                while p is not None and p.kind == K.UNEXPOSED_EXPR: p = parent.get(p.hash)
                # already a whole initializer, assignment right side or return value: leave it
                own = next((f for f in fns if f.extent.start.offset <= x.extent.start.offset < f.extent.end.offset), None)
                # V73: `return f(...)` of another function's recursion is read into a local too
                if p is None or p.kind in (K.VAR_DECL, K.COMPOUND_STMT) or p.kind == K.RETURN_STMT and (own is None or own.canonical.hash in rec or own.spelling == "main") or \
                        (p.kind == K.BINARY_OPERATOR and [t.spelling for t in p.get_tokens()][len(list(_kids(p)[0].get_tokens())):][:1] == ["="]
                         and _strip(_kids(p)[0]).kind != K.MEMBER_REF_EXPR):         # V73: `p->f = rec(...)` is not one
                    continue
                if _conditional_part(x, scan, parent): continue
                if any(h.extent.start.offset <= x.extent.start.offset < h.extent.end.offset for h in hits): continue
                hits.append(x)
            if not hits: continue
            ind = _indent_at(src, st.extent.start.offset)
            pre = []
            for h in sorted(hits, key=lambda h: h.extent.start.offset):
                n = _tmp("h")
                pre.append(f"{h.type.get_canonical().spelling} {n} = {_txt(src, h)};")
                edits.append((h.extent.start.offset, h.extent.end.offset, n))
            edits.append((st.extent.start.offset, st.extent.start.offset, ("\n" + ind).join(pre) + "\n" + ind))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("param_const", param_const)) + 1, ("const_ptr_params", const_ptr_params))
PASSES.insert(PASSES.index(("call_args", call_args)) + 1, ("rec_calls", rec_calls))


# ---------------------------------------------------------------- vec_returns
def _enclosing_stmt(x, parent):
    """The statement of a block that x is part of, and that block; or (None, None) when x sits
    in a loop's head (it would then run more than once)."""
    c = x
    while True:
        p = parent.get(c.hash)
        if p is None: return None, None
        if p.kind == K.COMPOUND_STMT: return c, p
        if p.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT) and c.hash != _kids(p)[-1].hash:
            return None, None
        if p.kind == K.IF_STMT and c.hash != _kids(p)[0].hash:
            return None, None
        c = p


def vec_returns(path, flags):
    """V65 (tool): a function returning `std::vector<T>` of numbers becomes
    `bool f(..., std::vector<T>& topstack_out)`: the local vector it returns is
    `topstack_out` itself (the caller's, which starts empty), `return v;` becomes `return true;`,
    `return g(a);` (g converted too) becomes `return g(a, topstack_out);`. Each call
    `std::vector<T> x = f(a);` becomes `std::vector<T> x; if (!f(a, x)) return;`, and a call
    used as a value goes through such a local first. A `std::vector<T>` parameter taken by value
    that the function only reads becomes `const std::vector<T>&`. vector_bufs then turns the
    vectors into GrowBufs, so a failed push stops the program where the vector would have thrown
    on running out of memory."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _fns(tu, path)
    byname = {}
    for f in fns: byname.setdefault(f.spelling, []).append(f)
    # value parameters that are only read -> const&
    edits = []
    for f in fns:
        for q in f.get_arguments():
            if q.type.kind == cl.TypeKind.LVALUEREFERENCE or _vec_elem(q.type) is None: continue
            body = _body(f)
            if body is None: continue
            ro = True
            for x, par in _walk(body):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == q.hash:
                    if par is not None and par.kind == K.MEMBER_REF_EXPR and par.spelling not in ("size", "empty", "operator[]", "at", "begin", "end"):
                        ro = False
                    if par is not None and par.kind == K.BINARY_OPERATOR and _strip(_kids(par)[0]).hash == x.hash:
                        ro = False
            # an indexed write, `v[i] = e`
            for x, par in _walk(body):
                if x.kind == K.BINARY_OPERATOR and [t.spelling for t in x.get_tokens()][len(list(_kids(x)[0].get_tokens())):][:1] in (["="], ["+="], ["-="]):
                    l = _strip(_kids(x)[0])
                    if l.kind == K.CALL_EXPR and l.spelling == "operator[]" and any(
                            y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == q.hash for y, _ in _walk(l)):
                        ro = False
            if not ro: continue
            if any(d.kind == K.FUNCTION_DECL and not d.is_definition() and d.spelling == f.spelling and _mine(d, path)
                   for d, _ in _walk(tu.cursor)):
                # prototypes ahead: change them alike
                for d, _ in _walk(tu.cursor):
                    if d.kind == K.FUNCTION_DECL and not d.is_definition() and d.spelling == f.spelling and _mine(d, path):
                        ps = list(d.get_arguments())
                        i = [p.spelling for p in f.get_arguments()].index(q.spelling)
                        if i < len(ps):
                            edits.append((ps[i].extent.start.offset, ps[i].location.offset if ps[i].spelling else ps[i].extent.end.offset,
                                          f"const {q.type.spelling}& "))
            edits.append((q.extent.start.offset, q.location.offset, f"const {q.type.spelling}& "))
    if edits:
        _apply(path, src, sorted(set(edits)))
        return len(edits) + vec_returns(path, flags)
    # functions to convert
    conv = {}
    for f in fns:
        if f.spelling in ("main", ROOT) or _vec_elem(f.result_type) is None or f.kind != K.FUNCTION_DECL: continue
        if len(byname.get(f.spelling, [])) != 1: continue
        conv[f.canonical.hash] = f
    if not conv: return 0
    # every return: a local vector declared `std::vector<T> v;` (one per function) or a call of a converted function
    plan = {}
    for h, f in list(conv.items()):
        body = _body(f)
        if body is None: del conv[h]; continue
        local = None; ok = True; rets = []
        for x, _ in _walk(body):
            if (x.kind != K.RETURN_STMT or _in_lambda(x)): continue
            ks = _kids(x)
            if not ks: ok = False; break
            e = _strip(ks[0])
            # `return v;` reads v through the vector's (implicit) move or copy constructor
            while e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(_kids(e)) == 1:
                e = _strip(_kids(e)[0])
            if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.kind == K.VAR_DECL and \
                    e.referenced.semantic_parent is not None and e.referenced.semantic_parent.hash == f.hash:
                if local is not None and local.hash != e.referenced.hash: ok = False; break
                local = e.referenced; rets.append((x, "local", e))
            elif e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.canonical.hash in conv:
                rets.append((x, "call", e))
            else:
                ok = False; break
        if ok and local is not None:
            init = [k for k in _kids(local) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if any(k.kind != K.CALL_EXPR or _kids(k) for k in init): ok = False
        if not ok: del conv[h]; continue
        plan[h] = (f, local, rets)
    # drop functions whose returns call a dropped one, to a fixpoint
    changed = True
    while changed:
        changed = False
        for h, (f, local, rets) in list(plan.items()):
            if any(k == "call" and e.referenced.canonical.hash not in plan for _, k, e in rets):
                del plan[h]; changed = True
    if not plan: return 0
    # call sites
    sites = []
    for c, _ in _walk(tu.cursor):
        if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in plan and _mine(c, path):
            sites.append(c)
    parent = {}
    for x, p in _walk(tu.cursor): parent[x.hash] = p
    ret_calls = {e.hash for (f, l, rets) in plan.values() for (_, k, e) in rets if k == "call"}
    def fail_for(caller):
        if caller is None: return None
        r = _return_for(caller)
        return r
    for c in sites:
        if c.hash in ret_calls: continue
        if fail_for(_enclosing_fn(fns, c)) is None: return 0
    edits = []
    for h, (f, local, rets) in plan.items():
        et = _vec_elem(f.result_type).spelling
        out = "topstack_out"
        # the result type and the new parameter, here and on any declaration ahead
        for d, _ in _walk(tu.cursor):
            if d.kind == K.FUNCTION_DECL and d.spelling == f.spelling and _mine(d, path):
                toks = list(d.get_tokens())
                nm = next(t for t in toks if t.spelling == f.spelling)
                edits.append((d.extent.start.offset, nm.extent.start.offset, "void "))
                rp = next(t for t in toks if t.spelling == ")" and t.extent.start.offset > nm.extent.start.offset)
                has = bool(list(d.get_arguments()))
                edits.append((rp.extent.start.offset, rp.extent.start.offset,
                              (", " if has else "") + f"std::vector<{et}>& {out}"))
        for x, k, e in rets:
            if k == "local":
                edits.append((x.extent.start.offset, _semi_end(src, x.extent.end.offset), "return;"))
            else:
                # `return g(a);` -> `g(a, out); return;`
                p = e.extent.end.offset - 1
                call = src[e.extent.start.offset:p].decode() + (", " if list(e.get_arguments()) else "") + out + ")"
                ind = _indent_at(src, x.extent.start.offset)
                edits.append((x.extent.start.offset, _semi_end(src, x.extent.end.offset),
                              f"{call};\n{ind}return;"))
        if local is not None:
            ds = parent.get(local.hash)
            edits.append((ds.extent.start.offset, _semi_end(src, ds.extent.end.offset), ""))
            for x, _ in _walk(f):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == local.hash:
                    if any(x.hash == e.hash for _, kk, e in rets if kk == "local"): continue
                    edits.append((x.extent.start.offset, x.extent.end.offset, out))
    for c in sites:
        if c.hash in ret_calls: continue
        et = _vec_elem(c.type).spelling
        st, blk = _enclosing_stmt(c, parent)
        if st is None: return 0
        ind = _indent_at(src, st.extent.start.offset)
        p = c.extent.end.offset - 1
        sep = ", " if list(c.get_arguments()) else ""
        # `std::vector<T> x = f(a);`
        def unwrap(k):
            k = _strip(k)
            while k.kind == K.CALL_EXPR and k.referenced is not None and k.referenced.kind == K.CONSTRUCTOR and len(_kids(k)) == 1:
                k = _strip(_kids(k)[0])
            return k
        if st.kind == K.DECL_STMT and len(_kids(st)) == 1 and _kids(st)[0].kind == K.VAR_DECL and \
                [k for k in _kids(_kids(st)[0]) if unwrap(k).hash == c.hash]:
            v = _kids(st)[0]
            edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset),
                          f"std::vector<{et}> {v.spelling};\n{ind}{src[c.extent.start.offset:p].decode()}{sep}{v.spelling});"))
            continue
        t = _tmp("v")
        edits.append((st.extent.start.offset, st.extent.start.offset,
                      f"std::vector<{et}> {t};\n{ind}{src[c.extent.start.offset:p].decode()}{sep}{t});\n{ind}"))
        edits.append((c.extent.start.offset, c.extent.end.offset, t))
    edits = sorted(set(edits))
    for a, b in zip(edits, edits[1:]):
        if a[1] > b[0] and not (a[0] == a[1] == b[0]): return 0          # overlapping: leave the file
    _apply(path, src, edits)
    return len(plan)


PASSES.insert(PASSES.index(("vector_bufs", vector_bufs)), ("vec_returns", vec_returns))


# ---------------------------------------------------------------- single_return
def single_return(path, flags):
    """A value function (a number or pointer result) shaped `if (c) return a; ...; return b;`, with
    no other return, becomes `R r = 0; if (c) { r = a; } else { ...; r = b; } return r;`: one
    return at the end, so inline_value can copy it into a caller that calls it once."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    for f in _fns(tu, path):
        if f.spelling in ("main", ROOT): continue
        rt = f.result_type.get_canonical()
        if rt.kind not in _SCALARS + (cl.TypeKind.POINTER,): continue
        body = _body(f)
        if body is None: continue
        st = _kids(body)
        if len(st) < 3 or st[0].kind != K.IF_STMT or len(_kids(st[0])) != 2 or st[-1].kind != K.RETURN_STMT: continue
        then = _kids(st[0])[1]
        seq = _kids(then) if then.kind == K.COMPOUND_STMT else [then]
        if len(seq) != 1 or seq[0].kind != K.RETURN_STMT or not _kids(seq[0]): continue
        if any((x.kind == K.RETURN_STMT and not _in_lambda(x)) for s_ in st[1:-1] for x, _ in _walk(s_)): continue
        if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash
               for x, _ in _walk(body)): continue
        ind = _indent_at(src, st[0].extent.start.offset)
        zero = "nullptr" if rt.kind == cl.TypeKind.POINTER else ("false" if rt.kind == cl.TypeKind.BOOL else "0")
        rty = f.result_type.spelling
        cond = _txt(src, _kids(st[0])[0])
        a = _txt(src, _kids(seq[0])[0])
        b = _txt(src, _kids(st[-1])[0])
        r0 = st[1].extent.start.offset
        ls = src.rfind(b"\n", 0, r0) + 1
        mid_end = src.rfind(b"\n", 0, st[-1].extent.start.offset)
        mid = src[ls:mid_end].decode() if mid_end > ls else ""
        mid = "\n".join(("    " + l if l.strip() else l) for l in mid.splitlines())
        new = (f"{rty} topstack_ret = {zero};\n{ind}if ({cond}) {{\n{ind}    topstack_ret = {a};\n{ind}}} else {{\n"
               f"{mid}\n{ind}    topstack_ret = {b};\n{ind}}}\n{ind}return topstack_ret;")
        _apply(path, src, [(st[0].extent.start.offset, _semi_end(src, st[-1].extent.end.offset), new)])
        return 1 + single_return(path, flags)
    return 0


# ---------------------------------------------------------------- ptr_arrays
def ptr_arrays(path, flags):
    """`T** a = new T*[n];` (an array of node pointers, T a struct of the file) in a void or bool
    function, used as `a[i]` and freed with `delete[] a;`, becomes a GrowBuf of
    `topstack_T_ref { T* p = nullptr; }` filled with n null pointers (`a[i]` -> `a[i].p`); the
    delete goes, as the GrowBuf frees itself."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    for f in _bodies(tu, path):
        ret = _return_for(f)
        if ret is None: continue
        for v, par in _walk(f):
            if v.kind != K.VAR_DECL or par is None or par.kind != K.DECL_STMT or len(_kids(par)) != 1: continue
            t = v.type.get_canonical()
            if t.kind != cl.TypeKind.POINTER or t.get_pointee().kind != cl.TypeKind.POINTER: continue
            rec = t.get_pointee().get_pointee().get_canonical().get_declaration()
            if rec is None or not _mine(rec, path): continue
            m = re.fullmatch(r".*=\s*new\s+[\w:]+\s*\*\s*\[(.+)\]\s*", _txt(src, v), re.S)
            if not m: continue
            n = m.group(1).strip()
            edits = []; ok = True
            for x, p in _walk(f):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
                p1 = p
                while p1 is not None and p1.kind == K.UNEXPOSED_EXPR:
                    p1 = next((q for q, pp in _walk(f) if any(k.hash == p1.hash for k in _kids(q))), None)
                if p1 is not None and p1.kind == K.ARRAY_SUBSCRIPT_EXPR:
                    edits.append((p1.extent.end.offset, p1.extent.end.offset, ".p")); continue
                if p1 is not None and p1.kind == K.CXX_DELETE_EXPR:
                    edits.append((p1.extent.start.offset, _semi_end(src, p1.extent.end.offset), "")); continue
                ok = False; break
            if not ok: continue
            wrap = f"topstack_{rec.spelling}_ref"
            ind = _indent_at(src, par.extent.start.offset)
            k = _tmp("i")
            edits.append((par.extent.start.offset, _semi_end(src, par.extent.end.offset),
                          f"topstack::GrowBuf<{wrap}> {v.spelling};\n{ind}for (int {k} = 0; {k} < {n}; {k}++) {{\n"
                          f"{ind}    if (!{v.spelling}.push({wrap}{{nullptr}})) {ret}\n{ind}}}"))
            if f"struct {wrap}".encode() not in src:
                rd = rec.get_definition() or rec
                e = _semi_end(src, rd.extent.end.offset)
                edits.append((e, e, f"\nstruct {wrap} {{\n    {rec.spelling}* p = nullptr;\n}};"))
            if b"topstack/grow_buf.hpp" not in src: edits.append((0, 0, "#include <topstack/grow_buf.hpp>\n"))
            _apply(path, src, edits)
            return 1 + ptr_arrays(path, flags)
    return 0


PASSES.insert(PASSES.index(("inline_value", inline_value)), ("single_return", single_return))
PASSES.insert(PASSES.index(("ptr_bufs", ptr_bufs)) + 1, ("ptr_arrays", ptr_arrays))


# ---------------------------------------------------------------- null_casts
def null_casts(path, flags):
    """`(T*)NULL`, `(T*)0` and `static_cast<T*>(NULL)` become `nullptr` where the pointer type
    comes from the context anyway (an argument, an assignment, a declared pointer)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, par in _walk(tu.cursor):
        if c.kind not in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR) or not _mine(c, path): continue
        if c.type.get_canonical().kind != cl.TypeKind.POINTER: continue
        inner = _strip(_kids(c)[-1]) if _kids(c) else None
        if inner is None: continue
        it = _txt(src, inner).strip()
        if it not in ("NULL", "0", "nullptr") and inner.kind not in (K.GNU_NULL_EXPR, K.CXX_NULL_PTR_LITERAL_EXPR): continue
        if par is not None and par.kind == K.VAR_DECL and "auto" in [t.spelling for t in par.get_tokens()][:2]: continue
        edits.append((c.extent.start.offset, c.extent.end.offset, "nullptr"))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- lib_calls
_LIBCALLS = {"random", "rand", "abs", "getchar", "atoi"}        # results that fit an int


def lib_calls(path, flags):
    """A call of a C library function (`random()`, `rand()`, `abs(x)`, `atoi(s)`) inside an if's
    test or a statement becomes a local set right before it (`long r = random();`), a statement of
    ordinary code of its own. Not from the right of &&, || or ?:, and not out of a loop's test."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.IF_STMT, K.SWITCH_STMT):
                scan = _kids(st)[0]
            elif st.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT):
                continue
            else:
                scan = st
                if _has_block(st): continue
            parent = {}
            for x, p in _walk(scan): parent[x.hash] = p
            hits = []
            for x, _ in _walk(scan):
                if x.kind != K.CALL_EXPR or x.spelling not in _LIBCALLS or x.referenced is None or _mine(x.referenced, path): continue
                # std::abs of a double is a double: an int local would change it
                if x.type.get_canonical().kind != cl.TypeKind.INT and x.spelling != "random": continue
                p = parent.get(x.hash)
                while p is not None and p.kind == K.UNEXPOSED_EXPR: p = parent.get(p.hash)
                if p is not None and p.kind == K.VAR_DECL and p.hash == (_kids(st)[0].hash if st.kind == K.DECL_STMT and len(_kids(st)) == 1 else None):
                    continue                                     # already `T x = random();`
                if _conditional_part(x, scan, parent): continue
                if any(h.extent.start.offset <= x.extent.start.offset < h.extent.end.offset for h in hits): continue
                hits.append(x)
            if not hits: continue
            ind = _indent_at(src, st.extent.start.offset)
            pre = []
            for h in sorted(hits, key=lambda h: h.extent.start.offset):
                n = _tmp("l")
                # the local is the checked code's; the library call that sets it is ordinary code
                pre.append(f"int {n} = 0;\n{ind}{n} = static_cast<int>({_txt(src, h)});")
                edits.append((h.extent.start.offset, h.extent.end.offset, n))
            if len(hits) == 1 and scan is st and _strip(st).hash == hits[0].hash:       # V78: `getchar();` whose result nobody reads
                edits[-1] = (st.extent.start.offset, _semi_end(src, st.extent.end.offset), ("\n" + ind).join(pre)); continue
            edits.append((st.extent.start.offset, st.extent.start.offset, ("\n" + ind).join(pre) + "\n" + ind))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- for_and / post_inc
def for_and(path, flags):
    """`for (init; A && B; inc) body` becomes `for (init; A; inc) { if (!(B)) break; body }`: the
    same tests in the same order each time round (a continue still runs inc, then A, then B)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, par in _walk(tu.cursor):
        if c.kind != K.FOR_STMT or not _mine(c, path): continue
        ks = _kids(c)
        if len(ks) != 4 or ks[3].kind != K.COMPOUND_STMT: continue
        cond = _strip(ks[1])
        if cond.kind != K.BINARY_OPERATOR: continue
        ck = _kids(cond)
        op = [t.spelling for t in cond.get_tokens()][len(list(ck[0].get_tokens())):][:1]
        if op != ["&&"]: continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        a, b = _txt(src, ck[0]), _txt(src, ck[1])
        edits.append((cond.extent.start.offset, cond.extent.end.offset, a))
        o = ks[3].extent.start.offset + 1
        edits.append((o, o, f" if (!({b})) break;"))
    if edits: _apply(path, src, edits)
    return len(edits) // 2


def post_inc(path, flags):
    """`x = a[i++]...;` (an index counted up inside a statement) becomes `x = a[i]...; i = i + 1;`
    when i is used nowhere else in that statement."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT, K.RETURN_STMT):
                continue
            if _has_block(st): continue
            incs = [x for x, _ in _walk(st) if x.kind == K.UNARY_OPERATOR and
                    [t.spelling for t in x.get_tokens()][-1:] == ["++"] and _strip(_kids(x)[0]).kind == K.DECL_REF_EXPR]
            if not incs or _strip(st).hash == incs[0].hash: continue
            par = {}
            for x, q in _walk(st): par[x.hash] = q
            vs = [_strip(_kids(u)[0]) for u in incs]           # V85: several, `a[k++] = b[i++];`; and none that runs only sometimes
            if any(_conditional_part(u, st, par) for u in incs): continue
            if any(v.referenced is None or sum(1 for x, _ in _walk(st) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.referenced.hash) != 1 for v in vs): continue
            ind = _indent_at(src, st.extent.start.offset)
            e = _semi_end(src, st.extent.end.offset)
            for u, v in zip(incs, vs): edits.append((u.extent.start.offset, u.extent.end.offset, v.spelling))
            edits.append((e, e, "".join(f"\n{ind}{v.spelling} = {v.spelling} + 1;" for v in vs)))
    if edits: _apply(path, src, edits)
    return len(edits) // 2


PASSES.insert(PASSES.index(("brace_ifs", brace_ifs)) + 1, ("null_casts", null_casts))
PASSES.insert(PASSES.index(("null_casts", null_casts)) + 1, ("for_and", for_and))
PASSES.insert(PASSES.index(("call_args", call_args)), ("lib_calls", lib_calls))
PASSES.insert(PASSES.index(("lib_calls", lib_calls)) + 1, ("post_inc", post_inc))


# ---------------------------------------------------------------- ref_access
def ref_access(path, flags):
    """`a[i].p` of a GrowBuf of node-pointer holders (as ptr_bufs and ptr_arrays leave them),
    with i a name or a number, is read into a pointer local first: `T* t = a[i].p;`. (V75: no index
    test is added; the checker proves the index or reports the line.)"""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    pat = re.compile(r"(?<![\w.>])((?:\w+(?:\.|->))*\w+)\s*\[\s*(\w+(?:\.\w+)*(?:\s*[-+]\s*\d+)?)\s*\]\s*\.\s*p\b")
    for blk, stmts in _stmt_lists(tu, path):
        for st in stmts:
            if st.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.COMPOUND_STMT, K.DO_STMT, K.SWITCH_STMT): continue
            if st.kind == K.IF_STMT:
                head = _kids(st)[0]; h0, h1 = head.extent.start.offset, head.extent.end.offset
            else:
                if _has_block(st): continue
                h0, h1 = st.extent.start.offset, _semi_end(src, st.extent.end.offset)
            text = src[h0:h1].decode()
            hits = [m for m in pat.finditer(text) if f"topstack::GrowBuf<topstack_" in "".join(
                d for d in [_decl_type_text(tu, path, m.group(1), st)] if d)]
            if not hits: continue
            ind = _indent_at(src, st.extent.start.offset)
            stx = text.strip()
            # a write `a[i].p = x;` as the whole statement
            mw = pat.match(stx) if st.kind != K.IF_STMT else None
            if mw and re.match(r"\s*=[^=]", stx[mw.end():]):
                if len(hits) == 1: continue               # V75: a store; no index test is added
                h0 += len(text[:text.index(stx)].encode()) + len(stx[:mw.end()].encode()); text = src[h0:h1].decode()       # what is stored is read first
                hits = [m for m in pat.finditer(text)]
            pre = []; new = text; seen = {}
            for m in hits:
                key = (m.group(1), m.group(2))
                if key not in seen:
                    t = _tmp("q")
                    ty = _ref_target(src, m.group(1), tu, path, st)
                    if ty is None: pre = None; break
                    seen[key] = t
                    pre.append(f"{ty}* {t} = {m.group(0)};")
            if pre is None: continue
            new = pat.sub(lambda m: seen[(m.group(1), m.group(2))], text)
            edits.append((h0, h1, new))
            edits.append((st.extent.start.offset, st.extent.start.offset, ("\n" + ind).join(pre) + "\n" + ind))
    if edits:
        edits = sorted(set(edits))
        for x, y in zip(edits, edits[1:]):
            if x[1] > y[0] and not (x[0] == x[1] == y[0]): return 0
        _apply(path, src, edits)
    return len(edits)


def _decl_type_text(tu, path, name, near):
    """The written type of the variable `name` declared in the function holding `near`."""
    for f, _ in _walk(tu.cursor):
        if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and f.is_definition() and _mine(f, path) and \
                f.extent.start.offset <= near.extent.start.offset < f.extent.end.offset:
            for v, _ in _walk(f):
                if v.kind in (K.VAR_DECL, K.PARM_DECL) and v.spelling == name:
                    return v.type.spelling
    last = re.split(r"\.|->", name)[-1]                    # V75: a field, or a buffer at file scope
    ts = {v.type.spelling for v, p in _walk(tu.cursor) if v.spelling == last and _mine(v, path) and (v.kind == K.FIELD_DECL or v.kind == K.VAR_DECL and last == name and p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE))}
    return ts.pop() if len(ts) == 1 else None


def _ref_target(src, name, tu, path, near):
    t = _decl_type_text(tu, path, name, near)
    m = re.search(r"topstack_(\w+)_ref", t or "")
    return m.group(1) if m else None


PASSES.insert(PASSES.index(("ptr_arrays", ptr_arrays)) + 1, ("ref_access", ref_access))

# post_inc early, so the passes that read `a[i]` see a plain index
PASSES = [p for p in PASSES if p[0] != "post_inc"]
PASSES.insert(PASSES.index(("for_and", for_and)) + 1, ("post_inc", post_inc))


# ---------------------------------------------------------------- comment_splices
def comment_splices(path, flags):
    """A backslash at the end of a line inside a comment (ASCII-art trees: `/   \\`) is a line
    splice, which the verifier refuses anywhere in the file. In a /* */ comment it becomes `\\.`;
    in a // comment, whose splice carries the comment onto the next line, that line gets its own
    `//` instead. The program's code is unchanged."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for t in tu.get_tokens(extent=tu.cursor.extent):
        if t.kind != cl.TokenKind.COMMENT or t.location.file is None or Path(t.location.file.name).resolve() != path.resolve():
            continue
        a, b = t.extent.start.offset, t.extent.end.offset
        txt = src[a:b]
        if txt.startswith(b"/*"):
            new = re.sub(rb"\\([ \t]*)\n", rb"\\.\1\n", txt)
        else:
            new = re.sub(rb"\\[ \t]*\n", b"\n// ", txt)
        if new != txt: edits.append((a, b, new.decode("latin-1").encode("latin-1").decode("utf-8", "replace")))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("doc_comments", doc_comments)), ("comment_splices", comment_splices))


# ---------------------------------------------------------------- string_bufs
def _is_str(t):
    """Is t std::string (or a reference to one)?"""
    t = t.get_pointee() if t.kind == cl.TypeKind.LVALUEREFERENCE else t
    s = re.sub(r"^const ", "", t.get_canonical().spelling)
    return bool(re.match(r"std::(__cxx11::)?basic_string<char[,>]", s))


def _char_lits(tok):
    """The characters of a plain string literal token as C char literals, else None."""
    if not (tok.startswith('"') and tok.endswith('"')) or len(tok) < 2: return None
    body, out, i = tok[1:-1], [], 0
    while i < len(body):
        ch = body[i]
        if ch == "\\":
            if i + 1 >= len(body) or body[i + 1] not in "ntr0\\\"'": return None
            e = body[i + 1]
            out.append("'\"'" if e == '"' else f"'\\{e}'"); i += 2; continue
        if ch == "'": out.append("'\\''")
        elif 32 <= ord(ch) < 127: out.append(f"'{ch}'")
        else: return None
        i += 1
    return out


def _str_arg(a):
    """An argument with its conversions to std::string taken off: a literal or a variable."""
    a = _strip(a)
    while a.kind in (K.CALL_EXPR, K.UNEXPOSED_EXPR) and (a.spelling in ("basic_string", "") or a.kind == K.UNEXPOSED_EXPR) and _kids(a):
        a = _strip(_kids(a)[0])
    return a


def _chain_head(stmt):
    toks = [t.spelling for t in stmt.get_tokens()][:3]
    for h in (["std", "::", "cout"], ["std", "::", "cerr"]):
        if toks[:3] == h: return "".join(h)
    if toks[:1] in (["cout"], ["cerr"]): return toks[0]
    return None


def string_bufs(path, flags):
    """`std::string` locals and parameters used as a sequence of chars become
    `topstack::GrowBuf<char>`. A local starts empty or from a string literal (pushed a char at a
    time); the uses kept are s[i], s.size(), s.length() (as size), s.empty() (as size() == 0),
    s.push_back(c) and s += c or s += "lit" (pushes, stopping where std::string would have
    thrown on running out of memory), s.pop_back() (a truncate), s.clear(), a range for, and
    printing with cout (a loop over the chars). A parameter (by value, by reference or by const
    reference) changes when every caller passes such a string or a literal; a literal is built
    into a buffer of its own just before the statement that passes it. A by-value parameter
    changes only when the function does not change it (a reference would then change the
    caller's)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _fns(tu, path)
    parents = {}
    for f in fns:
        for x, par in _walk(f):
            for k in _kids(x): parents[k.hash] = x
    def up(c):
        p = parents.get(c.hash)
        while p is not None and p.kind == K.UNEXPOSED_EXPR: p = parents.get(p.hash)
        return p
    cands = {}
    for f in fns:
        can = _return_for(f) is not None
        for x, par in _walk(f):
            if x.kind == K.VAR_DECL and x.spelling.startswith("topstack_std"): continue                   # V97: made for one use of the library
            if x.kind == K.VAR_DECL and _is_str(x.type) and x.type.kind != cl.TypeKind.LVALUEREFERENCE and can:
                lit = [y for y, _ in _walk(x) if y.kind == K.STRING_LITERAL]
                other = [y for y, _ in _walk(x) if y.kind in (K.DECL_REF_EXPR, K.CALL_EXPR) and y.spelling not in ("basic_string", "")]
                if len(lit) > 1 or (lit and _char_lits(_txt(src, lit[0])) is None): continue
                if any(y.kind == K.DECL_REF_EXPR for y, _ in _walk(x)): continue
                cands[x.hash] = (x, f, lit[0] if lit else None)
            elif x.kind == K.PARM_DECL and _is_str(x.type):
                cands[x.hash] = (x, f, None)
    if not cands: return 0
    calls = {}
    for f in fns:
        for x, par in _walk(f):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD):
                calls.setdefault((x.referenced.get_definition() or x.referenced).hash, []).append((x, f))
    def char_typed(e):
        return _strip(e).type.get_canonical().kind in (cl.TypeKind.CHAR_S, cl.TypeKind.SCHAR, cl.TypeKind.UCHAR)
    uses, modified, passed = {}, set(), {}
    changed = True
    while changed:
        changed = False
        for h, (d, f, _) in list(cands.items()):
            can = _return_for(f) is not None
            ok, us = True, []
            for x, par in _walk(f):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != h: continue
                p1 = up(x)
                while p1 is not None and p1.kind == K.CALL_EXPR and p1.spelling == "basic_string": p1 = up(p1)   # a copy
                p2 = up(p1) if p1 is not None else None
                stmt_ok = lambda c: c is not None and parents.get(c.hash) is not None and parents[c.hash].kind == K.COMPOUND_STMT
                if p1 is None: ok = False; break
                if p1.kind == K.CALL_EXPR and p1.spelling == "operator<<":                                # V97: std::setw pads a text, not its letters one by one
                    top = p1
                    while up(top) is not None and up(top).kind == K.CALL_EXPR and up(top).spelling == "operator<<": top = up(top)
                    if re.search(r"\bsetw\s*\(", _txt(src, top)): ok = False; break
                if p1.kind == K.CALL_EXPR and p1.spelling == "operator[]":
                    w = p2 is not None and (p2.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or
                                             p2.kind == K.BINARY_OPERATOR and _kids(p2) and _strip(_kids(p2)[0]).hash == p1.hash
                                             and "=" in [t.spelling for t in p2.get_tokens()][len(list(p1.get_tokens())):][:1] or
                                             p2.kind == K.UNARY_OPERATOR)
                    if w: modified.add(h)
                    us.append(("index", x, p1)); continue
                if p1.kind == K.MEMBER_REF_EXPR and p1.spelling in ("size", "length", "empty") and p2 is not None and p2.kind == K.CALL_EXPR:
                    us.append((p1.spelling, x, p2)); continue
                if p1.kind == K.MEMBER_REF_EXPR and p1.spelling in ("push_back", "pop_back", "clear") and p2 is not None \
                        and p2.kind == K.CALL_EXPR and stmt_ok(p2) and (can or p1.spelling != "push_back"):
                    if p1.spelling == "push_back" and not char_typed(list(p2.get_arguments())[0]): ok = False; break
                    modified.add(h); us.append((p1.spelling, x, p2)); continue
                if p1.kind == K.CALL_EXPR and p1.spelling == "operator+=" and can and stmt_ok(p1):
                    a = list(p1.get_arguments())
                    if len(a) == 2 and _strip(a[0]).hash == x.hash:
                        r = _strip(a[1])
                        if char_typed(r) or (r.kind == K.STRING_LITERAL and _char_lits(_txt(src, r)) is not None):
                            modified.add(h); us.append(("append", x, p1)); continue
                    ok = False; break
                if p1.kind == K.CXX_FOR_RANGE_STMT:
                    us.append(("range", x, p1)); continue
                if p1.kind == K.CALL_EXPR and p1.spelling == "operator<<":
                    st = p1
                    while parents.get(st.hash) is not None and parents[st.hash].kind in (K.CALL_EXPR, K.UNEXPOSED_EXPR) \
                            and parents[st.hash].spelling in ("operator<<", ""):
                        st = parents[st.hash]
                    hd, ops = _chain_operands(st)
                    if hd and _chain_head(st) and any(_strip(o).hash == x.hash for o in ops) and stmt_ok(st):
                        us.append(("print", x, st)); continue
                    ok = False; break
                if p1.kind == K.CALL_EXPR and p1.referenced is not None and p1.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD):
                    args = [_str_arg(a).hash for a in p1.get_arguments()]
                    tgt = p1.referenced.get_definition() or p1.referenced
                    ps = [k for k in _kids(tgt) if k.kind == K.PARM_DECL]
                    if x.hash in args and args.index(x.hash) < len(ps) and ps[args.index(x.hash)].hash in cands:
                        passed.setdefault(h, set()).add(ps[args.index(x.hash)].hash); continue
                ok = False; break
            if ok and d.kind == K.PARM_DECL:
                if d.type.kind != cl.TypeKind.LVALUEREFERENCE and h in modified: ok = False
                cs = calls.get(f.hash, [])
                if not cs: ok = False
                ps = [k for k in _kids(f) if k.kind == K.PARM_DECL]
                i = next(i for i, q in enumerate(ps) if q.hash == h)
                for c, cf in cs:
                    a = list(c.get_arguments())
                    if i >= len(a): ok = False; break
                    a = _str_arg(a[i])
                    if a.kind == K.DECL_REF_EXPR and a.referenced is not None and a.referenced.hash in cands: continue
                    if a.kind == K.STRING_LITERAL and _char_lits(_txt(src, a)) is not None and _return_for(cf) is not None \
                            and _enclosing_stmt(c, parents)[0] is not None:
                        continue
                    ok = False; break
            if ok:
                for q in passed.get(h, ()):
                    if q not in cands: ok = False
            if not ok:
                del cands[h]; changed = True
            else:
                uses[h] = us
    if not cands: return 0
    edits, n = [], [0]
    def ret_of(f):
        r = _return_for(f)
        return r
    def pushes(name, chars, ret):
        return " ".join(f"if (!{name}.push({c})) {ret}" for c in chars)
    built = set()
    for h, (d, f, lit) in cands.items():
        ref = "&" if d.kind == K.PARM_DECL else ""
        if d.kind == K.PARM_DECL:
            edits.append((d.extent.start.offset, d.location.offset, f"topstack::GrowBuf<char>{ref} "))
            i = [q.hash for q in f.get_arguments()].index(d.hash)
            for pd, _ in _walk(tu.cursor):
                if pd.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and not pd.is_definition() and pd.spelling == f.spelling and _mine(pd, path):
                    pps = list(pd.get_arguments())
                    if i < len(pps):
                        q = pps[i]
                        edits.append((q.extent.start.offset, q.location.offset if q.spelling else q.extent.end.offset,
                                      "topstack::GrowBuf<char>& "))
            # literals passed to it: a buffer of their own, just before the statement
            for c, cf in calls.get(f.hash, []):
                a = _str_arg(list(c.get_arguments())[i])
                if a.kind != K.STRING_LITERAL or a.hash in built: continue
                built.add(a.hash)
                st, _ = _enclosing_stmt(c, parents)
                nm = f"topstack_s{n[0]}"; n[0] += 1
                ind = _indent_at(src, st.extent.start.offset)
                edits.append((st.extent.start.offset, st.extent.start.offset,
                              f"topstack::GrowBuf<char> {nm};\n{ind}{pushes(nm, _char_lits(_txt(src, a)), ret_of(cf))}\n{ind}"))
                arg = list(c.get_arguments())[i]
                edits.append((arg.extent.start.offset, arg.extent.end.offset, nm))
        else:
            end = _semi_end(src, d.extent.end.offset)
            ind = _indent_at(src, d.extent.start.offset)
            stmt = parents.get(d.hash)
            s0 = stmt.extent.start.offset if stmt is not None and stmt.kind == K.DECL_STMT else d.extent.start.offset
            tail = f"\n{ind}{pushes(d.spelling, _char_lits(_txt(src, lit)), ret_of(f))}" if lit is not None and _char_lits(_txt(src, lit)) else ""
            edits.append((s0, end, f"topstack::GrowBuf<char> {d.spelling};{tail}"))
        ret = ret_of(f)
        for kind, x, p in uses.get(h, []):
            nm = x.spelling
            if kind == "length":
                mr = up(x)
                edits.append((mr.location.offset, mr.location.offset + len("length"), "size"))
            elif kind == "empty":
                edits.append((p.extent.start.offset, p.extent.end.offset, f"({nm}.size() == 0)"))
            elif kind == "push_back":
                arg = list(p.get_arguments())[0]
                edits.append((p.extent.start.offset, _semi_end(src, p.extent.end.offset), f"if (!{nm}.push({_txt(src, arg)})) {ret}"))
            elif kind == "pop_back":
                edits.append((p.extent.start.offset, _semi_end(src, p.extent.end.offset), f"{nm}.truncate({nm}.size() - 1);"))
            elif kind == "append":
                r = _strip(list(p.get_arguments())[1])
                chars = _char_lits(_txt(src, r)) if r.kind == K.STRING_LITERAL else [_txt(src, r)]
                edits.append((p.extent.start.offset, _semi_end(src, p.extent.end.offset), pushes(nm, chars, ret)))
            elif kind == "print":
                hd, ops = _chain_operands(p)
                head = _chain_head(p); ind = _indent_at(src, p.extent.start.offset)
                parts, seg = [], []
                for o in ops:
                    so = _strip(o)
                    if so.kind == K.DECL_REF_EXPR and so.referenced is not None and so.referenced.hash in cands:
                        if seg: parts.append(f"{head} << {' << '.join(seg)};"); seg = []
                        k = n[0]; n[0] += 1
                        parts.append(f"int topstack_n{k} = static_cast<int>({so.spelling}.size());\n{ind}"
                                     f"for (int topstack_k{k} = 0; topstack_k{k} < topstack_n{k}; ++topstack_k{k}) {{\n{ind}    "
                                     f"char topstack_c{k} = {so.spelling}[topstack_k{k}];\n{ind}    {head} << topstack_c{k};\n{ind}}}")
                    else:
                        seg.append(_txt(src, o))
                if seg: parts.append(f"{head} << {' << '.join(seg)};")
                if p.hash not in built:
                    built.add(p.hash)
                    edits.append((p.extent.start.offset, _semi_end(src, p.extent.end.offset), f"\n{ind}".join(parts)))
    if edits:
        if b"topstack/grow_buf.hpp" not in src: edits.append((0, 0, "#include <topstack/grow_buf.hpp>\n"))
        # one edit per place (a print with two strings is one edit)
        seen, uniq = set(), []
        for e in edits:
            if e in seen: continue
            seen.add(e); uniq.append(e)
        _apply(path, src, uniq)
    return len(cands)


PASSES.insert(PASSES.index(("vector_bufs", vector_bufs)) + 1, ("string_bufs", string_bufs))


# ---------------------------------------------------------------- down_loops
def down_loops(path, flags):
    """`for (int i = a; i >= b; i--) body` (or `i > b`, `--i`, `i -= 1`; and a loop that counts up
    with any test but `i < n`, such as `i <= n`) becomes
    `int i = a; while (i >= b) { body i = i - 1; }` (the counter renamed when the function
    declares its name elsewhere too): the checked for loop counts up. Not when the
    body has a `continue` of this loop (it would skip the decrement)."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    fns = _bodies(tu, path)
    for c, par in _walk(tu.cursor):
        if c.kind != K.FOR_STMT or not _mine(c, path) or par is None or par.kind != K.COMPOUND_STMT: continue
        if any(e[0] <= c.extent.start.offset < e[1] for e in edits): continue
        t = _txt(src, c)
        m = re.match(r"for\s*\(\s*(int\s+(\w+)\s*=[^;{}]*);([^;{}]+);\s*(?:--\s*(\w+)|(\w+)\s*--|(\w+)\s*-=\s*1|\+\+\s*(\w+)|(\w+)\s*\+\+|(\w+)\s*\+=\s*1)\s*\)\s*", t, re.S)
        if not m: continue
        v = m.group(2)
        down = bool(m.group(4) or m.group(5) or m.group(6))
        if (m.group(4) or m.group(5) or m.group(6) or m.group(7) or m.group(8) or m.group(9)) != v: continue
        if not re.search(rf"\b{v}\b", m.group(3)): continue
        if not down and re.match(rf"\s*{v}\s*<(?!=)", m.group(3)): continue      # the checked loop's own form
        body = _kids(c)[-1]
        conts = []
        def find(n):
            for k in _kids(n):
                if k.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT): continue
                if k.kind == K.CONTINUE_STMT: conts.append(k)
                find(k)
        find(body)
        if conts or body.kind == K.CONTINUE_STMT: continue
        # the counter keeps its name unless another declaration in the function has it
        fn = next((f for f in fns if f.extent.start.offset <= c.extent.start.offset < f.extent.end.offset), None)
        if fn is None: continue
        decl = next((k for k in _walk(c) if k[0].kind == K.VAR_DECL and k[0].spelling == v), (None,))[0]
        if decl is None: continue
        others = [k for k, _ in _walk(fn) if k.kind == K.VAR_DECL and k.spelling == v and k.hash != decl.hash]
        nv = f"{v}_loop{len(edits)}" if others else v
        a0, a1 = c.extent.start.offset, (body.extent.end.offset if body.kind == K.COMPOUND_STMT else _semi_end(src, body.extent.end.offset))
        ren = sorted([(x.extent.start.offset, x.extent.end.offset) for x, _ in _walk(c)
                      if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == decl.hash])
        def seg(lo, hi):
            out, pos = [], lo
            for r0, r1 in ren:
                if lo <= r0 and r1 <= hi:
                    out.append(src[pos:r0].decode()); out.append(nv); pos = r1
            out.append(src[pos:hi].decode())
            return "".join(out)
        init = src[decl.extent.start.offset:decl.location.offset].decode() + nv + seg(decl.location.offset + len(v), decl.extent.end.offset)
        cond = _kids(c)[1] if len(_kids(c)) == 4 else None
        if cond is None: continue
        ind = _indent_at(src, a0)
        if body.kind == K.COMPOUND_STMT:
            inner = seg(body.extent.start.offset + 1, body.extent.end.offset - 1).rstrip()
        else:
            inner = f"\n{ind}    " + seg(body.extent.start.offset, a1)
        edits.append((a0, a1, f"{init};\n{ind}while ({seg(cond.extent.start.offset, cond.extent.end.offset)}) {{"
                              f"{inner}\n{ind}    {nv} = {nv} {'-' if down else '+'} 1;\n{ind}}}"))
    if edits: _apply(path, src, edits)
    return len(edits)


PASSES.insert(PASSES.index(("for_assign", for_assign)) + 1, ("down_loops", down_loops))


# ---------------------------------------------------------------- map_bufs
def _map_kv(t):
    """(K, V) spellings of a std::unordered_map<K, V> or std::map<K, V> of scalars (or a
    reference to one), else None."""
    t = t.get_pointee() if t.kind == cl.TypeKind.LVALUEREFERENCE else t
    c = t.get_canonical()
    s = re.sub(r"^const ", "", c.spelling)
    if not (s.startswith("std::unordered_map<") or s.startswith("std::map<")) or c.get_num_template_arguments() < 2: return None
    k, v = c.get_template_argument_type(0), c.get_template_argument_type(1)
    if not (_scalar(k) and _scalar(v)): return None
    if k.get_canonical().kind in (cl.TypeKind.FLOAT, cl.TypeKind.DOUBLE): return None   # HashMap hashes key bytes
    return k.get_canonical().spelling, v.get_canonical().spelling


def _cmp_op(src, c):
    """'operator==' or 'operator!=' as written in the comparison c. C++20 compiles `a != b` as
    `!(a == b)` when the type has only ==, so the called operator's name does not say which."""
    a = list(c.get_arguments())
    if len(a) != 2: return c.spelling
    a.sort(key=lambda x: x.extent.start.offset)
    gap = src[a[0].extent.end.offset:a[1].extent.start.offset]
    return "operator!=" if b"!=" in gap else "operator==" if b"==" in gap else c.spelling


def _simple_key(e):
    """A key evaluated twice or earlier gives the same value: names, literals, members, arithmetic."""
    for x, _ in _walk(e):
        if x.kind == K.CALL_EXPR and x.spelling in ("operator[]", "size") and x.referenced is not None and re.search(r"/include/(?:c\+\+|topstack)/", str(x.referenced.location.file)): continue      # V85: a character or an element
        if x.kind in (K.CALL_EXPR, K.COMPOUND_ASSIGNMENT_OPERATOR): return False
        if x.kind == K.UNARY_OPERATOR and any(t.spelling in ("++", "--") for t in x.get_tokens()): return False
        if x.kind == K.BINARY_OPERATOR and "=" in [t.spelling for t in x.get_tokens()]: return False
    return True


def map_bufs(path, flags):
    """`std::unordered_map<K, V>` and `std::map<K, V>` of scalars that are never iterated (so
    their order cannot show) become `topstack::HashMap<K, V>`, used as the verifier certifies it:
    - `m[k] = v;` becomes `if (!m.put(k, v)) return ...;` (a new entry can fail to allocate, where
      the std map would have thrown);
    - `m[k] += v;`, `m[k]++;` and the like read the value first: `V t = m.get_or(k, V());`;
    - a read `m[k]` elsewhere in a statement is hoisted before it, keeping the std map's insertion
      of a missing key: `V t = m.get_or(k, V()); if (!m.put(k, t)) ...` (the key is a plain
      expression, and the statement calls none of the program's functions);
    - `m.count(k)` and `m.find(k) != m.end()` (or `==`) become a `bool t = m.contains(k);`
      before the statement;
    - `m.erase(k);` becomes `m.remove(k);`, `m.empty()` `(m.size() == 0)`; size() and clear() stay.
    A `std::unordered_map<K, V>&` parameter changes when every caller passes such a map."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    fns = _bodies(tu, path)
    mine = {f.hash for f in fns}
    parents = {}
    for f in fns:
        for x, par in _walk(f):
            for k in _kids(x): parents[k.hash] = x
    def up(c):
        p = parents.get(c.hash)
        while p is not None and p.kind == K.UNEXPOSED_EXPR: p = parents.get(p.hash)
        return p
    def is_stmt(c):
        if c is None: return False
        p = parents.get(c.hash)
        while p is not None and p.kind == K.UNEXPOSED_EXPR and p.extent.start.offset == c.extent.start.offset: p = parents.get(p.hash)
        return p is not None and p.kind == K.COMPOUND_STMT
    cands = {}
    for f in fns:
        can = _return_for(f) is not None
        for x, par in _walk(f):
            if x.kind == K.VAR_DECL and _map_kv(x.type) and x.type.kind != cl.TypeKind.LVALUEREFERENCE and can:
                if any(y.kind in (K.INIT_LIST_EXPR, K.DECL_REF_EXPR) for y, _ in _walk(x)): continue
                cands[x.hash] = (x, f)
            elif x.kind == K.PARM_DECL and x.type.kind == cl.TypeKind.LVALUEREFERENCE and _map_kv(x.type):
                cands[x.hash] = (x, f)
    if not cands: return 0
    calls = {}
    for f in fns:
        for x, par in _walk(f):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD):
                calls.setdefault((x.referenced.get_definition() or x.referenced).hash, []).append((x, f))
    def calls_user(stmt):
        if stmt.kind == K.IF_STMT and _kids(stmt): stmt = _kids(stmt)[0]           # V85: what is read sits in its test
        return any(y.kind == K.CALL_EXPR and y.referenced is not None and
                   (y.referenced.get_definition() or y.referenced).hash in mine for y, _ in _walk(stmt))
    uses, passed = {}, {}
    changed = True
    while changed:
        changed = False
        for h, (d, f) in list(cands.items()):
            can = _return_for(f) is not None
            ok, us = True, []
            for x, par in _walk(f):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != h: continue
                p1 = up(x); p2 = up(p1) if p1 is not None else None
                if p1 is None: ok = False; break
                if p1.kind == K.CALL_EXPR and p1.spelling == "operator[]":
                    a = list(p1.get_arguments())
                    key = _strip(a[-1]) if a else None
                    if key is None or not can: ok = False; break
                    toks2 = [t.spelling for t in p2.get_tokens()] if p2 is not None else []
                    n1 = len(list(p1.get_tokens()))
                    lhs = p2 is not None and _kids(p2) and _strip(_kids(p2)[0]).hash == p1.hash
                    if p2 is not None and p2.kind == K.BINARY_OPERATOR and lhs and toks2[n1:n1 + 1] == ["="] and is_stmt(p2):
                        us.append(("set", p1, key, p2)); continue
                    if p2 is not None and p2.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and lhs and is_stmt(p2) and _simple_key(key):
                        us.append(("upd", p1, key, p2, toks2[n1][:-1])); continue
                    if p2 is not None and p2.kind == K.UNARY_OPERATOR and is_stmt(p2) and _simple_key(key) \
                            and any(t in ("++", "--") for t in toks2):
                        us.append(("upd", p1, key, p2, "+" if "++" in toks2 else "-")); continue
                    st, _ = _enclosing_stmt(p1, parents)
                    if st is not None and _simple_key(key) and not calls_user(st) and not (
                            p2 is not None and p2.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR)) \
                            and not (p2 is not None and p2.kind == K.BINARY_OPERATOR and lhs and toks2[n1:n1 + 1] == ["="]):
                        scan = _kids(st)[0] if st.kind == K.IF_STMT else st
                        if _conditional_part(p1, scan, parents):
                            # V85: a read that happens only sometimes adds its key only sometimes. It may add none where nobody could tell, or where the key is there: `m.count(k) && m[k] > 1`
                            kt_ = _txt(src, key).encode(); nm_ = d.spelling.encode()
                            seen_ = re.search(rb"\b" + nm_ + rb"\s*\.\s*(?:size|empty|count|contains|find|erase)\b", src)
                            told_ = re.search(rb"(?<![!\w])" + nm_ + rb"\s*\.\s*(?:count|contains)\(\s*" + re.escape(kt_) + rb"\s*\)\s*&&", src[scan.extent.start.offset:p1.extent.start.offset])
                            if seen_ and not told_ or b"[" in kt_ and not told_: ok = False; break
                            us.append(("peek", p1, key, st)); continue
                        us.append(("read", p1, key, st)); continue
                    ok = False; break
                if p1.kind == K.MEMBER_REF_EXPR and p2 is not None and p2.kind == K.CALL_EXPR:
                    m, a = p1.spelling, list(p2.get_arguments())
                    if m in ("size", "clear"): continue
                    if m == "empty": us.append(("empty", p2, _enclosing_stmt(p2, parents)[0])); continue
                    if m == "erase" and len(a) == 1 and is_stmt(p2) and _map_kv(d.type) \
                            and _strip(a[0]).type.get_canonical().kind != cl.TypeKind.RECORD:
                        us.append(("erase", p2, _strip(a[0]))); continue
                    if m == "count" and len(a) == 1:
                        st, _ = _enclosing_stmt(p2, parents)
                        if st is not None and _simple_key(_strip(a[0])) and not calls_user(st):
                            us.append(("count", p2, _strip(a[0]), st)); continue
                    if m == "find" and len(a) == 1:
                        cmp_ = up(p2)
                        st, _ = _enclosing_stmt(p2, parents)
                        if cmp_ is not None and cmp_.kind == K.CALL_EXPR and cmp_.spelling in ("operator!=", "operator==") \
                                and st is not None and _simple_key(_strip(a[0])) and not calls_user(st):
                            other = [_strip(y) for y in cmp_.get_arguments() if _strip(y).hash != p2.hash]
                            if len(other) == 1 and re.fullmatch(rf"{d.spelling}\s*\.\s*end\s*\(\s*\)", _txt(src, other[0]).strip()):
                                us.append(("find", cmp_, _strip(a[0]), st, _cmp_op(src, cmp_) == "operator!=")); continue
                    if m == "end":
                        cmp_ = up(p2)
                        if cmp_ is not None and cmp_.kind == K.CALL_EXPR and cmp_.spelling in ("operator!=", "operator=="): continue
                    ok = False; break
                if p1.kind == K.CALL_EXPR and p1.referenced is not None and p1.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD):
                    args = [_strip(a).hash for a in p1.get_arguments()]
                    tgt = p1.referenced.get_definition() or p1.referenced
                    ps = [k for k in _kids(tgt) if k.kind == K.PARM_DECL]
                    if x.hash in args and args.index(x.hash) < len(ps) and ps[args.index(x.hash)].hash in cands:
                        passed.setdefault(h, set()).add(ps[args.index(x.hash)].hash); continue
                ok = False; break
            if ok and d.kind == K.PARM_DECL:
                cs = calls.get(f.hash, [])
                if not cs: ok = False
                ps = [k for k in _kids(f) if k.kind == K.PARM_DECL]
                i = next(i for i, q in enumerate(ps) if q.hash == h)
                for c, cf in cs:
                    a = list(c.get_arguments())
                    if i >= len(a): ok = False; break
                    a = _strip(a[i])
                    if not (a.kind == K.DECL_REF_EXPR and a.referenced is not None and a.referenced.hash in cands): ok = False; break
            if ok:
                for q in passed.get(h, ()):
                    if q not in cands: ok = False
                if _map_kv(d.type) is None: ok = False
            if not ok:
                del cands[h]; changed = True
            else:
                uses[h] = us
    if not cands: return 0
    edits, n = [], [0]
    def tmp():
        while True:
            nm = f"topstack_m{n[0]}"; n[0] += 1
            if nm.encode() not in src: return nm
    def ret_of(f):
        r = _return_for(f)
        return r
    for h, (d, f) in cands.items():
        kt, vt = _map_kv(d.type)
        if kt in ("char", "unsigned char", "signed char"): kt = "int"          # V85: never gone through, so nobody sees what the keys are kept as
        ty = f"topstack::HashMap<{kt}, {vt}>"
        zero = "false" if vt == "bool" else "0.0" if vt in ("float", "double") else "0"
        if d.kind == K.PARM_DECL:
            edits.append((d.extent.start.offset, d.location.offset, f"{ty}& "))
            i = [q.hash for q in f.get_arguments()].index(d.hash)
            for pd, _ in _walk(tu.cursor):
                if pd.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and not pd.is_definition() and pd.spelling == f.spelling and _mine(pd, path):
                    pps = list(pd.get_arguments())
                    if i < len(pps):
                        q = pps[i]
                        edits.append((q.extent.start.offset, q.location.offset if q.spelling else q.extent.end.offset, f"{ty}& "))
        else:
            st = parents.get(d.hash)
            s0 = st.extent.start.offset if st is not None and st.kind == K.DECL_STMT else d.extent.start.offset
            edits.append((s0, _semi_end(src, d.extent.end.offset), f"{ty} {d.spelling};"))
        ret, nm = ret_of(f), d.spelling
        subst = {}      # read cursor hash -> temp name, for reads inside a set's right side
        for u in uses.get(h, []):
            if u[0] == "peek":
                _, p1, key, st = u; t = tmp(); ind = _indent_at(src, st.extent.start.offset)
                edits.append((st.extent.start.offset, st.extent.start.offset, f"{vt} {t} = {nm}.get_or({_txt(src, key)}, {zero});\n{ind}")); subst[p1.hash] = (p1, t); continue
            if u[0] == "read":
                _, p1, key, st = u
                t = tmp(); ind = _indent_at(src, st.extent.start.offset)
                edits.append((st.extent.start.offset, st.extent.start.offset,
                              f"{vt} {t} = {nm}.get_or({_txt(src, key)}, {zero});\n{ind}if (!{nm}.put({_txt(src, key)}, {t})) {ret}\n{ind}"))
                subst[p1.hash] = (p1, t)
            elif u[0] in ("count", "find"):
                p, key, st = u[1], u[2], u[3]
                t = tmp(); ind = _indent_at(src, st.extent.start.offset)
                edits.append((st.extent.start.offset, st.extent.start.offset,
                              f"bool {t} = {nm}.contains({_txt(src, key)});\n{ind}"))
                subst[p.hash] = (p, t if u[0] == "count" or u[4] else f"!{t}")
        def with_subst(c):
            out, pos = [], c.extent.start.offset
            for p, t in sorted(subst.values(), key=lambda z: z[0].extent.start.offset):
                if c.extent.start.offset <= p.extent.start.offset and p.extent.end.offset <= c.extent.end.offset:
                    out.append(src[pos:p.extent.start.offset].decode()); out.append(t); pos = p.extent.end.offset
            out.append(src[pos:c.extent.end.offset].decode())
            return "".join(out)
        inside = set()
        for u in uses.get(h, []):
            if u[0] == "set":
                _, p1, key, p2 = u
                rhs = _kids(p2)[-1]
                edits.append((p2.extent.start.offset, _semi_end(src, p2.extent.end.offset),
                              f"if (!{nm}.put({_txt(src, key)}, {with_subst(rhs)})) {ret}"))
                inside |= {q for q, (pc, _) in subst.items() if p2.extent.start.offset <= pc.extent.start.offset < p2.extent.end.offset}
            elif u[0] == "upd":
                _, p1, key, p2, op = u
                t = tmp(); ind = _indent_at(src, p2.extent.start.offset)
                rhs = with_subst(_kids(p2)[-1]) if p2.kind == K.COMPOUND_ASSIGNMENT_OPERATOR else "1"
                edits.append((p2.extent.start.offset, _semi_end(src, p2.extent.end.offset),
                              f"{vt} {t} = {nm}.get_or({_txt(src, key)}, {zero});\n{ind}"
                              f"if (!{nm}.put({_txt(src, key)}, {t} {op} ({rhs}))) {ret}"))
                inside |= {q for q, (pc, _) in subst.items() if p2.extent.start.offset <= pc.extent.start.offset < p2.extent.end.offset}
            elif u[0] == "empty":
                if u[2] is not None:      # into a variable first: a statement of ordinary code can then print it
                    t = tmp(); ind = _indent_at(src, u[2].extent.start.offset)
                    edits.append((u[2].extent.start.offset, u[2].extent.start.offset, f"bool {t} = {nm}.size() == 0;\n{ind}"))
                    edits.append((u[1].extent.start.offset, u[1].extent.end.offset, t))
                else:
                    edits.append((u[1].extent.start.offset, u[1].extent.end.offset, f"({nm}.size() == 0)"))
            elif u[0] == "erase":
                edits.append((u[1].extent.start.offset, _semi_end(src, u[1].extent.end.offset), f"{nm}.remove({_txt(src, u[2])});"))
        for q, (pc, t) in subst.items():
            if q not in inside: edits.append((pc.extent.start.offset, pc.extent.end.offset, t))
    if edits:
        if b"topstack/hash_map.hpp" not in src: edits.append((0, 0, "#include <topstack/hash_map.hpp>\n"))
        _apply(path, src, edits)
    return len(cands)


PASSES.insert(PASSES.index(("string_bufs", string_bufs)) + 1, ("map_bufs", map_bufs))

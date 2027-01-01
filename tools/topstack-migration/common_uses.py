"""V102: what kept containers and refusals in the programs of the open sets, found by counting the reasons the tool gives (TOPSTACK_MIG_DEBUG=1).
Each rule is for a kind of use, wherever it stands.

  aliased_structs   `using P = struct { .. };`, `typedef struct { .. } P;` in a namespace or class: `struct P { .. };`
  element_copies    `for (P p : v) { p.x++; f(p); }` over a table of structs: a loop over its indexes, with `P p{v[i].x, v[i].y};` first
  passed_twice      `times(a, a, c)`: one buffer under two names. When the function only reads both, the second is a copy
  named_lambdas     `auto less = [&](int a, int b) { .. }; std::sort(v.begin(), v.end(), less);`: the algorithm gets the lambda itself
  const_letters     `char digits[37] = "0123..";` that nothing writes is `const char digits[37]`
  case_tables       `std::vector<std::vector<..>> tests = {t1, t2}; for (const auto& t : tests) { .. }`: the body becomes a function that is called for each
                    entry, so that a table of tables (or of structs with tables) needs no form of its own
  filled_structs    `Case c = {{1, 2, 3}, 6};` of a struct with a vector in it: `Case c; c.in = {1, 2, 3}; c.want = 6;`
  friend_functions  a `friend` function written inside a class stands after it, and the class is public (what compiled still does)
  static_methods    `static int gcd(int a, int b) {..}` in a class is a function `Frac_gcd` before it
  chained_places    `v[0] = v[1] = false;` of a std::vector<bool>: two assignments
  copied_ranges     `std::vector<T> v(s.begin(), s.end());` and `s.insert(v.begin(), v.end());` with a set, map or list on one side: a loop
  named_elements    `if (w[i - 1] <= k) { s = t[k - w[i - 1]]; }`: the element is read once, into a variable, so that what the test says about it
                    is known where it is used as an index or a divisor
  choice_returns    `return v.empty() ? 0 : std::accumulate(..) / v.size();`: an `if` and two returns, where an algorithm is in one of the two
  read_ranges       `for (auto& x : v)` over numbers that cannot change (a const vector) is `for (int x : v)`
  letters_first     `r += t; r += s[i];`: s[i] is read before the text r grows (after it, the length of every other text would be unknown)
  bits_text         `std::bitset<8>(n).to_string()`, and one that is printed: a text of the digits
  bitsets           `std::bitset<N> b; b.set(i); b.flip(); b.test(i)`: a std::vector<bool> of N
  braced_rows       `std::vector<std::vector<T>> m = { n, std::vector<T>(c, v) };`: `m(n, std::vector<T>(c, v))`; `m = { n, ... };`: `m.assign(n, ...);`
  first_tables      `std::map<K, V> m{};`, `std::map<K, V> a = b;`, `std::set<T> s(v, v + n);`: an empty one, and a loop that fills it
"""
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _strip, _apply, _semi_end, _mine, _indent_at
from array_rewrites import Unit, refused, fresh, no_effects, nid, _plain, _whole, _plain_struct, _svec, _body

TK = cl.TypeKind


def aliased_structs(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or not re.search(rb"=\s*struct\s*\{|\btypedef\s+struct\s*\{", u.src): return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) or not _mine(c, path): continue
        a = c.extent.start.offset; m = re.compile(rb"(?:using\s+(\w+)\s*=|typedef)\s*struct\s*\{").match(u.src, a); d = c.underlying_typedef_type.get_canonical().get_declaration()
        if not m or d.kind != K.STRUCT_DECL or not _mine(d, path) or not a < d.extent.start.offset < m.end(): continue
        b = d.extent.end.offset; tail = re.compile(rb"\s*(\w*)\s*;").match(u.src, b)
        if not tail or (tail[1] or m[1]).decode() != c.spelling or bool(tail[1]) == bool(m[1]): continue
        edits += [(a, m.end() - 1, f"struct {c.spelling} "), (b, tail.end(), ";")]
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "aliased_structs") else len(edits) // 2


def _writes(u, f, i, seen=()):
    """Does the function f of the program write its reference parameter i, or hand it to something that may?"""
    if f is None or f.canonical.hash in seen: return f is None
    ps = list(f.get_arguments())
    return i >= len(ps) or _written(u, _body(f), ps[i], (*seen, f.canonical.hash))


def _written(u, body, v, seen=()):
    """May code in body change the struct variable v (its fields), or keep a way to?"""
    if v.type.kind == TK.LVALUEREFERENCE and v.type.get_pointee().get_canonical().is_const_qualified(): return False
    for x, _ in _walk(body):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
        y, p = x, u.up(x)
        if p is not None and p.kind == K.MEMBER_REF_EXPR and p.referenced is not None and p.referenced.kind == K.FIELD_DECL:
            q = u.up(p)
            if q is None or q.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) or q.kind == K.VAR_DECL and q.type.kind == TK.LVALUEREFERENCE: return True
            if q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _strip(_kids(q)[0]).hash == p.hash: return True
            y, p = p, q
            if p.kind != K.CALL_EXPR: continue
        if p is None or p.kind != K.CALL_EXPR or p.referenced is None: return True
        g = p.referenced
        if g.kind == K.CONSTRUCTOR: continue                                   # a copy of it
        k = next((k for k, a in enumerate(p.get_arguments()) if _strip(a).hash == y.hash), None); ps = list(g.get_arguments())
        if k is None or k >= len(ps): return True
        if ps[k].type.kind != TK.LVALUEREFERENCE or ps[k].type.get_pointee().get_canonical().is_const_qualified(): continue
        if _writes(u, u.defs.get(g.canonical.hash), k, seen): return True
    return False


def _reaches(u, body, d):
    """Does body, or a function of the program that it calls, name the variable or field d?"""
    todo, seen = [body], set()
    while todo:
        for x, _ in _walk(todo.pop()):
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.canonical.hash == d.canonical.hash: return True
            f = u.defs.get(x.referenced.canonical.hash) if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None else None
            if f is not None and f.canonical.hash not in seen: seen.add(f.canonical.hash); todo.append(_body(f))
    return False


def element_copies(path, flags):
    n = 0; skip = set()
    while n < 100:
        u = Unit(path, flags); hit = None
        if u.errs or b"for" not in u.src: return n
        for c, p in _walk(u.tu.cursor):
            if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT or c.extent.start.offset in skip: continue
            ks = _kids(c); x = next((k for k in ks if k.kind == K.VAR_DECL), None); body = ks[-1]
            m = re.match(r"for\s*\(\s*(?:const\s+)?[\w:]+(?:\s+const)?\s*&{0,2}\s*(\w+)\s*:\s*((?:this->)?\w+(?:(?:\.|->)\w+)*)\s*\)\s*", u.text(c))
            v = next((_strip(k) for k in ks if k.kind != K.VAR_DECL and k.hash != body.hash and _strip(k).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR)), None)
            if not m or x is None or v is None or body.kind != K.COMPOUND_STMT or m[1] != x.spelling or v.referenced is None: continue
            S = _svec(v.type); fs = _plain_struct(S) if S else None
            if not fs or re.search(r"\bstatic\b", u.text(x)): continue
            ref = x.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE)
            if ref and (_written(u, body, x) or _reaches(u, body, v.referenced)): continue        # it stands for the element itself
            if not ref and any(y.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and y.referenced is not None and y.referenced.canonical.hash == v.referenced.canonical.hash for y, _ in _walk(body)): continue
            i, k = fresh(u.src, "i"), fresh(u.src, "n"); a = c.extent.start.offset; ind = _indent_at(u.src, a); T = S.get_canonical().get_declaration().spelling
            hit = [(a, body.extent.start.offset + 1, f"int {k} = static_cast<int>({m[2]}.size());\n{ind}for (int {i} = 0; {i} < {k}; ++{i}) {{\n{ind}    {T} {x.spelling}{{{', '.join(f'{m[2]}[{i}].{f}' for f, _ in fs)}}};")]
            break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "element_copies"): skip.add(c.extent.start.offset); continue
        n += 1
    return n


BUF = re.compile(r"(?:const )?topstack::GrowBuf<(.+)>")


def _buf_read(u, f, i, seen=()):
    """The function f only reads its buffer parameter i, and so does everything it hands it to."""
    if f is None: return False
    if (f.canonical.hash, i) in seen: return True
    ps = list(f.get_arguments()); b = _body(f)
    if i >= len(ps) or b is None: return False
    for x, _ in _walk(b):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != ps[i].hash: continue
        p = u.up(x)
        if p is None: return False
        if p.kind == K.CXX_FOR_RANGE_STMT:
            v = next((k for k in _kids(p) if k.kind == K.VAR_DECL), None)
            if v is None or v.type.kind == TK.LVALUEREFERENCE and not v.type.get_pointee().get_canonical().is_const_qualified(): return False
            continue
        if p.kind == K.MEMBER_REF_EXPR and p.spelling in ("size", "empty"): continue
        if p.kind != K.CALL_EXPR or p.referenced is None: return False
        if p.spelling == "operator[]" and _strip(list(p.get_arguments())[0]).hash == x.hash:
            y, q = p, u.up(p)
            while q is not None and q.kind == K.MEMBER_REF_EXPR: y, q = q, u.up(q)
            if q is None or q.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and re.match(r"\+\+|--|&|.*(?:\+\+|--|=)", u.text(q), re.S) or q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _strip(_kids(q)[0]).hash == y.hash \
                    or q.kind == K.VAR_DECL and q.type.kind == TK.LVALUEREFERENCE or q.kind == K.CALL_EXPR and q.spelling == "operator=": return False
            if q.kind == K.CALL_EXPR and q.referenced is not None and any(_strip(a).hash == y.hash and z.type.kind == TK.LVALUEREFERENCE and not z.type.get_pointee().get_canonical().is_const_qualified() for a, z in zip(q.get_arguments(), q.referenced.get_arguments())): return False
            continue
        j = next((j for j, a in enumerate(p.get_arguments()) if _strip(a).hash == x.hash), None)
        if j is None or not _buf_read(u, u.defs.get(p.referenced.canonical.hash), j, (*seen, (f.canonical.hash, i))): return False
    return True


def passed_twice(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"GrowBuf" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.referenced is None or c.extent.start.offset in skip: continue
            f = u.defs.get(c.referenced.canonical.hash); st = u.stmt(c) if f is not None else None
            if st is None or u.maybe(c, st): continue
            a = list(c.get_arguments()); at = [u.text(x).strip() if BUF.fullmatch(x.type.get_canonical().spelling) and _strip(x).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) else None for x in a]
            j = next((j for j, t in enumerate(at) if t and t in at[:j]), None)
            if j is None: continue
            T = BUF.fullmatch(a[j].type.get_canonical().spelling)[1]
            if not (T == "topstack::Str" or a[j].type.get_canonical().get_template_argument_type(0).get_canonical().kind not in (TK.RECORD, TK.POINTER)): continue
            if not all(_buf_read(u, f, i) for i, t in enumerate(at) if t == at[j]): continue
            t, x = fresh(u.src, "l"), fresh(u.src, "x"); s0 = st.extent.start.offset; ind = _indent_at(u.src, s0)
            hit = [(s0, s0, f"topstack::GrowBuf<{T}> {t};\n{ind}for ({T} {x} : {at[j]}) {{\n{ind}    if (!{t}.push({x})) std::abort();\n{ind}}}\n{ind}"), (a[j].extent.start.offset, a[j].extent.end.offset, t)]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "passed_twice"): skip.add(c.extent.start.offset); continue
        n += 1
    return n


ALGOS = {"sort", "stable_sort", "partial_sort", "nth_element", "count_if", "find_if", "find_if_not", "any_of", "all_of", "none_of", "for_each", "transform", "accumulate", "remove_if", "erase_if", "copy_if", "max_element", "min_element",
         "lower_bound", "upper_bound", "generate", "unique", "adjacent_find", "is_sorted", "partition", "replace_if"}


def named_lambdas(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"=\s*\[", u.src): return n
        for d, p in _walk(u.tu.cursor):
            if d.kind != K.VAR_DECL or not _mine(d, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or d.extent.start.offset in skip or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT: continue
            m = re.fullmatch(r"(?:const\s+)?auto\s*(?:const\s*)?&?&?\s*\w+\s*=\s*(\[.*\})", u.text(d), re.S); f = u.fn(d)
            if not m or f is None or re.search(r"\bmutable\b|\bstatic\b", m[1].split("{")[0]): continue
            uses = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
            ok = 0 < len(uses) <= 4
            for x in uses:
                q = u.up(x)
                while q is not None and q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.kind == K.CONSTRUCTOR: q = u.up(q)      # the copy that is handed over
                ok = ok and q is not None and q.kind == K.CALL_EXPR and q.spelling in ALGOS and q.referenced is not None and not _mine(q.referenced, path) and _whole_arg(q, x)
            if not ok: continue
            # what it caught by value is still the same where it is used
            caught = {y.spelling for y, _ in _walk(d) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and y.referenced.location.offset < d.location.offset} if re.match(r"\[\s*(?!&\s*[\],]|\])", m[1]) else set()
            last = max(x.extent.end.offset for x in uses)
            if caught and any(d.extent.end.offset < y.extent.start.offset < last and (y.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or y.kind == K.BINARY_OPERATOR and u.op(y) == "=" or y.kind == K.UNARY_OPERATOR and re.match(r"\+\+|--|&|.*(?:\+\+|--)$", u.text(y), re.S) or y.kind == K.CALL_EXPR and y.spelling in ("operator=", "push_back", "clear"))
                              and set(re.findall(r"\w+", u.text(_kids(y)[0]))) & caught for y, _ in _walk(f)): continue
            hit = [(*_whole(u, p), "")] + [(x.extent.start.offset, x.extent.end.offset, m[1]) for x in uses]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "named_lambdas"): skip.add(d.extent.start.offset); continue
        n += 1
    return n


def _whole_arg(call, x):
    return any(a.extent.start.offset == x.extent.start.offset and a.extent.end.offset == x.extent.end.offset for a in call.get_arguments())


def const_letters(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for d, p in _walk(u.tu.cursor):
        if d.kind != K.VAR_DECL or not _mine(d, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or u.fn(d) is None: continue
        t = d.type.get_canonical()
        if t.kind != TK.CONSTANTARRAY or t.element_type.get_canonical().kind != TK.CHAR_S or t.element_type.is_const_qualified() or not re.match(r"char\s+\w+\s*\[", u.text(d)): continue
        s = next((k for k, _ in _walk(d) if k.kind == K.STRING_LITERAL), None)
        if s is None: continue
        ok = True
        for x, _ in _walk(u.fn(d)):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != d.hash: continue
            q = u.up(x)
            if q is not None and q.kind == K.CXX_UNARY_EXPR: continue
            if q is None or q.kind != K.ARRAY_SUBSCRIPT_EXPR: ok = False; break
            z = u.up(q)
            if z is None or z.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and re.match(r"\+\+|--|&|.*(?:\+\+|--|=)", u.text(z), re.S) or z.kind == K.BINARY_OPERATOR and u.op(z) == "=" and _strip(_kids(z)[0]).hash == q.hash or z.kind == K.VAR_DECL and z.type.kind == TK.LVALUEREFERENCE: ok = False; break
        if ok: edits.append((d.extent.start.offset, d.extent.start.offset, "const "))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "const_letters") else len(edits)


def _entries(u, d):
    """The texts of the entries that the table d starts with, when it is a braced list."""
    ks = [k for k in _kids(d) if k.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF, K.INTEGER_LITERAL)]
    m = re.search(rf"\b{d.spelling}\s*(?:\[\s*\w*\s*\]\s*)?(?:=\s*)?\{{(.*)\}}\s*$", u.text(d), re.S)
    if not ks or not m: return None
    t = re.sub(r"//[^\n]*|/\*.*?\*/", "", m[1], flags=re.S)
    if re.search(r"\b(?:new|begin|end)\b|\[[&=\w]*\]\s*\(", t): return None
    return [x.strip() for x in cr._split_top(t) if x.strip()]


def case_tables(path, flags):
    from container_forms import _vec
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or b"for" not in u.src: return n
        for d, p in _walk(u.tu.cursor):
            if d.kind != K.VAR_DECL or not _mine(d, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or d.extent.start.offset in skip or d.type.kind == TK.LVALUEREFERENCE: continue
            E = _vec(d.type); t = d.type.get_canonical()
            if E is None and t.kind == TK.CONSTANTARRAY and t.element_type.get_canonical().kind == TK.RECORD: E = re.sub(r"^const ", "", t.element_type.spelling)
            if E is None: continue
            e = t.element_type.get_canonical() if t.kind == TK.CONSTANTARRAY else t.get_template_argument_type(0).get_canonical()
            hard = "std::vector<" in e.spelling or e.kind == TK.RECORD and any("std::vector<" in f.type.get_canonical().spelling for f in e.get_fields())
            f = u.fn(d); items = _entries(u, d) if hard and f is not None else None
            if not items or len(items) > 40: continue
            uses = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
            if len(uses) != 1: continue
            c = u.up(uses[0])
            if c is None or c.kind != K.CXX_FOR_RANGE_STMT or u.up(c) is None or u.up(c).kind != K.COMPOUND_STMT: continue
            x = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None); body = _kids(c)[-1]
            if x is None or body.kind != K.COMPOUND_STMT or body.hash == uses[0].hash: continue
            const = x.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) and x.type.get_pointee().get_canonical().is_const_qualified() or x.type.is_const_qualified()
            hit = _case(u, path, d, p, c, x, body, f, E, items, const)
            if hit: break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "case_tables"): skip.add(d.extent.start.offset); continue
        n += 1
    return n


def _case(u, path, d, p, c, x, body, f, E, items, const):
    inside = lambda o: body.extent.start.offset <= o < body.extent.end.offset
    caught, edits = {}, []
    def loops(y, deep):
        for k in _kids(y):
            if k.kind == K.LAMBDA_EXPR: continue
            if k.kind == K.BREAK_STMT and not deep or k.kind == K.RETURN_STMT or k.kind in (K.GOTO_STMT, K.LABEL_STMT) or k.kind == K.CXX_THIS_EXPR: return False
            if k.kind == K.CONTINUE_STMT and deep != "loop": edits.append((k.extent.start.offset - body.extent.start.offset, k.extent.end.offset - body.extent.start.offset, "return"))
            if not loops(k, "loop" if k.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT) else deep or ("switch" if k.kind == K.SWITCH_STMT else "")): return False
        return True
    if not loops(body, ""): return None
    for y, _ in _walk(body):
        if y.kind == K.CXX_THIS_EXPR or y.kind == K.MEMBER_REF_EXPR and not _kids(y): return None
        if y.kind != K.DECL_REF_EXPR or y.referenced is None or y.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or y.referenced.hash == x.hash or inside(y.referenced.location.offset): continue
        v = y.referenced
        if u.fn(v) is None or not _mine(v, path): continue                    # of the whole file
        t = v.type.get_canonical(); t = t.get_pointee().get_canonical() if t.kind == TK.LVALUEREFERENCE else t
        if t.kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY, TK.VARIABLEARRAY) or "(lambda" in t.spelling: return None
        s = v.type.spelling.rstrip("& ").strip()
        if "auto" in s: s = re.sub(r"\bstd::__cxx11::|, std::allocator<[^<>]*>", "", t.spelling)
        caught[v.spelling] = re.sub(r"^const ", "", s) + ("" if t.is_const_qualified() and t.kind != TK.RECORD else "&") if not t.is_const_qualified() or t.kind != TK.RECORD else f"const {re.sub(r'^const ', '', s)}&"
    if len(caught) > 4: return None
    F = fresh(u.src, "case"); text = u.text(body).encode()
    for a, b, new in sorted(edits, reverse=True): text = text[:a] + new.encode() + text[b:]
    top = f
    while top.semantic_parent is not None and top.semantic_parent.kind in (K.CLASS_DECL, K.STRUCT_DECL): top = top.semantic_parent
    at = u.src.rfind(b"\n", 0, top.extent.start.offset) + 1
    # `template <..>` above it, or a prototype it needs: compile and see
    head = f"static void {F}({'const ' + E + '&' if const else E + '&'} {x.spelling}{''.join(f', {t} {n}' for n, t in caught.items())}) "
    ind = _indent_at(u.src, c.extent.start.offset); calls = []
    for it in items:
        v = fresh(u.src, "test"); calls.append(f"{E} {v} = {it};\n{ind}{F}({v}{''.join(', ' + n for n in caught)});")
    return [(at, at, head + text.decode() + "\n\n"), (*_whole(u, p), ""), (c.extent.start.offset, c.extent.end.offset, f"\n{ind}".join(calls))]


def filled_structs(path, flags):
    n = 0; skip = set()
    while n < 80:
        u = Unit(path, flags); hit = None
        if u.errs or b"struct" not in u.src and b"class" not in u.src: return n
        for d, p in _walk(u.tu.cursor):
            if d.kind != K.VAR_DECL or not _mine(d, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or d.extent.start.offset in skip or d.type.kind == TK.LVALUEREFERENCE or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT: continue
            S = d.type.get_canonical().get_declaration()
            if d.type.get_canonical().kind != TK.RECORD or not _mine(S, path) or re.search(r"\bstatic\b", u.text(p)): continue
            ks = _kids(S.get_definition() or S)
            if any(k.kind not in (K.FIELD_DECL, K.CXX_ACCESS_SPEC_DECL, K.CXX_METHOD, K.STRUCT_DECL) for k in ks) or not any("std::vector<" in k.type.get_canonical().spelling for k in ks if k.kind == K.FIELD_DECL): continue
            m = re.fullmatch(rf"(?:const\s+)?(?:auto|[\w:]+)\s+{d.spelling}\s*=?\s*(?:[\w:]+\s*)?\{{(.*)\}}", u.text(d).strip(), re.S)
            if not m: continue
            fs = [k for k in ks if k.kind == K.FIELD_DECL]; parts = [x.strip() for x in cr._split_top(re.sub(r"//[^\n]*|/\*.*?\*/", "", m[1], flags=re.S)) if x.strip()]
            if not parts or len(parts) > len(fs) or any(x.startswith(".") for x in parts) or re.search(rf"\b{d.spelling}\b", m[1]): continue
            if any(k.type.get_canonical().kind == TK.CONSTANTARRAY or k.type.is_const_qualified() or k.type.kind == TK.LVALUEREFERENCE for k in fs): continue
            T = d.type.spelling if "auto" not in d.type.spelling else S.spelling; ind = _indent_at(u.src, p.extent.start.offset)
            unset = [k for k in fs[len(parts):] if k.type.get_canonical().kind != TK.RECORD and not re.search(r"[={]", u.text(k))]      # braces make these 0
            hit = [(*_whole(u, p), f"\n{ind}".join([f"{re.sub(r'^const ', '', T)} {d.spelling};"] + [f"{d.spelling}.{k.spelling} = {x};" for k, x in zip(fs, parts)] + [f"{d.spelling}.{k.spelling} = {{}};" for k in unset]))]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "filled_structs"): skip.add(d.extent.start.offset); continue
        n += 1
    return n


CLASSES = (K.CLASS_DECL, K.STRUCT_DECL)


def _public(u, c):
    """Edits that make every member of the class c public."""
    ed = [(k.extent.start.offset, k.extent.end.offset, "public:") for k in _kids(c) if k.kind == K.CXX_ACCESS_SPEC_DECL and not re.match(r"public\b", u.text(k))]
    if c.kind == K.CLASS_DECL:
        b = u.src.index(b"{", c.location.offset) + 1; ed.append((b, b, " public:"))
    return ed


def friend_functions(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"friend" not in u.src: return n
        for c, p in _walk(u.tu.cursor):
            if c.kind not in CLASSES or not c.is_definition() or not _mine(c, path) or c.extent.start.offset in skip or p is None or p.kind in CLASSES: continue
            fr = [k for k in _kids(c) if k.kind == K.FRIEND_DECL]
            if not fr: continue
            e = _semi_end(u.src, c.extent.end.offset); hit = _public(u, c); out = ""
            for k in fr:
                f = next((x for x in _kids(k) if x.kind == K.FUNCTION_DECL), None); a, b = k.extent.start.offset, k.extent.end.offset
                if f is not None and f.is_definition():
                    t = re.sub(r"\bfriend\s+", "", u.text(k), count=1); out += f"\n\n{'' if re.match(r'(?:static|inline|constexpr)', t) else 'inline '}{t}"; hit.append((a, b, ""))
                    if u.src[b:b + 1] == b";": hit.append((b, b + 1, ""))
                else: hit.append((a, _semi_end(u.src, b), ""))
            if out: hit.append((e, e, out + "\n"))
            break
        if not hit: return n
        at = c.extent.start.offset; _apply(path, u.src, hit)
        if refused(path, u.src, flags, "friend_functions"): skip.add(at); continue
        n += 1
    return n


def static_methods(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"static" not in u.src: return n
        for c, p in _walk(u.tu.cursor):
            if c.kind not in CLASSES or not c.is_definition() or not _mine(c, path) or p is None or p.kind in CLASSES or any(k.kind == K.CXX_BASE_SPECIFIER for k in _kids(c)): continue
            ms = [k for k in _kids(c) if k.kind == K.CXX_METHOD]
            for f in ms:
                if not f.is_static_method() or not f.is_definition() or f.lexical_parent.hash != c.hash or (c.spelling, f.spelling) in skip or f.spelling.startswith("operator") or sum(m.spelling == f.spelling for m in ms) != 1: continue
                b = _body(f); new = f"{c.spelling}_{f.spelling}"; t = u.text(f)
                if b is None or re.search(rb"\b" + new.encode() + rb"\b", u.src) or re.search(rf"\b{c.spelling}\b", t) or not re.match(r"(?:(?:inline|constexpr)\s+)*static\b", t): continue
                own = {k.spelling for k in _kids(c)} - {f.spelling, ""}
                if any(x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.TYPE_REF) and x.referenced is not None and x.referenced.semantic_parent is not None and x.referenced.semantic_parent.hash == c.hash and x.referenced.hash != f.hash for x, _ in _walk(f)): continue      # it uses another member
                eds = []
                for x, _ in _walk(u.tu.cursor):
                    if x.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or not _mine(x, path) or x.referenced is None or x.referenced.canonical.hash != f.canonical.hash: continue
                    if x.kind == K.MEMBER_REF_EXPR and _kids(x) and not re.fullmatch(r"\w+|this", u.text(_kids(x)[0]).strip()): eds = None; break
                    eds.append((x.extent.start.offset, x.extent.end.offset, new))
                if eds is None: continue
                a, e = f.extent.start.offset, f.extent.end.offset; o = f.location.offset
                inner = [(s - a, z - a, w) for s, z, w in eds if a <= s < e] + [(o - a, o - a + len(f.spelling), new)]; tb = t.encode()
                for s, z, w in sorted(set(inner), reverse=True): tb = tb[:s] + w.encode() + tb[z:]
                at = u.src.rfind(b"\n", 0, c.extent.start.offset) + 1
                hit = [(at, at, tb.decode() + "\n"), (a, e + (u.src[e:e + 1] == b";"), "")] + [x for x in eds if not a <= x[0] < e]; who = (c.spelling, f.spelling); break
            if hit: break
        if not hit: return n + _static_groups(path, flags)
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "static_methods"): skip.add(who); continue
        n += 1
    return n


def _static_groups(path, flags):
    """V105: static functions of a class that call each other (F calls M, M calls F) move out together, declared first."""
    n = 0; skip = set()
    while True:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, p in _walk(u.tu.cursor):
            if c.kind not in CLASSES or not c.is_definition() or not _mine(c, path) or p is None or p.kind in CLASSES or c.spelling in skip or any(k.kind == K.CXX_BASE_SPECIFIER for k in _kids(c)): continue
            ms = [k for k in _kids(c) if k.kind == K.CXX_METHOD]
            G = {f.canonical.hash: f for f in ms if f.is_static_method() and f.is_definition() and f.lexical_parent.hash == c.hash and _body(f) is not None and not f.spelling.startswith("operator")
                 and sum(m.spelling == f.spelling for m in ms) == 1 and re.match(r"(?:(?:inline|constexpr)\s+)*static\b", u.text(f)) and not re.search(rf"\b{c.spelling}\b", u.text(f))
                 and not re.search(rb"\b" + f"{c.spelling}_{f.spelling}".encode() + rb"\b", u.src)}
            def outside(f): return any(x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.TYPE_REF) and x.referenced is not None and x.referenced.semantic_parent is not None and
                                       x.referenced.semantic_parent.canonical.hash == c.canonical.hash and x.referenced.canonical.hash not in G for x, _ in _walk(f))
            while (bad := [h for h, f in G.items() if outside(f)]):
                for h in bad: del G[h]
            if len(G) < 2: continue
            uses = [x for x, _ in _walk(u.tu.cursor) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _mine(x, path) and x.referenced is not None and x.referenced.canonical.hash in G]
            if any(x.kind == K.MEMBER_REF_EXPR and _kids(x) and not re.fullmatch(r"\w+|this", u.text(_kids(x)[0]).strip()) for x in uses): continue
            eds = [(x.extent.start.offset, x.extent.end.offset, f"{c.spelling}_{x.referenced.spelling}") for x in uses]; spans = []; heads = bodies = ""
            for f in G.values():
                a, e, o = f.extent.start.offset, f.extent.end.offset, f.location.offset; b = _body(f).extent.start.offset - a
                inner = [(s - a, z - a, w) for s, z, w in eds if a <= s < e and s - a >= b] + [(o - a, o - a + len(f.spelling), f"{c.spelling}_{f.spelling}")]; tb = u.src[a:e]
                head = (tb[:o - a] + f"{c.spelling}_{f.spelling}".encode() + tb[o - a + len(f.spelling):b]).decode().strip()
                for s, z, w in sorted(set(inner), reverse=True): tb = tb[:s] + w.encode() + tb[z:]
                heads += head + ";\n"; bodies += tb.decode() + "\n"; spans.append((a, e))
            at = u.src.rfind(b"\n", 0, c.extent.start.offset) + 1
            hit = [(at, at, heads + bodies)] + [(a, e + (u.src[e:e + 1] == b";"), "") for a, e in spans] + [x for x in eds if not any(a <= x[0] < e for a, e in spans)]; who, k = c.spelling, len(G); break
        if not hit: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "static_methods"): skip.add(who); continue
        n += k


def chained_places(path, flags):
    n = 0
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"=[^=;]*[^=!<>]=[^=]", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "operator=" or not _mine(c, path) or not u.is_stmt(c): continue
            a = list(c.get_arguments())
            if len(a) != 2 or "_Bit_reference" not in a[0].type.get_canonical().spelling: continue
            r = _strip(a[1])
            while r.kind == K.UNEXPOSED_EXPR and _kids(r): r = _strip(_kids(r)[0])
            if r.kind != K.CALL_EXPR or r.spelling != "operator=" or "=" not in u.text(r) or not no_effects(_strip(a[0])) or not no_effects(_strip(list(r.get_arguments())[0])): continue
            y = u.text(list(r.get_arguments())[0]).strip()
            hit = [(*_whole(u, c), f"{u.text(r)};\n{_indent_at(u.src, c.extent.start.offset)}{u.text(a[0]).strip()} = {y};")]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "chained_places"): return n
        n += 1
    return n


OTHER = re.compile(r"(?:const )?std::(?:unordered_)?(?:multi)?(map|set|list|deque|forward_list)<")


def copied_ranges(path, flags):
    from container_forms import _vec, _str
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"begin\s*\(", u.src): return n
        def span(a, b):
            m = re.fullmatch(r"([\w.>-]+?)(?:\.|->)c?begin\(\)", u.text(a).strip()); w = re.fullmatch(r"([\w.>-]+?)(?:\.|->)c?end\(\)", u.text(b).strip())
            o = next((x for x, _ in _walk(a) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and u.text(x).strip() == m[1]), None) if m and w and m[1] == w[1] else None
            return (m[1], o.type.get_canonical()) if o is not None else None
        for c, p in _walk(u.tu.cursor):
            if not _mine(c, path) or u.fn(c) is None or (c.kind.value, c.extent.start.offset) in skip: continue
            if c.kind == K.VAR_DECL and p is not None and p.kind == K.DECL_STMT and len(_kids(p)) == 1 and u.up(p) is not None and u.up(p).kind == K.COMPOUND_STMT and _vec(c.type) and c.type.kind != TK.LVALUEREFERENCE:
                k = next((k for k, _ in _walk(c) if k.kind == K.CALL_EXPR and k.spelling == "vector" and len([z for z in k.get_arguments() if u.text(z)]) == 2), None)
                s = span(*[z for z in k.get_arguments() if u.text(z)]) if k is not None and re.search(rf"\b{c.spelling}\s*[({{]", u.text(c)) else None
                if s is None or not OTHER.match(s[1].spelling): continue
                e = fresh(u.src, "e"); ind = _indent_at(u.src, p.extent.start.offset); T = re.sub(r"^const\s+", "", re.sub(rf"\s*\b{c.spelling}\b.*$", "", u.text(c), flags=re.S))
                one = f"std::make_pair({e}.first, {e}.second)" if "map<" in s[1].spelling.split("<")[0] + "<" else e
                hit = [(*_whole(u, p), f"{T} {c.spelling};\n{ind}for (const auto& {e} : {s[0]}) {{ {c.spelling}.push_back({one}); }}")]
            elif c.kind == K.CALL_EXPR and c.spelling == "insert" and u.is_stmt(c) and len(list(c.get_arguments())) == 2 and _kids(c) and _kids(_strip(_kids(c)[0])):
                o = _kids(_strip(_kids(c)[0]))[0]; m = OTHER.match(o.type.get_canonical().spelling)
                if not m or m[1] not in ("set", "map"): continue
                s = span(*c.get_arguments()); x = u.text(o).strip()
                if s is None or s[0] == x or not re.fullmatch(r"[\w.>-]+", x): continue
                e = fresh(u.src, "e"); it = "char" if s[1].spelling.replace("const ", "").startswith("std::basic_string") else "const auto&"
                hit = [(*_whole(u, c), f"for ({it} {e} : {s[0]}) {{ {x}.insert({e}); }}")]
            elif c.kind == K.CALL_EXPR and c.spelling == "copy" and u.is_stmt(c) and len(list(c.get_arguments())) == 3 and c.referenced is not None and not _mine(c.referenced, path):
                a = list(c.get_arguments()); s = span(a[0], a[1]); m = re.fullmatch(r"std::(?:back_inserter\(\s*([\w.]+)\s*\)|inserter\(\s*([\w.]+)\s*,\s*[\w.]+\(\)\s*\))", u.text(a[2]).strip())
                if s is None or not m or not (OTHER.match(s[1].spelling) or m[2]): continue
                e = fresh(u.src, "e"); hit = [(*_whole(u, c), f"for (const auto& {e} : {s[0]}) {{ {m[1] + '.push_back' if m[1] else m[2] + '.insert'}({e}); }}")]
            if hit: break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "copied_ranges"): skip.add((c.kind.value, c.extent.start.offset)); continue
        n += 1
    return n


def _element(u, x):
    """(its buffer's declaration, its text, the names in it) when x is a number read from a GrowBuf: `b[i - 1]`, `b[i].weight`."""
    y = x
    while y.kind == K.MEMBER_REF_EXPR and _kids(y) and y.referenced is not None and y.referenced.kind == K.FIELD_DECL: y = _strip(_kids(y)[0])
    if y.kind != K.CALL_EXPR or y.spelling != "operator[]" or x.type.get_canonical().kind in (TK.RECORD, TK.POINTER, TK.LVALUEREFERENCE, TK.CONSTANTARRAY) or not no_effects(x): return None
    a = list(y.get_arguments()); b = _strip(a[0])
    if len(a) != 2 or not BUF.fullmatch(a[0].type.get_canonical().spelling) or b.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or b.referenced is None: return None
    if any(z.kind == K.CALL_EXPR and z.spelling == "operator[]" for z, _ in _walk(a[1])): return None
    return b, re.sub(r"\s+", "", u.text(x)), {z.referenced.canonical.hash for z, _ in _walk(x) if z.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and z.referenced is not None and z.referenced.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL)}


def _changes(u, x, b, names):
    """May the expression x change the buffer b (or what its elements are), or one of the variables in names?"""
    if x.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR, K.BINARY_OPERATOR) and _kids(x):
        if x.kind == K.BINARY_OPERATOR and u.op(x) != "=" or x.kind == K.UNARY_OPERATOR and not re.match(r"\+\+|--|&|.*(?:\+\+|--)$", u.text(x), re.S): return False
        return any(z.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and z.referenced is not None and z.referenced.canonical.hash in names for z, _ in _walk(_kids(x)[0]))
    if x.kind != K.CALL_EXPR or x.spelling in ("operator[]", "size"): return False
    if x.referenced is None or x.referenced.canonical.hash in u.defs or x.referenced.kind == K.CXX_METHOD and _mine(x.referenced, u.path): return b.referenced.kind == K.FIELD_DECL or any(z.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and z.referenced is not None and z.referenced.canonical.hash in names for z, _ in _walk(x))
    return any(z.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and z.referenced is not None and z.referenced.canonical.hash in names for z, _ in _walk(x)) and x.spelling in ("push", "clear", "truncate", "operator=", "operator>>")


def named_elements(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or b"GrowBuf" not in u.src: return n
        for s, p in _walk(u.tu.cursor):
            if s.kind != K.IF_STMT or not _mine(s, path) or p is None or p.kind != K.COMPOUND_STMT or s.extent.start.offset in skip: continue
            ks = _kids(s); cond = ks[0]
            if cond.kind == K.DECL_STMT or cond.kind == K.VAR_DECL: continue
            for x, _ in _walk(cond):
                e = _element(u, x)
                if e is None or u.maybe(x, s) or u.up(x) is not None and u.up(x).kind == K.MEMBER_REF_EXPR: continue
                b, t, names = e; names = names | {b.referenced.canonical.hash}; reads = [x]; useful = False; barrier = None
                for part in ks[1:]:
                    first = min((y.extent.end.offset for y, _ in _walk(part) if _changes(u, y, b, names)), default=1 << 60)
                    loops = [y for y, _ in _walk(part) if y.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT)]
                    for y in loops:
                        if y.extent.start.offset < first < 1 << 60 and first <= y.extent.end.offset: first = y.extent.start.offset
                    for y, q in _walk(part):
                        if y.extent.start.offset >= first or y.kind not in (K.CALL_EXPR, K.MEMBER_REF_EXPR) or re.sub(r"\s+", "", u.text(y)) != t or _element(u, y) is None: continue
                        z = u.up(y)
                        if z is None or z.kind == K.MEMBER_REF_EXPR or z.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR, K.BINARY_OPERATOR) and (z.kind != K.BINARY_OPERATOR or u.op(z) == "=") and _strip(_kids(z)[0]).hash == y.hash: continue
                        if z.kind == K.VAR_DECL and z.type.kind == TK.LVALUEREFERENCE or z.kind == K.CALL_EXPR and z.referenced is not None and z.referenced.canonical.hash in u.defs and any(_strip(g).hash == y.hash and r.type.kind == TK.LVALUEREFERENCE for g, r in zip(z.get_arguments(), z.referenced.get_arguments())): continue
                        reads.append(y); w = y; v = u.up(w)
                        while v is not None and v.hash != part.hash and v.kind.is_expression():
                            if v.kind == K.CALL_EXPR and v.spelling == "operator[]" and len(list(v.get_arguments())) == 2 and _strip(list(v.get_arguments())[1]).extent.start.offset <= y.extent.start.offset or v.kind == K.BINARY_OPERATOR and u.op(v) in ("/", "%") and _kids(v)[1].extent.start.offset <= y.extent.start.offset: useful = True
                            w, v = v, u.up(v)
                if not useful: continue
                reads += [y for y, _ in _walk(cond) if y.hash != x.hash and y.kind == x.kind and re.sub(r"\s+", "", u.text(y)) == t and _element(u, y) is not None and (u.up(y) is None or u.up(y).kind != K.MEMBER_REF_EXPR)]
                v = fresh(u.src, "e"); a = s.extent.start.offset; T = re.sub(r"^const ", "", x.type.get_canonical().spelling)
                spans = {(y.extent.start.offset, y.extent.end.offset) for y in reads}
                hit = [(a, a, f"{T} {v} = {u.text(x)};\n{_indent_at(u.src, a)}")] + [(i, j, v) for i, j in sorted(spans)]; break
            if hit: break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "named_elements"): skip.add(s.extent.start.offset); continue
        n += 1
    return n


LIBRARY = ALGOS | {"count", "find", "accumulate", "min_element", "max_element", "inner_product", "distance", "binary_search", "equal", "stoi", "to_string", "back", "front"}
ARITH = re.compile(r"(?:unsigned )?(?:int|long|long long|short|char|bool)|signed char|float|double")


def _choice(e):
    """The value is another ?: (also in brackets)."""
    e = _strip(e)
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
    return e.kind == K.CONDITIONAL_OPERATOR


def choice_returns(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"?" not in u.src: return n
        for r, p in _walk(u.tu.cursor):
            if r.kind != K.RETURN_STMT or not _mine(r, path) or not _kids(r) or r.extent.start.offset in skip or p is None or p.kind not in (K.COMPOUND_STMT, K.IF_STMT) or u.fn(r) is None: continue
            c = _strip(_kids(r)[0])
            while c.kind == K.UNEXPOSED_EXPR and _kids(c): c = _strip(_kids(c)[0])
            if c.kind != K.CONDITIONAL_OPERATOR: continue
            t, a, b = _kids(c)
            if not any(_choice(k) for k in (a, b)) and not any(x.kind == K.CALL_EXPR and x.spelling in LIBRARY and x.referenced is not None and not _mine(x.referenced, path) for k in (a, b) for x, _ in _walk(k)): continue
            T = c.type.get_canonical().spelling.replace("const ", ""); f = u.fn(r).result_type.get_canonical().spelling.replace("const ", "")
            def val(k):
                w = _strip(k)
                while w.kind == K.UNEXPOSED_EXPR and _kids(w): w = _strip(_kids(w)[0])
                same = w.type.get_canonical().spelling.replace("const ", "") == T
                return u.text(k) if same or T == f else f"static_cast<{T}>({u.text(k)})"
            if not ARITH.fullmatch(T) and T != f: continue
            ind = _indent_at(u.src, r.extent.start.offset)
            hit = [(*_whole(u, r), f"{{ if ({u.text(t)}) {{ return {val(a)}; }}\n{ind}return {val(b)}; }}" if p.kind == K.IF_STMT else f"if ({u.text(t)}) {{ return {val(a)}; }}\n{ind}return {val(b)};")]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "choice_returns"): skip.add(r.extent.start.offset); continue
        n += 1
    return n


def read_ranges(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"for" not in u.src: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path): continue
        x = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None)
        if x is None or x.type.kind != TK.LVALUEREFERENCE or not x.type.get_pointee().get_canonical().is_const_qualified(): continue
        T = x.type.get_pointee().get_canonical().spelling.replace("const ", "")
        if not ARITH.fullmatch(T): continue
        a, b = x.extent.start.offset, x.location.offset + len(x.spelling)
        if re.fullmatch(rb"(?:const\s+)?[\w:]+(?:\s+\w+)?(?:\s+const)?\s*&\s*\w+", u.src[a:b]) and not any(y.kind == K.UNARY_OPERATOR and u.text(y).startswith("&") for y, _ in _walk(_kids(c)[-1])): edits.append((a, b, f"{T} {x.spelling}"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "read_ranges") else len(edits)


def letters_first(path, flags):
    n = 0; skip = set()
    text = lambda t: t.get_canonical().spelling.replace("const ", "").rstrip(" &") == "topstack::Str"
    def grows(u, s):
        """The statement s makes or changes a text, itself or in a function it calls."""
        return any(y.kind == K.CALL_EXPR and (y.spelling in ("operator+=", "append_int", "clear", "truncate", "pop_back", "operator+") and any(text(a.type) for a in y.get_arguments()) or text(y.type) or y.referenced is not None and y.referenced.canonical.hash in u.defs) for y, _ in _walk(s))
    def passes(u, s, names):
        """Reading something made of names before s instead of after it is the same, and s always goes on to what follows it."""
        todo = [(s, False)]
        while todo:
            y, inner = todo.pop()
            if y.kind in (K.RETURN_STMT, K.CONTINUE_STMT, K.CXX_THROW_EXPR, K.GOTO_STMT, K.LABEL_STMT, K.LAMBDA_EXPR) or y.kind == K.BREAK_STMT and not inner or y.kind == K.CALL_EXPR and y.spelling in ("abort", "exit"): return False
            if y.kind in (K.VAR_DECL, K.PARM_DECL) and y.canonical.hash in names: return False
            has = lambda e: any(w.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and w.referenced is not None and w.referenced.canonical.hash in names for w, _ in _walk(e))
            if y.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR, K.BINARY_OPERATOR) and _kids(y) and (y.kind != K.BINARY_OPERATOR or u.op(y) == "=") and (y.kind != K.UNARY_OPERATOR or re.match(r"\+\+|--|&|.*(?:\+\+|--)$", u.text(y), re.S)) and has(_kids(y)[0]): return False
            if y.kind == K.CALL_EXPR and y.referenced is not None:
                a = list(y.get_arguments())
                if y.spelling in ("operator+=", "operator=", "operator>>"):
                    if a and has(a[0]) or y.spelling == "operator>>" and has(y): return False
                elif _kids(y) and _strip(_kids(y)[0]).kind == K.MEMBER_REF_EXPR and y.spelling not in ("size", "empty", "write", "copy", "substr", "find") and _kids(_strip(_kids(y)[0])) and has(_kids(_strip(_kids(y)[0]))[0]): return False
                elif any(q.type.kind == TK.LVALUEREFERENCE and not q.type.get_pointee().get_canonical().is_const_qualified() and has(z) for z, q in zip(a, y.referenced.get_arguments())): return False
            todo += [(k, inner or y.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.SWITCH_STMT)) for k in _kids(y)]
        return True
    while n < 80:
        u = Unit(path, flags); hit = None
        if u.errs or b"topstack::Str" not in u.src: return n
        for x, _ in _walk(u.tu.cursor):
            if x.kind != K.CALL_EXPR or x.spelling != "operator[]" or not _mine(x, path) or u.fn(x) is None or x.type.get_canonical().spelling.replace("const ", "").rstrip(" &") != "char": continue
            s = u.stmt(x)
            if s is None or s.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.IF_STMT, K.CXX_FOR_RANGE_STMT, K.RETURN_STMT) or u.maybe(x, s) or not no_effects(x) or (u.text(x), s.extent.start.offset) in skip: continue
            a = list(x.get_arguments()); q = _strip(a[0]); blk = u.parent.get(nid(s))
            if not text(a[0].type) or q.kind != K.DECL_REF_EXPR or q.referenced is None or blk is None or blk.kind != K.COMPOUND_STMT: continue
            z = u.up(x)
            if z is not None and (z.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR, K.BINARY_OPERATOR) and (z.kind != K.BINARY_OPERATOR or u.op(z) == "=") and _strip(_kids(z)[0]).hash == x.hash): continue
            names = {y.referenced.canonical.hash for y, _ in _walk(x) if y.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and y.referenced is not None and y.referenced.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL)}
            ks = _kids(blk); i = next((i for i, k in enumerate(ks) if k.extent.start.offset == s.extent.start.offset), 0); j = i
            while j > 0 and i - j < 8 and passes(u, ks[j - 1], names): j -= 1
            while j < i and not grows(u, ks[j]): j += 1
            if j == i or not passes(u, s, names): continue
            v = fresh(u.src, "c"); o = ks[j].extent.start.offset; at = (u.text(x), s.extent.start.offset)
            hit = [(o, o, f"char {v} = {u.text(x)};\n{_indent_at(u.src, o)}"), (x.extent.start.offset, x.extent.end.offset, v)]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "letters_first"): skip.add(at); continue
        n += 1
    return n


BITS = """// the lowest n bits of x, as std::bitset shows them
static std::string topstack_bits(unsigned long long x, int n) {
    std::string s;
    int i = n - 1;
    while (i >= 0) {
        char c = '0';
        if (i < 64) { if (((x >> i) & 1ull) != 0ull) { c = '1'; } }
        s += c;
        i = i - 1;
    }
    return s;
}
"""


def _after_includes(src):
    ms = [m.end() for m in re.finditer(rb"^[ \t]*#[^\n]*\n", src, re.M)]
    return ms[-1] if ms else 0


def bits_text(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"bitset" not in u.src: return 0
    for c, _ in _walk(u.tu.cursor):
        if not _mine(c, path) or c.type.get_canonical().kind != TK.RECORD: continue
        m = re.fullmatch(r"(?:std\s*::\s*)?bitset\s*<\s*([^;(){}]+?)\s*>\s*[({]\s*(.+?)\s*[)}]", u.text(c).strip(), re.S)
        if not m or not re.match(r"std::bitset<\d+>", c.type.get_canonical().spelling) or c.kind == K.VAR_DECL or any(a <= c.extent.start.offset < b for a, b, _ in edits): continue
        a = next((k for k, _ in _walk(c) if k.kind.is_expression() and u.text(k).strip() == m[2]), None)
        if a is None or a.type.get_canonical().kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.UCHAR, TK.CHAR_S, TK.USHORT, TK.SHORT): continue
        p = u.up(c)
        while p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR: p = u.up(p)
        new = f"topstack_bits(static_cast<unsigned long long>({m[2]}), {re.match(r'std::bitset<([0-9]+)>', c.type.get_canonical().spelling)[1]})"
        if p is not None and p.kind == K.CALL_EXPR and p.spelling == "operator<<" and "basic_ostream" in p.type.get_canonical().spelling: edits.append((c.extent.start.offset, c.extent.end.offset, new))
        elif p is not None and p.kind == K.MEMBER_REF_EXPR and p.spelling == "to_string" and u.up(p) is not None and u.up(p).kind == K.CALL_EXPR and re.search(r"to_string\s*(?:<[^()]*>)?\s*\(\s*\)$", u.text(u.up(p)).strip()): edits.append((c.extent.start.offset, u.up(p).extent.end.offset, new))
    if not edits: return 0
    if b"topstack_bits(" not in u.src: o = _after_includes(u.src); edits.append((o, o, ("" if b"#include <string>" in u.src else "#include <string>\n") + BITS))
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "bits_text") else len(edits)


def bitsets(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or b"bitset" not in u.src: return n
        for d, p in _walk(u.tu.cursor):
            t = re.fullmatch(r"std::bitset<(\d+)>", d.type.get_canonical().spelling) if d.kind == K.VAR_DECL and _mine(d, path) else None
            if not t or d.extent.start.offset in skip or p is None or p.kind == K.DECL_STMT and len(_kids(p)) != 1 or not re.fullmatch(rf"(?:static\s+)?(?:std\s*::\s*)?bitset\s*<[^<>]*>\s+{d.spelling}\s*(?:\{{\s*\}}|=\s*\{{\s*\}}|\(\s*\))?", u.text(d).strip()): continue
            N = int(t[1]); x = d.spelling
            if N > 50_000_000: continue
            eds, ok = [], True; a = d.extent.start.offset
            eds.append((a, d.extent.end.offset, ("static " if re.match(r"static\b", u.text(d)) else "") + f"std::vector<bool> {x}({N}, false)"))
            for c, _ in _walk(u.tu.cursor):
                if c.kind != K.DECL_REF_EXPR or not _mine(c, path) or c.referenced is None or c.referenced.canonical.hash != d.canonical.hash: continue
                q = u.up(c)
                if q is not None and q.kind == K.CALL_EXPR and q.spelling == "operator[]": continue
                z = u.up(q) if q is not None and q.kind == K.MEMBER_REF_EXPR else None
                if z is None or z.kind != K.CALL_EXPR: ok = False; break
                w = q.spelling; b = [u.text(k) for k in z.get_arguments() if u.text(k)]; whole = u.is_stmt(z); alone = whole or u.up(z) is not None and u.up(z).kind in (K.FOR_STMT, K.WHILE_STMT, K.IF_STMT, K.CASE_STMT, K.DEFAULT_STMT); i = fresh(u.src, "i") + f"_{len(eds)}"; s0, s1 = z.extent.start.offset, z.extent.end.offset
                every = lambda e: f"for (int {i} = 0; {i} < {N}; {i}++) {{ {x}[{i}] = {e}; }}"
                if w == "size": eds.append((s0, s1, f"{N}ul"))
                elif w == "test" and len(b) == 1: eds.append((s0, s1, f"{x}[{b[0]}]"))
                elif whole and w in ("set", "reset", "flip") and not b: eds.append((*_whole(u, z), every({"set": "true", "reset": "false"}.get(w, f"!{x}[{i}]"))))
                elif alone and w in ("set", "reset", "flip") and 0 < len(b) <= (2 if w == "set" else 1): eds.append((s0, s1, f"{x}[{b[0]}] = " + ("true" if w == "set" and len(b) == 1 else b[1] if len(b) == 2 else "false" if w == "reset" else f"!{x}[{b[0]}]")))
                elif w in ("count", "any", "none", "all") and not b and u.stmt(z) is not None and not u.maybe(z, u.stmt(z)):
                    o = u.stmt(z).extent.start.offset; k = i + "_k"
                    eds += [(o, o, f"unsigned long {k} = 0;\n{_indent_at(u.src, o)}for (int {i} = 0; {i} < {N}; {i}++) {{ if ({x}[{i}]) {{ {k}++; }} }}\n{_indent_at(u.src, o)}"), (s0, s1, {"count": k, "any": f"({k} != 0)", "none": f"({k} == 0)", "all": f"({k} == {N}ul)"}[w])]
                else: ok = False; break
            if not ok: continue
            if b"#include <vector>" not in u.src: eds.append((0, 0, "#include <vector>\n"))
            hit = eds; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "bitsets"): skip.add(d.extent.start.offset); continue
        n += 1
    return n


def first_tables(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\b(?:map|set|list|deque)\b", u.src): return n
        for d, p in _walk(u.tu.cursor):
            if d.kind not in (K.VAR_DECL, K.FIELD_DECL) or not _mine(d, path) or d.extent.start.offset in skip or d.type.kind == TK.LVALUEREFERENCE or "auto" in u.text(d).split("=")[0]: continue
            t = d.type.get_canonical(); m = OTHER.match(t.spelling)
            if not m: continue
            a = d.location.offset + len(d.spelling); init = u.src[a:d.extent.end.offset].decode(errors="replace").strip()
            if not init: continue
            if re.fullmatch(r"(?:=\s*)?\{\s*\}|\(\s*\)", init): hit = [(a, d.extent.end.offset, "")]; break
            if d.kind != K.VAR_DECL or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT or re.search(r"\bstatic\b", u.text(p)): continue
            ind = _indent_at(u.src, p.extent.start.offset); T = re.sub(r"^const\s+", "", u.src[d.extent.start.offset:a].decode(errors="replace"))
            c = re.fullmatch(r"=\s*([\w.>-]+)|[({]\s*([\w.>-]+)\s*[)}]", init); e = fresh(u.src, "e")
            if c:
                x = c[1] or c[2]; o = next((k for k, _ in _walk(d) if k.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and u.text(k).strip() == x), None)
                if o is None or o.type.get_canonical().spelling.replace("const ", "") != t.spelling.replace("const ", "") or m[1] in ("list", "deque", "forward_list"): continue
                body = f"{d.spelling}[{e}.first] = {e}.second;" if m[1] == "map" and "multimap" not in t.spelling else f"{d.spelling}.insert({e});"
                hit = [(*_whole(u, p), f"{T};\n{ind}for (const auto& {e} : {x}) {{ {body} }}")]; break
            r = re.fullmatch(r"[({]\s*(\w+)\s*,\s*(\w+)\s*\+\s*([\w ()/*]+?)\s*[)}]", init) or re.fullmatch(r"[({]\s*std::begin\((\w+)\)\s*,\s*std::end\((\w+)\)()\s*[)}]", init)
            if r and r[1] == r[2] and m[1] in ("set", "list", "deque"):
                i = fresh(u.src, "i"); N = r[3] or f"sizeof({r[1]}) / sizeof({r[1]}[0])"
                hit = [(*_whole(u, p), f"{T};\n{ind}for (int {i} = 0; {i} < static_cast<int>({N}); {i}++) {{ {d.spelling}.{'insert' if m[1] == 'set' else 'push_back'}({r[1]}[{i}]); }}")]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "first_tables"): skip.add(d.extent.start.offset); continue
        n += 1
    return n


def braced_rows(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"vector" not in u.src: return 0
    form = r"=?\s*\{\s*([^{},]+?)\s*,\s*((?:std\s*::\s*)?vector\s*<[^<>{}]*>\s*[({][^{}]*[)}])\s*\}"
    for c, _ in _walk(u.tu.cursor):
        if not _mine(c, path) or not re.fullmatch(r"std::vector<std::vector<[^<>]*>>", c.type.get_canonical().spelling.replace("&", "").strip()): continue
        if c.kind == K.VAR_DECL:
            a = c.location.offset + len(c.spelling); m = re.fullmatch(form, u.src[a:c.extent.end.offset].decode(errors="replace").strip(), re.S)
            if m and "vector" not in m[1]: edits.append((a, c.extent.end.offset, f"({m[1]}, {m[2]})"))
        elif c.kind == K.CALL_EXPR and c.spelling == "operator=" and u.is_stmt(c):
            m = re.fullmatch(r"([\w.>-]+)\s*" + form.replace("=?", "=", 1), u.text(c).strip(), re.S)
            if m and "vector" not in m[2] and not re.search(rf"\b{re.escape(m[1])}\b", m[2] + m[3]): edits.append((c.extent.start.offset, c.extent.end.offset, f"{m[1]}.assign({m[2]}, {m[3]})"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "braced_rows") else len(edits)

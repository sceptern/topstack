"""V100: the uses of std::vector and std::string that most often kept one from becoming a GrowBuf or a Str, each written as the plain loop it stands for.
Chosen by counting them in 77 programs drawn for it (study100).

    x = {};  x = {a, b};                              x.clear(); x.push_back(a); x.push_back(b);
    x = std::vector<T>(y.begin(), y.begin() + n);     x.clear(); for (...) x.push_back(y[i]);          (x = its own first n: a resize)
    std::vector<T> x(p, p + n);                       std::vector<T> x; for (...) x.push_back(p[i]);
    std::vector<T> x = s.field;                       std::vector<T> x; x = s.field;
    auto x = std::vector<T>({a, b});                  std::vector<T> x = {a, b};
    x.insert(x.begin() + k, v);  x.erase(x.begin() + k);      the later elements move by one
    x.insert(x.end(), y.begin(), y.end());            for (...) x.push_back(y[i]);
    std::transform(v.begin(), v.end(), w.begin(), f); for (...) w[i] = ...;     (std::back_inserter(w): w.push_back(...))
    std::copy, std::erase_if, std::binary_search, std::for_each with a function
    void f(std::vector<int> a)                        void f(const std::vector<int>& a_in) { std::vector<int> a; a = a_in;
    s.append(n, c);  s.append(t);  s.append(t, k);  std::string(n, c)
    for (const char& c : s)                           for (char c : s)
    s.find_first_of('B')                              s.find('B')

    std::gcd, std::lcm                                functions of the program (`gcds`)
    times(a, Frac(1, 2)).minus(b)                     each object made on the way gets a name (`named_temps`)
    const Rational ZERO(0, 1);                        for the whole file: each function that reads it makes its own (`const_objects`)
    cout << p << f(p);                                cout << p; cout << f(p);      where f can change something or print (`split_prints`)

What does not compile afterwards is undone."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine, _strip, _semi_end
from array_rewrites import Unit, _whole, fresh, refused, no_effects, nid, FUNC
from algos import _lambda

TK = cl.TypeKind
PLACE = r"(?:this->)?\w+(?:\.\w+)*"


def _vec(t):
    """The element's spelling if t is a std::vector (or a reference to one) of something other than bool."""
    t = t.get_canonical()
    if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): t = t.get_pointee().get_canonical()
    m = re.fullmatch(r"(?:const )?std::vector<(.*)>", t.spelling)
    if not m or t.get_num_template_arguments() < 1 or m[1] == "bool": return None
    e = t.get_template_argument_type(0).spelling
    e = re.sub(r", std::(?:allocator|char_traits)<(?:[^<>]|<[^<>]*>)*>", "", e)
    return "std::string" if e.startswith(("std::basic_string<char", "std::string")) else e


def _str(t):
    t = t.get_canonical()
    if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): t = t.get_pointee().get_canonical()
    return re.sub(r"\bconst\b\s*", "", t.spelling).startswith("std::basic_string<char")


def _sq(s): return re.sub(r"\s+", "", s)


def _side(u, e):
    """(container, position) of `v.begin() + k`, `v.end() - 1`, `std::begin(v)`; the position is text, with `$n` for the size."""
    t = u.text(_strip(e)).strip()
    m = re.fullmatch(rf"({PLACE})\s*\.\s*c?(begin|end)\s*\(\s*\)\s*(?:([-+])\s*(.+))?", t, re.S) or re.fullmatch(rf"()std::c?(begin|end)\(\s*({PLACE})\s*\)()", t)
    if not m: return None
    if m[1] == "": return m[3], "0" if m[2] == "begin" else "$n"
    if m[4] is not None and re.search(r"[<>=?]|\b(?:begin|end)\s*\(", m[4]): return None
    first = "0" if m[2] == "begin" else "$n"
    if m[4] is None: return m[1], first
    k = m[4].strip(); k = k if re.fullmatch(r"\w+", k) else f"({k})"
    return m[1], (k if first == "0" and m[3] == "+" else f"{first} {m[3]} {k}")


def _span(u, a, b):
    """(source, from, to) of two iterators into one vector or string, or of `p, p + n`; to may hold `$n`."""
    x, y = _side(u, a), _side(u, b)
    if x and y: return (x[0], x[1], y[1]) if _sq(x[0]) == _sq(y[0]) else None
    t, w = u.text(a).strip(), u.text(b).strip()
    m = re.fullmatch(rf"{re.escape(t)}\s*\+\s*(.+)", w, re.S)
    if re.fullmatch(r"\w+", t) and m and _strip(a).type.get_canonical().kind in (TK.POINTER, TK.CONSTANTARRAY): return t, "0", m[1] if re.fullmatch(r"\w+", m[1]) else f"({m[1]})"
    return None


def _size(v, t): return t.replace("$n", f"static_cast<int>({v}.size())")


def _parts(e):
    """The elements of a braced list, or None."""
    e = _strip(e)
    while e.kind in (K.CALL_EXPR, K.UNEXPOSED_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) and len([k for k in _kids(e) if k.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF)]) == 1:
        e = _strip([k for k in _kids(e) if k.kind not in (K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF)][0])
    return _kids(e) if e.kind == K.INIT_LIST_EXPR else None


def _int(t): return t if re.fullmatch(r"\d+", t) or re.fullmatch(r"static_cast<int>\([^()]*\(\)\)", t) else f"static_cast<int>({t})"


def _loop(u, i, a, b, body): return f"for (int {i} = {_int(a)}; {i} < {_int(b)}; {i}++) {{ {body} }}"


def _filled(u, x, e, ind):
    """Statements that give the empty vector x the value e (a braced list or a range), or None."""
    t = u.text(e).strip()
    m = re.fullmatch(r"(?:std::vector\s*<.*?>\s*)?(?:\{\s*\}|\(\s*\))", t, re.S)
    if m: return []
    args = _parts(e)
    if args is None and t.startswith("{"):                                          # V102: `x = {v.begin(), v.end()}`: a range in braces
        z = next((list(k.get_arguments()) for k, _ in _walk(e) if k.kind == K.CALL_EXPR and k.spelling == "vector" and len(list(k.get_arguments())) >= 2), [])[:2]
        if len(z) == 2 and _span(u, *z): args = z
    r = next((k for k, _ in _walk(e) if k.kind == K.CALL_EXPR and re.match(r"std::vector\s*<", u.text(k)) and len(list(k.get_arguments())) >= 2), None)
    span = _span(u, *list(r.get_arguments())[:2]) if r is not None else _span(u, *args) if args and len(args) == 2 else None
    if span:
        if _sq(span[0]) == _sq(x): return None
        i = fresh(u.src, "i"); return [_loop(u, i, _size(span[0], span[1]), _size(span[0], span[2]), f"{x}.push_back({span[0]}[{i}]);")]
    if args is None or len(args) > 40 or r is not None: return None
    if any(a.kind == K.INIT_LIST_EXPR or not no_effects(a) or re.search(rf"\b{re.escape(x.split('.')[0])}\b", u.text(a)) for a in args): return None
    return [f"{x}.push_back({u.text(a)});" for a in args]


def _call(u, c):
    a = list(c.get_arguments()); w = c.spelling; st = u.stmt(c)
    if st is None or u.maybe(c, st): return None
    s0 = st.extent.start.offset; ind = _indent_at(u.src, s0); whole = u.is_stmt(c)
    own = _kids(c)[0] if _kids(c) else None
    obj = _kids(own)[0] if own is not None and own.kind == K.MEMBER_REF_EXPR and _kids(own) else None
    x = u.text(obj).strip() if obj is not None else None
    T = _vec(obj.type) if obj is not None else None
    if x is not None and not re.fullmatch(PLACE, x): return None
    nl = "\n" + ind
    if w == "operator()" and re.match(r"std::ranges::(copy|sort|reverse|for_each)\s*\(", u.text(c)):      # an object of the library, called: its first argument is itself
        k = re.match(r"std::ranges::(\w+)", u.text(c))[1]; a = [z for z in a if z.extent.start.offset > c.extent.start.offset and z.extent.end.offset < c.extent.end.offset]
        if k == "copy": w = "copy"
        elif whole and len(a) in (1, 2) and _vec(a[0].type) and re.fullmatch(PLACE, u.text(a[0]).strip()):
            v = u.text(a[0]).strip(); return [(*_whole(u, c), f"std::{k}({v}.begin(), {v}.end(){', ' + u.text(a[1]) if len(a) == 2 else ''});")]
        else: return None
    if w == "operator=" and whole and len(a) == 2:
        x, T = u.text(a[0]).strip(), _vec(a[0].type)
        if T is None or not re.fullmatch(PLACE, x): return None
        t = u.text(a[1]).strip()
        if re.fullmatch(PLACE, t): return None
        sp = next((k for k, _ in _walk(a[1]) if k.kind == K.CALL_EXPR and len(list(k.get_arguments())) >= 2 and re.match(r"std::vector\s*<", u.text(k))), None)
        s = _span(u, *list(sp.get_arguments())[:2]) if sp is not None else None
        if s and _sq(s[0]) == _sq(x) and s[1] == "0": return [(*_whole(u, c), f"{x}.resize({_size(x, s[2])});")]
        f = _filled(u, x, a[1], ind)
        return None if f is None else [(*_whole(u, c), nl.join([f"{x}.clear();"] + f))]
    if w == "insert" and T and whole and len(a) == 2:
        p = _side(u, a[0])
        if p is None or _sq(p[0]) != _sq(x): return None
        if p[1] == "$n": return [(*_whole(u, c), f"{x}.push_back({u.text(a[1])});")]
        t, i, k = fresh(u.src, "t"), fresh(u.src, "i"), fresh(u.src, "k")
        return [(*_whole(u, c), f"{T} {t} = {u.text(a[1])};{nl}int {k} = {_int(_size(x, p[1]))};{nl}{x}.push_back({t});{nl}"
                                f"int {i} = static_cast<int>({x}.size()) - 1;{nl}while ({i} > {k}) {{ {x}[{i}] = {x}[{i} - 1]; {i}--; }}{nl}{x}[{k}] = {t};")]
    if w == "insert" and T and whole and len(a) == 3:
        p, s = _side(u, a[0]), _span(u, a[1], a[2])
        if p is None or p[1] != "$n" or _sq(p[0]) != _sq(x) or s is None or _sq(s[0]) == _sq(x): return None
        i = fresh(u.src, "i"); return [(*_whole(u, c), _loop(u, i, _size(s[0], s[1]), _size(s[0], s[2]), f"{x}.push_back({s[0]}[{i}]);"))]
    if w == "assign" and T and whole and len(a) == 2 and (s := _span(u, a[0], a[1])) and _sq(s[0]) != _sq(x):                        # V104
        i = fresh(u.src, "i"); return [(*_whole(u, c), f"{x}.clear();{nl}" + _loop(u, i, _size(s[0], s[1]), _size(s[0], s[2]), f"{x}.push_back({s[0]}[{i}]);"))]
    if w == "erase" and T and whole and len(a) == 1:
        p = _side(u, a[0])
        if p is None or _sq(p[0]) != _sq(x) or p[1] == "$n": return None
        if _sq(p[1]) == "$n-1": return [(*_whole(u, c), f"{x}.pop_back();")]
        i = fresh(u.src, "i"); n = f"static_cast<int>({x}.size())"
        return [(*_whole(u, c), f"for (int {i} = {_int(_size(x, p[1]))}; {i} < {n} - 1; {i}++) {{ {x}[{i}] = {x}[{i} + 1]; }}{nl}{x}.pop_back();")]
    if w == "append" and obj is not None and _str(obj.type) and whole:
        if len(a) == 1: return [(*_whole(u, c), f"{x} += {u.text(a[0])};")]
        if len(a) == 2 and a[0].type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG) and no_effects(a[1]):
            i, n = fresh(u.src, "i"), fresh(u.src, "n"); return [(*_whole(u, c), f"int {n} = static_cast<int>({u.text(a[0])});{nl}for (int {i} = 0; {i} < {n}; {i}++) {{ {x} += {u.text(a[1])}; }}")]
        if len(a) == 3 and _str(a[0].type) and re.fullmatch(PLACE, u.text(a[0]).strip()): return [(*_whole(u, c), f"{x} += {u.text(a[0])}.substr({u.text(a[1])}, {u.text(a[2])});")]
        return None
    if w == "append" and obj is not None and _str(obj.type): return None
    if w == "find_first_of" and obj is not None and _str(obj.type) and a and a[0].type.get_canonical().kind in (TK.CHAR_S, TK.SCHAR):
        q = own.extent.end.offset; return [(q - len("find_first_of"), q, "find")] if u.src[q - 13:q] == b"find_first_of" else None
    if c.referenced is None or w != "copy" and "::" in u.text(c).split("(")[0].replace("std::ranges::", "").replace("std::", ""): return None
    if w in ("transform", "copy") and whole and len(a) == (4 if w == "transform" else 3):
        s = _span(u, a[0], a[1])
        if s is None or (s[1], s[2]) != ("0", "$n") and w == "transform" and s[1] != "0": return None
        o, m = _side(u, a[2]), re.fullmatch(rf"std::back_inserter\(\s*({PLACE})\s*\)", u.text(a[2]).strip())
        if m is None and (o is None or o[1] != "0"): return None
        if m and _sq(m[1]) == _sq(s[0]): return None
        i = fresh(u.src, "i"); to = lambda e: f"{m[1]}.push_back({e});" if m else f"{o[0]}[{i}] = {e};"
        if m is None and s[1] != "0": return None
        if w == "copy": return [(*_whole(u, c), _loop(u, i, _size(s[0], s[1]), _size(s[0], s[2]), to(f"{s[0]}[{i}]")))]
        L = _lambda(u, a[3])
        if L is None or len(L[0]) != 1: return None
        b = re.fullmatch(r"(.*?)\breturn\s+([^;]*?)\s*;\s*", L[2], re.S)
        if not b or re.search(r"\breturn\b", b[1]): return None
        return [(*_whole(u, c), _loop(u, i, "0", _size(s[0], s[2]), f"{L[1][0]} {L[0][0]} = {s[0]}[{i}]; {b[1].strip()} {to(b[2])}".replace("  ", " ")))]
    if w in ("set_intersection", "set_union", "set_difference", "set_symmetric_difference", "merge") and whole and len(a) == 5:      # V102: two sorted vectors, read side by side
        s, t = _span(u, a[0], a[1]), _span(u, a[2], a[3]); m = re.fullmatch(rf"std::back_inserter\(\s*({PLACE})\s*\)", u.text(a[4]).strip())
        if s is None or t is None or m is None or _sq(m[1]) in (_sq(s[0]), _sq(t[0])): return None
        i, j, n, k = (fresh(u.src, x) for x in ("i", "j", "n", "m")); A, B, r = s[0], t[0], m[1]
        one, two = (lambda x: f"{r}.push_back({A}[{i}]); " if x else "")(w != "set_intersection"), (lambda x: f"{r}.push_back({B}[{j}]); " if x else "")(w in ("set_union", "set_symmetric_difference", "merge"))
        both = f"{r}.push_back({A}[{i}]); {i}++;" + ("" if w == "merge" else f" {j}++;") if w in ("set_intersection", "set_union", "merge") else f"{i}++; {j}++;"
        out = (f"int {i} = {_int(_size(A, s[1]))};{nl}int {j} = {_int(_size(B, t[1]))};{nl}int {n} = {_int(_size(A, s[2]))};{nl}int {k} = {_int(_size(B, t[2]))};{nl}"
               f"while ({i} < {n} && {j} < {k}) {{ if ({A}[{i}] < {B}[{j}]) {{ {one}{i}++; }} else if ({B}[{j}] < {A}[{i}]) {{ {two}{j}++; }} else {{ {both} }} }}")
        if one: out += f"{nl}while ({i} < {n}) {{ {one}{i}++; }}"
        if two: out += f"{nl}while ({j} < {k}) {{ {two}{j}++; }}"
        return [(*_whole(u, c), out)]
    if w == "for_each" and whole and len(a) == 3:
        s = _span(u, a[0], a[1]); f = _strip(a[2])
        if s is None or f.kind != K.DECL_REF_EXPR or f.referenced is None or f.referenced.kind != K.FUNCTION_DECL: return None
        i = fresh(u.src, "i"); return [(*_whole(u, c), _loop(u, i, _size(s[0], s[1]), _size(s[0], s[2]), f"{u.text(f)}({s[0]}[{i}]);"))]
    if w == "erase_if" and whole and len(a) == 2 and _vec(a[0].type) and re.fullmatch(PLACE, u.text(a[0]).strip()):
        v = u.text(a[0]).strip(); return [(*_whole(u, c), f"{v}.erase(std::remove_if({v}.begin(), {v}.end(), {u.text(a[1])}), {v}.end());")]
    if w == "binary_search" and len(a) == 3 and no_effects(a[2]):
        s = _span(u, a[0], a[1])
        if s is None: return None
        r, l, h, m = (fresh(u.src, k) for k in ("r", "lo", "hi", "mid")); v = u.text(a[2])
        return [(s0, s0, f"int {l} = {_int(_size(s[0], s[1]))};{nl}int {h} = {_int(_size(s[0], s[2]))};{nl}int {r} = {h};{nl}"
                         f"while ({l} < {h}) {{ int {m} = {l} + ({h} - {l}) / 2; if ({s[0]}[{m}] < {v}) {{ {l} = {m} + 1; }} else {{ {h} = {m}; }} }}{nl}"),
                (c.extent.start.offset, c.extent.end.offset, f"({l} < {r} && !({v} < {s[0]}[{l}]))")]
    return None


def _decl(u, d):
    """A declaration of a vector whose start has another form."""
    p = u.parent.get(nid(d))
    if _str(d.type) and d.type.kind not in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) and p is not None and p.kind == K.DECL_STMT and len(_kids(p)) == 1 and u.up(p) is not None and u.up(p).kind == K.COMPOUND_STMT and not re.search(r"\b(?:static|const)\b", u.text(p)):
        c = next((k for k, _ in _walk(d) if k.kind == K.CALL_EXPR and k.spelling == "basic_string" and len([z for z in k.get_arguments() if u.text(z)]) == 2), None)      # V102: `std::string s(n, c);`
        a = [z for z in c.get_arguments() if u.text(z)] if c is not None else []
        if len(a) == 2 and re.match(rf"(?:std::)?string\s+{d.spelling}\s*\(", u.text(d)) and a[0].type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG) and a[1].type.get_canonical().kind in (TK.CHAR_S, TK.INT) and no_effects(a[1]):
            i, n = fresh(u.src, "i"), fresh(u.src, "n"); nl = "\n" + _indent_at(u.src, p.extent.start.offset)
            return [(*_whole(u, p), f"std::string {d.spelling};{nl}int {n} = static_cast<int>({u.text(a[0])});{nl}for (int {i} = 0; {i} < {n}; {i}++) {{ {d.spelling} += static_cast<char>({u.text(a[1])}); }}")]
    T = _vec(d.type)
    if T is None or d.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: return None
    t = u.text(d); ind = _indent_at(u.src, p.extent.start.offset); nl = "\n" + ind
    if re.search(r"\b(?:static|constexpr)\b", u.text(p)) or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT: return None
    m = re.fullmatch(rf"(?:const\s+)?auto\s+{d.spelling}\s*=\s*std::vector\s*<.*?>\s*\(?\s*(\{{.*\}})\s*\)?", t, re.S)
    if m: return [(d.extent.start.offset, d.extent.end.offset, f"std::vector<{T}> {d.spelling} = {m[1]}")]
    m = re.search(rf"\b{d.spelling}\s*=\s*({PLACE})$", t)
    if m and "." in m[1] or m and m[1].endswith("_") or m and re.fullmatch(r"\w+", m[1]) and any(k.kind == K.MEMBER_REF_EXPR for k, _ in _walk(d)):
        if m[1] == d.spelling: return None
        return [(d.extent.start.offset, d.extent.end.offset, f"std::vector<{T}> {d.spelling};{nl}{d.spelling} = {m[1]}")]
    m = re.fullmatch(rf"(?:const\s+)?(?:auto|[\w:<>, ]+?)\s+{d.spelling}\s*[({{]\s*({PLACE})\s*[)}}]", t)                  # V104: `std::vector<T> x(y);` of another vector
    if m and any(k.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _vec(k.type) == T and u.text(k).strip() == m[1] for k, _ in _walk(d)): return [(d.extent.start.offset, d.extent.end.offset, f"std::vector<{T}> {d.spelling};{nl}{d.spelling} = {m[1]}")]
    c = next((k for k, _ in _walk(d) if k.kind == K.CALL_EXPR and len(list(k.get_arguments())) >= 2 and k.spelling == "vector"), None)
    s = _span(u, *list(c.get_arguments())[:2]) if c is not None and "{" not in t else None
    if s is None and (m := re.search(rf"\b{d.spelling}\s*(?:=\s*)?\{{([^{{}},]*),([^{{}},]*)\}}$", t)):      # `= { v.begin(), v.begin() + 9 }`: two iterators are a range in braces too
        ab = [k for k, _ in _walk(d) if k.kind == K.CALL_EXPR and u.text(k).strip() in (m[1].strip(), m[2].strip())]
        ab = [next((k for k in ab if u.text(k).strip() == m[j].strip()), None) for j in (1, 2)]
        if all(k is not None and _side(u, k) for k in ab): s = _span(u, *ab)
    if s is None: return None
    i = fresh(u.src, "i")
    return [(*_whole(u, p), f"std::vector<{T}> {d.spelling};{nl}" + _loop(u, i, _size(s[0], s[1]), _size(s[0], s[2]), f"{d.spelling}.push_back({s[0]}[{i}]);"))]


def _filled_string(u, c):
    """std::string(n, 'c') in a statement, and `std::string s(n, 'c');`."""
    a = list(c.get_arguments()); st = u.stmt(c)
    if st is None or u.maybe(c, st) or len(a) < 2 or not _str(c.type): return None
    if not no_effects(a[1]): return None
    kinds = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.CHAR_S)
    if a[0].type.get_canonical().kind not in kinds[:4] or a[1].type.get_canonical().kind not in kinds or not re.match(r"std::string\s*[({]", u.text(c)): return None
    s0 = st.extent.start.offset; ind = _indent_at(u.src, s0); t, i, n = (fresh(u.src, k) for k in ("run", "i", "n"))
    if c.extent.start.offset == s0: return None
    return [(s0, s0, f"std::string {t};\n{ind}int {n} = static_cast<int>({u.text(a[0])});\n{ind}for (int {i} = 0; {i} < {n}; {i}++) {{ {t} += static_cast<char>({u.text(a[1])}); }}\n{ind}"), (c.extent.start.offset, c.extent.end.offset, t)]


def container_forms(path, flags):
    n = 0; skip = set()
    while n < 80:
        u = Unit(path, flags)
        if u.errs or not re.search(rb"\b(?:vector|string)\b", u.src): return n
        hit = at = None
        for c, _ in _walk(u.tu.cursor):
            if not _mine(c, path) or (c.kind.value, c.extent.start.offset) in skip or u.fn(c) is None: continue
            if c.kind == K.CALL_EXPR and not (c.referenced is not None and _mine(c.referenced, path)):
                hit = _filled_string(u, c) if c.spelling == "basic_string" else _call(u, c)
            elif c.kind == K.VAR_DECL: hit = _decl(u, c)
            at = (c.kind.value, c.extent.start.offset)
            if hit: break
            if c.kind in (K.CALL_EXPR, K.VAR_DECL): skip.add(at)
        if not hit: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "container_forms"): skip.add(at); continue
        n += 1; skip.clear()
    return n


def value_vectors(path, flags, late=True):
    """`void f(std::vector<int> a)` is `void f(const std::vector<int>& a_in)` that starts with its own copy. The early call leaves one that f only reads:
    the passes in between can often hand over the caller's own, with no copy."""
    from common_forms import _only_read
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags)
        if u.errs or b"vector" not in u.src: return n
        hit = None
        for f in u.fns:
            if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling == "main" or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
            for j, q in enumerate(f.get_arguments()):
                T = _vec(q.type)
                if T is None or q.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) or not q.spelling or (f.spelling, q.spelling) in skip or "=" in u.text(q) or "auto" in u.text(q): continue
                if not late and _only_read(u.tu, q, path): continue
                h = f.canonical.hash
                decls = [d for d, _ in _walk(u.tu.cursor) if d.kind == f.kind and d.canonical.hash == h and _mine(d, path)]
                uses = [(x, u.up(x)) for x, _ in _walk(u.tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == h]
                if any(p is None or p.kind != K.CALL_EXPR or p.referenced is None or p.referenced.canonical.hash != h for _, p in uses): continue
                name = fresh(u.src, q.spelling + "_in"); body = next((k for k in _kids(f) if k.kind == K.COMPOUND_STMT), None)
                if body is None: continue
                b = body.extent.start.offset + 1; hit = [(b, b, f"\n    std::vector<{T}> {q.spelling};\n    {q.spelling} = {name};")]
                for d in {d.extent.start.offset: d for d in decls}.values():
                    z = list(d.get_arguments())[j]; hit.append((z.extent.start.offset, z.extent.end.offset, f"const std::vector<{T}>& {name}"))
                skip.add((f.spelling, q.spelling)); break
            if hit: break
        if not hit: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "value_vectors"): continue
        n += 1
    return n


def early_value_vectors(path, flags): return value_vectors(path, flags, late=False)


def char_loops(path, flags):
    """`for (const char& c : s)` over a string is `for (char c : s)`."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path): continue
        d = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None)
        if d is None: continue
        t = d.type.get_canonical()
        if t.kind == TK.LVALUEREFERENCE and t.get_pointee().is_const_qualified() and t.get_pointee().get_canonical().kind in (TK.CHAR_S, TK.CHAR_U) or t.kind == TK.CHAR_S and t.is_const_qualified():
            m = re.match(rb"(?:const\s+(?:char|auto)\s*&?|(?:char|auto)\s+const\s*&?)\s*(\w+)", u.src[d.extent.start.offset:])
            if m and m[1].decode() == d.spelling: edits.append((d.extent.start.offset, d.extent.start.offset + m.end(), f"char {d.spelling}"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "char_loops") else len(edits)


def _made(u, c):
    """c makes an object of one of the program's structs that has no name yet: `Frac(1, 2)`, or a call that returns one by value."""
    t = c.type.get_canonical()
    if t.kind != TK.RECORD or not _mine(t.get_declaration(), u.path) or c.kind not in (K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR): return False
    r = c.referenced
    if c.kind == K.CALL_EXPR and r is not None and r.kind in (K.CXX_METHOD, K.FUNCTION_DECL, K.CONVERSION_FUNCTION): return r.result_type.get_canonical().kind == TK.RECORD
    return u.src[c.extent.start.offset:c.extent.end.offset].rstrip()[-1:] in (b")", b"}") and re.match(rb"(?:\w+::)*\w+\s*[({]", u.src[c.extent.start.offset:]) is not None


QUIET = {"find_first_of", "find_first_not_of", "find_last_of", "find_last_not_of", "rfind", "find", "substr", "compare", "operator<=>", "operator<", "operator>", "operator<=", "operator>=", "operator==", "operator!=", "compare", "length", "to_string", "abs", "fabs", "sqrt", "pow", "floor", "ceil", "round", "min", "max", "gcd", "size", "length", "empty", "sin", "cos", "tan", "exp", "log", "operator[]", "at"}


def _quiet(u, c, deep=0, seen=()):
    """Everything called in c only works out a value: constructors and const methods or functions of the program that take their arguments by value or
    const reference, write only their own locals, and call nothing else."""
    if deep > 6: return False
    for z, _ in _walk(c):
        if z.kind in (K.CXX_NEW_EXPR, K.CXX_DELETE_EXPR, K.CXX_THROW_EXPR, K.LAMBDA_EXPR): return False
        if z.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR) and (z.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or z.kind == K.BINARY_OPERATOR and u.op(z) == "=" or z.kind == K.UNARY_OPERATOR and re.match(r"(?:\+\+|--)|.*(?:\+\+|--)$", u.text(z), re.S)):
            to = _strip(_kids(z)[0])
            if to.kind == K.MEMBER_REF_EXPR and not _kids(to) and u.fn(z) is not None and u.fn(z).kind == K.CONSTRUCTOR: continue      # a constructor fills its own object
            if to.kind != K.DECL_REF_EXPR or to.referenced is None or to.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or to.referenced.type.kind == TK.LVALUEREFERENCE or u.fn(to.referenced) is None or deep == 0: return False
        if z.kind != K.CALL_EXPR or z.referenced is None: continue
        f = z.referenced
        if not _mine(f, u.path):
            if f.kind != K.CONSTRUCTOR and z.spelling not in QUIET: return False
            continue
        if f.canonical.hash in seen: continue
        d = u.defs.get(f.canonical.hash)
        if f.kind == K.CONSTRUCTOR and d is None: continue
        if d is None or f.kind == K.CXX_METHOD and not (f.is_const_method() or f.is_static_method()) or f.kind == K.CXX_METHOD and f.is_virtual_method(): return False
        for q in d.get_arguments():
            if q.type.kind in (TK.LVALUEREFERENCE, TK.POINTER) and not q.type.get_pointee().is_const_qualified(): return False
        b = next((k for k in _kids(d) if k.kind == K.COMPOUND_STMT), None)
        if b is not None and not _quiet(u, b, deep + 1, (*seen, f.canonical.hash)): return False
    return True


def named_temps(path, flags):
    """`times(a, Frac(1, 2))` and `a.times(b).minus(c)`: the object made on the way gets a name first."""
    n = 0; skip = set()
    while n < 120:
        u = Unit(path, flags)
        if u.errs: return n
        hit = None
        for c, _ in _walk(u.tu.cursor):
            if c.kind not in (K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) or not _mine(c, path) or c.extent.start.offset in skip or u.fn(c) is None or not _made(u, c): continue
            x, p = c, u.parent.get(nid(c))
            while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): x, p = p, u.parent.get(nid(p))
            if p is None: continue
            if p.kind == K.MEMBER_REF_EXPR: pass                                       # the object of a method (or a field) of it
            elif p.kind == K.CALL_EXPR and p.referenced is not None and _mine(p.referenced, path):
                a = list(p.get_arguments()); j = next((j for j, z in enumerate(a) if z.extent == x.extent or z.extent == c.extent), None); q = list(p.referenced.get_arguments())
                if j is not None and p.referenced.kind == K.CXX_METHOD and p.spelling.startswith("operator") and len(a) == len(q) + 1: j -= 1
                if j is None or j < 0 or j >= len(q) or q[j].type.kind != TK.LVALUEREFERENCE: continue
            elif p.kind == K.CALL_EXPR and p.spelling in ("push", "push_back") and p.referenced is not None and not _mine(p.referenced, path) and c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.FUNCTION_DECL: pass     # `v.push(made(1, 2))`
            elif p.kind == K.RETURN_STMT and c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.kind != K.CONSTRUCTOR: pass     # `return f.times(two);`
            else: continue
            st = u.stmt(c)
            if st is None or u.maybe(c, st): continue
            # nothing that has an effect may come before it in the statement
            s0, c0, c1 = st.extent.start.offset, c.extent.start.offset, c.extent.end.offset; pure = c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.kind == K.CONSTRUCTOR
            if not (pure and no_effects_inside(c)) and not _quiet(u, c) and any(z.kind in (K.CALL_EXPR, K.COMPOUND_ASSIGNMENT_OPERATOR) and z.extent.start.offset < c0 and z.extent.end.offset <= c0 for z, _ in _walk(st)): continue
            if s0 == c0 and p.kind != K.MEMBER_REF_EXPR: continue
            T = c.type.get_canonical().spelling.replace("const ", "").replace("(anonymous namespace)::", ""); t = fresh(u.src, "part"); ind = _indent_at(u.src, s0)
            hit = [(s0, s0, f"{T} {t} = {u.text(c)};\n{ind}"), (c0, c1, t)]; at = c0; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "named_temps"): skip.add(at); continue
        n += 1; skip.clear()
    return n


def no_effects_inside(c): return all(no_effects(k) for k in _kids(c))


def plain_results(path, flags):
    """`const std::string f()`: the const on a result handed over by value does nothing but stop a move."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for f, _ in _walk(u.tu.cursor):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not _mine(f, path) or not f.result_type.is_const_qualified() or f.result_type.get_canonical().kind in (TK.POINTER, TK.LVALUEREFERENCE): continue
        if f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
        a = f.extent.start.offset; m = re.match(rb"((?:(?:static|inline|virtual|constexpr)\s+|\[\[\w+\]\]\s*)*)const\s+", u.src[a:f.location.offset])
        if m: edits.append((a + len(m[1]), a + len(m[0]), ""))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "plain_results") else len(set(edits))


def split_prints(path, flags):
    """`std::cout << p << f(p) << x;` is `std::cout << p; std::cout << f(p) << x;` where f may change something or print: later rules work a call out
    before its statement, which must not put it before what is printed first. (`a << b` works out a first since C++17.)"""
    n = 0; skip = set()
    while n < 200:
        u = Unit(path, flags); hit = None
        if u.errs or b"<<" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "operator<<" or not _mine(c, path) or c.extent.start.offset in skip: continue
            alone = not u.is_stmt(c); q = u.up(c)                           # `for (...) std::cout << i << f(i);` gets braces
            if alone and (q is None or q.kind not in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.IF_STMT, K.CXX_FOR_RANGE_STMT) or not re.match(rb"\s*;", u.src[c.extent.end.offset:])
                          or q.kind == K.DO_STMT and _kids(q)[0].extent.start.offset != c.extent.start.offset or q.kind == K.IF_STMT and _kids(q)[0].extent.start.offset == c.extent.start.offset
                          or q.kind in (K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT) and _kids(q)[-1].extent.start.offset != c.extent.start.offset): continue
            ops, x = [], c
            while x.kind == K.CALL_EXPR and x.spelling == "operator<<" and len(list(x.get_arguments())) == 2:
                a, b = x.get_arguments(); ops.insert(0, b); x = _strip(a)
            base = u.text(x).strip()
            if x.kind != K.DECL_REF_EXPR or not re.search(r"\bstd::basic_ostream<|\bstd::basic_ofstream<|\bstd::basic_ostringstream<|\bstd::basic_stringstream<", x.type.get_canonical().spelling) or len(ops) < 2: continue
            for k in range(1, len(ops)):
                if not any(z.kind == K.CALL_EXPR and z.referenced is not None and _mine(z.referenced, path) for z, _ in _walk(ops[k])) or _quiet(u, ops[k]): continue
                while k and re.match(r"(?:std\s*::\s*)?(?:setw|setfill|setprecision|left|right|internal|fixed|scientific|defaultfloat|(?:no)?(?:boolalpha|showpos|showpoint|showbase|uppercase)|hex|dec|oct)\b", u.text(ops[k - 1]).strip()): k -= 1
                if not k: continue                                          # (a width stays with what it pads)
                o = ops[k].extent.start.offset; q = u.src.rfind(b"<<", ops[k - 1].extent.end.offset, o)
                if q < 0 or u.src[q + 2:o].strip(b" \t\r\n("): continue
                hit = [(q, q, f";\n{_indent_at(u.src, c.extent.start.offset)}{base} ")]
                if alone: hit += [(c.extent.start.offset, c.extent.start.offset, "{ "), (_semi_end(u.src, c.extent.end.offset),) * 2 + (" }",)]
                break
            if hit: break
            skip.add(c.extent.start.offset)
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "split_prints"): skip.add(c.extent.start.offset); continue
        n += 1; skip.clear()
    return n


def vector_names(path, flags):
    """`typedef std::vector<Row> Matrix;` and `using Row = std::vector<double>;`: each use is written out, since the rules look at the written type."""
    n = 0
    while n < 12:
        u = Unit(path, flags); edits = []
        if u.errs or not re.search(rb"\b(?:typedef|using)\b[^;]*\bvector\b", u.src): return n
        names = {}
        for c in u.tu.cursor.get_children():
            if c.kind not in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) or not _mine(c, path): continue
            m = re.fullmatch(r"typedef\s+((?:std::)?vector\s*<.*>)\s*\w+|using\s+\w+\s*=\s*((?:std::)?vector\s*<.*>)", u.text(c).strip().rstrip(";").strip(), re.S)
            if m: names[c.canonical.hash] = (c, " ".join((m[1] or m[2]).split()))
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.TYPE_REF or not _mine(c, path) or c.referenced is None or c.referenced.canonical.hash not in names: continue
            d, t = names[c.referenced.canonical.hash]; a, b = c.extent.start.offset, c.extent.end.offset
            if u.src[a:b].decode(errors="replace") == d.spelling and u.src[max(0, a - 2):a] != b"::" and not re.match(rb"\s*::", u.src[b:b + 8]): edits.append((a, b, t))
        if not edits: return n
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "vector_names"): return n
        n += 1
    return n


GCD = """// std::gcd of two {T}
static {T} topstack_gcd{k}({T} a, {T} b) {{
{abs}    while (b > 0) {{
        {T} rest = a % b;
        a = b;
        b = rest;
    }}
    return a;
}}
"""


def gcds(path, flags):
    """`std::gcd(a, b)` and `std::lcm(a, b)` are functions of the program."""
    from common_forms import _before_functions
    u = Unit(path, flags); edits, types = [], {}
    if u.errs or not re.search(rb"\b(?:gcd|lcm|__gcd)\s*\(", u.src): return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("gcd", "lcm", "__gcd") or not _mine(c, path) or c.referenced is None or _mine(c.referenced, path) or u.fn(c) is None: continue
        a = list(c.get_arguments()); T = c.type.get_canonical().spelling
        if len(a) != 2 or T not in ("int", "long", "long long", "unsigned int", "unsigned long", "unsigned long long"): continue
        k = types.setdefault(T, "_" + T.replace("unsigned ", "u").replace(" ", "")); x, y = (f"static_cast<{T}>({u.text(z)})" if z.type.get_canonical().spelling.replace("const ", "") != T else u.text(z) for z in a)
        if c.spelling == "lcm":
            if not (no_effects(a[0]) and no_effects(a[1])): continue
            st = u.stmt(c)
            if st is None or u.maybe(c, st): continue
            g, m, ind = fresh(u.src, "g"), fresh(u.src, "m"), _indent_at(u.src, st.extent.start.offset)
            sign = "" if T.startswith("unsigned") else f" if ({m} < 0) {{ {m} = -{m}; }}"
            edits += [(st.extent.start.offset, st.extent.start.offset, f"{T} {g} = topstack_gcd{k}({x}, {y});\n{ind}{T} {m} = 0;\n{ind}if ({g} > 0) {{ {m} = ({x}) / {g} * ({y}); }}{sign}\n{ind}"), (c.extent.start.offset, c.extent.end.offset, m)]
        else:                                                                          # (piece by piece: `gcd(a, gcd(b, c))`)
            s, e = c.extent.start.offset, c.extent.end.offset; at = s
            for j, z in enumerate(a):
                cast = z.type.get_canonical().spelling.replace("const ", "") != T
                edits.append((at, z.extent.start.offset, (f"topstack_gcd{k}(" if j == 0 else ", ") + (f"static_cast<{T}>(" if cast else "")))
                if cast: edits.append((z.extent.end.offset, z.extent.end.offset, ")"))
                at = z.extent.end.offset
    if not edits: return 0
    at = _before_functions(u.tu, path)
    new = "".join(GCD.format(T=T, k=k, abs="" if T.startswith("unsigned") else "    if (a < 0) { a = -a; }\n    if (b < 0) { b = -b; }\n") for T, k in types.items() if f"topstack_gcd{k}(".encode() not in u.src)
    _apply(path, u.src, sorted([(at, at, new + "\n")] + edits))
    return 0 if refused(path, u.src, flags, "gcds") else len(edits)


def const_objects(path, flags):
    """`const Rational ZERO(0, 1);` for the whole file: each function that reads it makes its own."""
    n = 0; skip = set()
    while n < 30:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for d in u.tu.cursor.get_children():
            if d.kind != K.VAR_DECL or not _mine(d, path) or d.spelling in skip or not d.type.is_const_qualified(): continue
            t = d.type.get_canonical()
            if t.kind != TK.RECORD or not _mine(t.get_declaration(), path): continue
            uses = [x for x, _ in _walk(u.tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
            fs = {}
            for x in uses:
                f = u.fn(x)
                b = next((k for k in _kids(f) if k.kind == K.COMPOUND_STMT), None) if f is not None else None
                if b is None or not (b.extent.start.offset <= x.extent.start.offset < b.extent.end.offset): fs = None; break
                p = u.up(x)
                if p is not None and p.kind == K.UNARY_OPERATOR and u.text(p).lstrip().startswith("&"): fs = None; break
                fs[f.hash] = b
            if not fs or not _quiet(u, d, 1) or any(k.kind == K.VAR_DECL and k.spelling == d.spelling and k.hash != d.hash for k, _ in _walk(u.tu.cursor)): skip.add(d.spelling); continue
            text = re.sub(r"^(?:static\s+|constexpr\s+|inline\s+)*const\s+|\bconst\s+", "", u.text(d).strip(), count=1); a, e = d.extent.start.offset, d.extent.end.offset
            if u.src[a:e].count(b";"): skip.add(d.spelling); continue
            q = u.src.find(b";", e) + 1
            hit = [(a, q, "")] + [(b.extent.start.offset + 1, b.extent.start.offset + 1, f"\n    {text};") for b in fs.values()]; name = d.spelling; break
        if not hit: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "const_objects"): skip.add(name); continue
        n += 1
    return n


def number_refs(path, flags):
    """`const int& x = v[k];` is `int x = v[k];` where nothing can change that place while x is still read."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for d, p in _walk(u.tu.cursor):
        if d.kind != K.VAR_DECL or not _mine(d, path) or d.type.kind != TK.LVALUEREFERENCE or not d.type.get_pointee().is_const_qualified() or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
        t = d.type.get_pointee().get_canonical()
        if t.kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT, TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.BOOL, TK.FLOAT, TK.DOUBLE): continue
        b = u.parent.get(nid(p)); a = d.extent.end.offset
        if b is None or b.kind != K.COMPOUND_STMT: continue
        uses = [x.extent.start.offset for x, _ in _walk(b) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
        last = max(uses, default=0); bad = []
        for z, _ in _walk(b):
            if z.extent.start.offset < a: continue
            if z.kind == K.CALL_EXPR and z.referenced is not None and not (z.spelling in ("operator[]", "size", "operator<<") or _quiet(u, z, 1)): bad.append(z.extent.start.offset)
            elif z.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or z.kind == K.BINARY_OPERATOR and u.op(z) == "=" or z.kind == K.UNARY_OPERATOR and re.match(r"(?:\+\+|--)|.*(?:\+\+|--)$", u.text(z), re.S):
                to = _strip(_kids(z)[0])
                if to.kind != K.DECL_REF_EXPR or to.referenced is None or to.referenced.type.kind == TK.LVALUEREFERENCE or u.fn(to.referenced) is None: bad.append(z.extent.start.offset)
        loops = [(z.extent.start.offset, z.extent.end.offset) for z, _ in _walk(b) if z.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT) and z.extent.start.offset > a]
        if any(o <= last for o in bad) or any(lo <= o < hi and lo <= x < hi for o in bad for x in uses for lo, hi in loops): continue
        m = re.match(rb"(?:const\s+([\w: ]+?)|([\w: ]+?)\s+const)\s*&\s*(\w+)", u.src[d.extent.start.offset:])
        if m and m[3].decode() == d.spelling and (m[1] or m[2]) != b"auto": edits.append((d.extent.start.offset, d.extent.start.offset + m.end(), f"{(m[1] or m[2]).decode()} {d.spelling}"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "number_refs") else len(edits)

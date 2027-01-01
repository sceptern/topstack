"""V104: the algorithms of <algorithm> and <numeric> over any stretch of a table: all of it, a part (`v.begin() + 1, v.end()`), backwards (`v.rbegin(), v.rend()`), an array.
Each is the loop it stands for. algos.py and container_forms.py have the ones over a whole vector; here is what they leave.

    auto it = std::upper_bound(v.begin(), v.end(), x);       int r = ..; (a loop that halves)     auto it = v.begin() + r;
    std::find_if, find_if_not, adjacent_find, max_element and min_element with a test             the same: a loop, then a place
    double d = std::inner_product(a.begin(), a.end(), b.begin(), 0.0);                            double r = 0.0; for (..) r = r + a[i] * b[i];
    std::accumulate, std::equal, std::is_sorted, std::count                                       of a part, or with a function (std::multiplies<int>())
    std::copy(v.crbegin(), v.crend(), std::back_inserter(w));                                     for (int i = n - 1; i >= 0; i--) w.push_back(v[i]);
    std::transform(a.begin(), a.end(), b.begin(), out, f), copy_if, copy_n, partial_sum, adjacent_difference, replace, replace_if, generate, generate_n, fill_n, rotate,
    swap_ranges, iter_swap, and reverse, fill, iota, for_each of a part

    returned_sets `return memo[n] = f(n - 1);` sets and then returns
    plus_signs    `+x` is x (and `+c` of a char is static_cast<int>(c))

What does not compile afterwards is undone."""
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine, _strip
from array_rewrites import Unit, _whole, fresh, refused, no_effects, nid
from algos import _lambda, _ret

TK = cl.TypeKind
NAMES = ("unique", "reverse_copy", "upper_bound", "lower_bound", "find_if", "find_if_not", "find", "adjacent_find", "max_element", "min_element", "inner_product", "accumulate", "reduce", "equal", "is_sorted", "count", "count_if", "any_of", "all_of", "none_of", "copy", "copy_if", "copy_n",
         "transform", "partial_sum", "adjacent_difference", "replace", "replace_if", "generate", "generate_n", "fill_n", "rotate", "swap_ranges", "iter_swap", "reverse", "fill", "iota", "for_each", "distance")
WORD = re.compile(rb"\b(?:" + "|".join(NAMES).encode() + rb")\s*(?:<[^;(){}]*>)?\s*\(")
PLACE = r"(?:this->)?\w+(?:\.\w+|\[\w+\])*"
OBJECTS = {"plus": "{0} + {1}", "minus": "{0} - {1}", "multiplies": "{0} * {1}", "divides": "{0} / {1}", "modulus": "{0} % {1}", "less": "{0} < {1}", "greater": "{0} > {1}", "less_equal": "{0} <= {1}",
           "greater_equal": "{0} >= {1}", "equal_to": "{0} == {1}", "not_equal_to": "{0} != {1}", "logical_and": "{0} && {1}", "logical_or": "{0} || {1}", "bit_and": "{0} & {1}", "bit_or": "{0} | {1}",
           "bit_xor": "{0} ^ {1}", "negate": "-{0}", "logical_not": "!{0}"}
INTS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT)


def _sq(s): return re.sub(r"\s+", "", s)


def _end(u, e):
    """(table, 'b' forwards or 'r' backwards, position) of one iterator; the position counts from the side it starts, `$n` is the size."""
    t = u.text(_strip(e)).strip()
    m = re.fullmatch(rf"(?P<v>{PLACE})\s*\.\s*c?(?P<r>r?)(?P<w>begin|end)\s*\(\s*\)\s*(?:(?P<o>[-+])\s*(?P<k>.+))?", t, re.S) or re.fullmatch(rf"(?:std::)?c?(?P<r>r?)(?P<w>begin|end)\(\s*(?P<v>{PLACE})\s*\)\s*(?:(?P<o>[-+])\s*(?P<k>.+))?", t, re.S)
    if not m and re.fullmatch(r"\w+", t) and _strip(e).type.get_canonical().kind == TK.CONSTANTARRAY: return t, "b", "0"          # the name of an array
    if not m or m["k"] and (re.search(r"[<>=?]|\b(?:begin|end)\s*\(|\+\+|--", m["k"])): return None
    if not any(x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _indexed(x.type) for x, _ in _walk(e)): return None
    first = "0" if m["w"] == "begin" else "$n"
    if m["k"] is None: p = first
    else:
        k = m["k"].strip(); k = k if re.fullmatch(r"\w+", k) else f"({k})"
        if not re.fullmatch(r"\d+|\w+", k): k = f"static_cast<int>({k})"
        p = k if first == "0" and m["o"] == "+" else f"{first} {m['o']} {k}"
    return m["v"], "r" if m["r"] else "b", p


def _bare(t):
    t = t.get_canonical()
    return t.get_pointee().get_canonical() if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t


def _indexed(t):
    t = _bare(t); s = re.sub(r"^const ", "", t.spelling)
    return s.startswith(("std::vector<", "std::basic_string<char", "std::array<")) and not s.startswith("std::vector<bool") or t.kind == TK.CONSTANTARRAY


def _elem(t):
    """The element type of an iterator or pointer type, as C++ text."""
    t = t.get_canonical()
    while t.get_num_template_arguments() > 0 and t.spelling.startswith(("std::reverse_iterator<", "__gnu_cxx::__normal_iterator<")): t = t.get_template_argument_type(0).get_canonical()
    if t.kind != TK.POINTER: return None
    s = re.sub(r"^const ", "", t.get_pointee().get_canonical().spelling)
    if s.startswith("std::basic_string<char"): return "std::string"
    return None if re.search(r"[<(]|lambda", s) else s.replace("(anonymous namespace)::", "")


class Stretch:
    """[a, b) of a table: `loop(body)` runs body(element text, how many came before)."""
    def __init__(self, u, a, b):
        self.u, self.ok = u, False
        x, y = _end(u, a), _end(u, b)
        if x and y:
            if _sq(x[0]) != _sq(y[0]) or x[1] != y[1]: return
            self.v, self.way, self.a, self.b = x[0], x[1], x[2], y[2]; self.sized = f"static_cast<int>({self.v}.size())"
            if any(k.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _bare(k.type).kind == TK.CONSTANTARRAY and u.text(k) == self.v for k, _ in _walk(a)):
                self.sized = str(next(_bare(k.type).element_count for k, _ in _walk(a) if _bare(k.type).kind == TK.CONSTANTARRAY))
            self.it = lambda r: f"{self.v}.begin() + {r}"
        else:
            t, w = u.text(a).strip(), u.text(b).strip(); m = re.fullmatch(rf"{re.escape(t)}\s*\+\s*(.+)", w, re.S)
            if not re.fullmatch(r"\w+", t) or not m or _strip(a).type.get_canonical().kind not in (TK.POINTER, TK.CONSTANTARRAY) or re.search(r"\+\+|--|[?<>=]", m[1]): return
            self.v, self.way, self.a, self.b, self.sized = t, "b", "0", f"static_cast<int>({m[1]})" if not m[1].isdigit() else m[1], None
            self.it = lambda r: f"{t} + {r}"
        self.E = _elem(a.type); self.ok = self.E is not None or a.type.get_canonical().kind == TK.CONSTANTARRAY
        if self.E is None and self.ok: self.E = a.type.get_canonical().element_type.get_canonical().spelling
        self.whole = (self.a, self.b) == ("0", "$n")

    def num(self, p):
        t = p.replace("$n", self.sized or "0"); w = re.fullmatch(r"\(*(\w+)\)*", t); return w[1] if w else t
    def at(self, i): return f"{self.v}[{i}]"

    def loop(self, body, start=0):
        i = fresh(self.u.src, "i"); a, b = self.num(self.a), self.num(self.b)
        if start: a = str(int(a) + start) if a.isdigit() else f"{a} + {start}"
        if self.way == "r":                                                          # the k-th from the back is v[n - 1 - k]
            n = self.sized; hi = f"{n} - 1" + ("" if a == "0" else f" - {a}"); lo = "0" if self.b == "$n" else f"{n} - {b}"
            return f"for (int {i} = {hi}; {i} >= {lo}; {i}--) {{ {body(self.at(i), i)} }}"
        return f"for (int {i} = {a}; {i} < {b}; {i}++) {{ {body(self.at(i), i)} }}"


def _calls(u, f, args, want=None, E=None):
    """(statements, expression) that stand for f(args): a lambda, a function's name, or an object such as std::plus<int>()."""
    t = u.text(f).strip()
    m = re.fullmatch(r"(?:std::)?(\w+)\s*(?:<[\w: ]*>)?\s*(?:\(\s*\)|\{\s*\})", t)
    if m and m[1] in OBJECTS: return "", OBJECTS[m[1]].format(*args)
    L = _lambda(u, f)
    if L is not None:
        L = (L[0], [E if E and re.search(r"type-parameter|^auto$", x) else x for x in L[1]], L[2])              # `[](auto x) { .. }`
        if len(L[0]) != len(args) or any("type-parameter" in x or "lambda" in x or x in ("auto", "") for x in L[1]): return None
        b = re.fullmatch(r"(.*?)\breturn\s+([^;]*?)\s*;\s*", L[2], re.S)
        if b is None or re.search(r"\breturn\b", b[1]): return None
        return "".join(f"{T} {x} = {a}; " for T, x, a in zip(L[1], L[0], args) if x) + (b[1].strip() + " " if b[1].strip() else ""), f"({b[2]})"
    e = _strip(f)
    if e.kind == K.UNARY_OPERATOR and _kids(e): e = _strip(_kids(e)[0])
    r = e.referenced if e.kind == K.DECL_REF_EXPR else None
    if r is None or r.kind != K.FUNCTION_DECL or not re.fullmatch(r"&?\s*(?:::|std::)?\w+", t): return None
    name = t.lstrip("& ").replace("::", "", 1) if t.lstrip("& ").startswith("::") else t.lstrip("& ")
    e = f"{name}({', '.join(args)})"
    return "", f"static_cast<{want}>({e})" if want and r.result_type.get_canonical().spelling != want and want != "std::string" else e


def _held(t):
    """The element type of the vector that a std::back_insert_iterator adds to."""
    t = t.get_canonical(); v = t.get_template_argument_type(0).get_canonical() if t.get_num_template_arguments() else None
    if v is None or not v.spelling.startswith("std::vector<"): return None
    s = v.get_template_argument_type(0).get_canonical().spelling
    return "std::string" if s.startswith("std::basic_string<char") else None if "<" in s or "(" in s else s


def _sink(u, o):
    """What puts a value into the output iterator o: put(value, how many came before); the table it is of; the type it holds."""
    t = u.text(o).strip()
    m = re.fullmatch(rf"(?:std::)?back_inserter\(\s*({PLACE})\s*\)", t)
    if m: return (lambda e, k: f"{m[1]}.push_back({e});"), m[1], _held(o.type)
    m = re.fullmatch(r"(?:std::)?ostream_iterator\s*<(?:[^<>]|<[^<>]*>)*>\s*[({]\s*([\w:.]+)\s*(?:,\s*(.+?))?\s*[)}]", t, re.S)
    if m: return (lambda e, k: f"{m[1]} << {e}" + (f" << {m[2]}" if m[2] else "") + ";"), None, None
    x = _end(u, o)
    if x and x[1] == "b" and "$n" not in x[2]: return (lambda e, k: f"{x[0]}[{k if x[2] == '0' else x[2] + ' + ' + k}] = {e};"), x[0], _elem(o.type)
    if re.fullmatch(r"\w+", t) and _strip(o).type.get_canonical().kind in (TK.POINTER, TK.CONSTANTARRAY): return (lambda e, k: f"{t}[{k}] = {e};"), t, None
    return None


def _one(u, c):
    a = [x for x in c.get_arguments() if u.text(x)]; w = c.spelling; st = u.stmt(c)
    if st is None or u.maybe(c, st) or not a: return None
    s0 = st.extent.start.offset; nl = "\n" + _indent_at(u.src, s0); x0, x1 = c.extent.start.offset, c.extent.end.offset; whole = u.is_stmt(c)
    N = lambda b: fresh(u.src, b)
    if w in ("generate_n", "fill_n", "copy_n"):
        n = u.text(a[1]).strip()
        if not whole or a[1].type.get_canonical().kind not in INTS or not no_effects(a[1]): return None
        if w == "copy_n":
            p, q = _end(u, a[0]), _sink(u, a[2])
            if not p or p[1] != "b" or "$n" in p[2] or q is None: return None
            i = N("i"); return [(*_whole(u, c), f"for (int {i} = 0; {i} < static_cast<int>({n}); {i}++) {{ {q[0](f'{p[0]}[{i}]' if p[2] == '0' else f'{p[0]}[{p[2]} + {i}]', i)} }}")]
        q = _sink(u, a[0])
        if q is None: return None
        if w == "fill_n": f = ("", u.text(a[2])) if no_effects(a[2]) else None
        else: f = _calls(u, a[2], [], E=E)
        if f is None: return None
        i = N("i"); return [(*_whole(u, c), f"for (int {i} = 0; {i} < static_cast<int>({n}); {i}++) {{ {f[0]}{q[0](f[1], i)} }}")]
    if w == "iter_swap":
        p, q = (_end(u, x) for x in a[:2])
        if not whole or not p or not q or "r" in (p[1], q[1]) or "$n" in p[2] + q[2]: return None
        return [(*_whole(u, c), f"std::swap({p[0]}[{p[2]}], {q[0]}[{q[2]}]);")]
    if len(a) < 2: return None
    s = Stretch(u, a[0], a[2] if w == "rotate" and len(a) == 3 else a[1])
    if not s.ok: return None
    E = s.E; plain = s.whole and s.way == "b" and not s.sized.isdigit()        # (over a whole vector the other modules have some)
    def place(pre, r):
        """The statements before, and the place v.begin() + r in what was around the call."""
        p, q = u.up(c), c
        if s.way == "r": return None
        if p is not None and p.kind == K.CALL_EXPR and p.spelling in ("operator+", "operator-") and len(list(p.get_arguments())) == 2 and u.op(p) is not None and (k := list(p.get_arguments())[1]).type.get_canonical().kind in INTS and no_effects(k):
            t = u.up(p); d = "(" + u.text(k).strip() + ")"; d = d[1:-1] if re.fullmatch(r"\(\w+\)", d) else d; r2 = f"{r} {p.spelling[-1]} {d}"
            while t is not None and t.kind == K.PAREN_EXPR: t = u.up(t)
            if t is not None and t.kind == K.CALL_EXPR and t.spelling == "operator*" and u.text(t).strip().startswith("*"): return [(s0, s0, pre), (t.extent.start.offset, t.extent.end.offset, s.at(r2))]
        if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and not _mine(p.referenced, u.path):
            t, z = u.text(p).strip(), [k for k in p.get_arguments()]
            if p.spelling == "operator*" and len(z) == 1 and t.startswith("*"): return [(s0, s0, pre), (p.extent.start.offset, p.extent.end.offset, s.at(r))]
            if len(z) == 2 and p.spelling in ("operator!=", "operator==", "operator-"):
                o = z[1] if z[0].extent.start.offset <= x0 < z[0].extent.end.offset else z[0]; y = _end(u, o)
                op = cr._cmp_op(u.src, p)[8:] if p.spelling != "operator-" else "-"            # (C++20: clang shows `a != b` as !(a == b))
                if y and op and _sq(y[0]) == _sq(s.v) and y[1] == "b" and (o is z[1] or op != "-"): return [(s0, s0, pre), (p.extent.start.offset, p.extent.end.offset, r if op == "-" and y[2] == "0" else f"({r} {op} {s.num(y[2])})")]
        if p is not None and p.kind == K.UNARY_OPERATOR and u.text(p).strip().startswith("*"): return [(s0, s0, pre), (p.extent.start.offset, p.extent.end.offset, s.at(r))]
        return [(s0, s0, pre), (x0, x1, f"({s.it(r)})" if p is not None and p.kind not in (K.VAR_DECL, K.DECL_STMT, K.RETURN_STMT) else s.it(r))]
    def value(pre, r): return [(s0, s0, pre), (x0, x1, r)]
    if w == "distance": return [(x0, x1, f"({s.num(s.b)} - {s.num(s.a)})")] if len(a) == 2 else None
    if w in ("lower_bound", "upper_bound"):
        if len(a) not in (3, 4) or not no_effects(a[2]) or s.way == "r": return None
        l, h, m = N("lo"), N("hi"), N("mid"); x = u.text(a[2]).strip(); x = x if re.fullmatch(r"[\w.]+", x) else f"({x})"
        if len(a) == 4: f = _calls(u, a[3], [s.at(m), x] if w == "lower_bound" else [x, s.at(m)])
        else: f = ("", f"{s.at(m)} < {x}" if w == "lower_bound" else f"{x} < {s.at(m)}")
        if f is None: return None
        up, down = f"{l} = {m} + 1;", f"{h} = {m};"
        if w == "upper_bound": up, down = down, up
        return place(f"int {l} = {s.num(s.a)};{nl}int {h} = {s.num(s.b)};{nl}while ({l} < {h}) {{ int {m} = {l} + ({h} - {l}) / 2; {f[0]}if ({f[1]}) {{ {up} }} else {{ {down} }} }}{nl}", l)
    if w in ("find", "find_if", "find_if_not"):
        if len(a) != 3 or s.way == "r": return None
        if w == "find":
            p = u.up(c)
            if not no_effects(a[2]) or plain and E != "std::string" and not (p is not None and (p.kind in (K.VAR_DECL, K.DECL_STMT) or p.spelling in ("operator+", "operator-") and p.kind == K.CALL_EXPR)): return None
        i = N("at"); f = ("", f"{s.at(i)} == {u.text(a[2])}") if w == "find" else _calls(u, a[2], [s.at(i)], E=E)
        if f is None: return None
        test = f"!({f[1]})" if w == "find_if_not" else f[1]
        return place(f"int {i} = {s.num(s.a)};{nl}while ({i} < {s.num(s.b)}) {{ {f[0]}if ({test}) {{ break; }} {i}++; }}{nl}", i)
    if w == "adjacent_find":
        if s.way == "r" or len(a) > 3: return None
        i, j = N("at"), N("near"); f = ("", f"{s.at(i)} == {s.at(j)}") if len(a) == 2 else _calls(u, a[2], [s.at(i), s.at(j)], E=E)
        if f is None: return None
        n = s.num(s.b); return place(f"int {i} = {s.num(s.a)};{nl}while ({i} < {n}) {{ int {j} = {i} + 1; if ({j} >= {n}) {{ {i} = {n}; break; }} {f[0]}if ({f[1]}) {{ break; }} {i}++; }}{nl}", i)
    if w == "unique":                                                                # V105: the elements that stay move to the front; what stands behind them is anything
        if s.way == "r" or len(a) > 3 or plain and len(a) == 2 and E != "std::string" and u.up(c) is not None and u.up(c).spelling == "erase": return None
        m, i = N("kept"), N("i"); f = ("", f"{s.at(m)} == {s.at(i)}") if len(a) == 2 else _calls(u, a[2], [s.at(m), s.at(i)], E=E)
        if f is None: return None
        A, B = s.num(s.a), s.num(s.b)
        p = u.up(c)
        while p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR: p = u.up(p)                # (to a const_iterator)
        z = list(p.get_arguments()) if p is not None and p.kind == K.CALL_EXPR and p.spelling == "erase" else []
        body = f"int {m} = {A};{nl}if ({m} < {B}) {{{nl}    for (int {i} = {A} + 1; {i} < {B}; {i}++) {{ {f[0]}if (!({f[1]})) {{ {m}++; {s.at(m)} = {s.at(i)}; }} }}{nl}    {m}++;{nl}}}{nl}"
        if len(z) == 2 and u.is_stmt(p) and _sq(u.text(z[1])) == _sq(s.v) + ".end()" and B == s.num("$n") and _sq(u.text(_kids(p)[0])) == _sq(s.v) + ".erase": return [(*_whole(u, p), f"{body}while (static_cast<int>({s.v}.size()) > {m}) {{ {s.v}.pop_back(); }}")]
        return place(f"int {m} = {A};{nl}if ({m} < {B}) {{{nl}    for (int {i} = {A} + 1; {i} < {B}; {i}++) {{ {f[0]}if (!({f[1]})) {{ {m}++; {s.at(m)} = {s.at(i)}; }} }}{nl}    {m}++;{nl}}}{nl}", m)
    if w in ("max_element", "min_element"):
        if plain and len(a) == 2 and (u.up(c) is None or u.text(u.up(c)).strip().startswith("*")) or len(a) > 3 or s.way == "r": return None        # (`*std::max_element(..)` is vectors_to_bufs')
        i, m = N("i"), N("best"); x, y = (s.at(m), s.at(i)) if w == "max_element" else (s.at(i), s.at(m))
        f = ("", f"{x} < {y}") if len(a) == 2 else _calls(u, a[2], [x, y], E=E)
        if f is None: return None
        A = s.num(s.a); return place(f"int {m} = {A};{nl}for (int {i} = {A} + 1; {i} < {s.num(s.b)}; {i}++) {{ {f[0]}if ({f[1]}) {{ {m} = {i}; }} }}{nl}", m)
    if w == "reduce":                                                                # (in the order that std::accumulate has, as libstdc++ does without a policy)
        if len(a) not in (2, 3, 4) or E == "std::string": return None
    if w in ("inner_product", "accumulate", "reduce"):
        k = 3 if w == "inner_product" else 2
        if len(a) <= k and w != "reduce" or len(a) > k and not no_effects(a[k]) and not re.fullmatch(r"(?:std::)?string\s*(?:\(\s*(?:\"\")?\s*\)|\{\s*(?:\"\")?\s*\})", u.text(a[k]).strip()) or w == "accumulate" and plain and len(a) == 3 and E != "std::string": return None
        T = c.type.get_canonical().spelling; T = "std::string" if T.startswith("std::basic_string") else T
        if "<" in T: return None
        r = N("sum")
        if w != "inner_product":
            f = lambda e: _calls(u, a[3], [r, e], E=E) if len(a) == 4 else ("", f"{r} + {e}")
        else:
            if len(a) not in (4, 6): return None
            q = _end(u, a[2]) or ((u.text(a[2]).strip(), "b", "0") if re.fullmatch(r"\w+", u.text(a[2]).strip()) and _strip(a[2]).type.get_canonical().kind in (TK.POINTER, TK.CONSTANTARRAY) else None)
            if not q or q[1] != "b" or s.way == "r" or "$n" in q[2]: return None
            if s.a != "0": return None
            if len(a) == 6:
                def f(e):
                    i = e[len(s.v) + 1:-1]; y = f"{q[0]}[{i if q[2] == '0' else q[2] + ' + ' + i}]"
                    g = _calls(u, a[5], [e, y]); h = _calls(u, a[4], [r, f"({g[1]})"]) if g else None
                    return (g[0] + h[0], h[1]) if h else None
            else: f = lambda e: ("", f"{r} + {e} * {q[0]}[{e[len(s.v) + 1:-1] if q[2] == '0' else q[2] + ' + ' + e[len(s.v) + 1:-1]}]")
        if f(s.at("i")) is None: return None
        cast = lambda e: e if T in ("double", "std::string", "int") and E in (T, "std::string") else f"static_cast<{T}>({e})"
        first = f"{T} {r};" if len(a) > k and T == "std::string" and re.fullmatch(r"(?:std::)?string\s*[({]\s*[)}]", u.text(a[k]).strip()) else f"{T} {r} = {u.text(a[k]) if len(a) > k else 0};"
        return value(f"{first}{nl}" + s.loop(lambda e, i: (lambda g: f"{g[0]}{r} = {cast(g[1])};")(f(e))) + nl, r)
    if w in ("any_of", "all_of", "none_of"):
        r = N("r"); f = _calls(u, a[2], ["x"], E=E) if len(a) == 3 else None
        if f is None: return None
        stop = lambda e: (lambda g: f"{g[0]}if ({'!' if w == 'all_of' else ''}({g[1]})) {{ {r} = {'true' if w == 'any_of' else 'false'}; break; }}")(_calls(u, a[2], [e], E=E))
        return value(f"bool {r} = {'false' if w == 'any_of' else 'true'};{nl}" + s.loop(lambda e, i: stop(e)) + nl, r)
    if w in ("equal", "is_sorted", "count", "count_if"):
        r = N("r")
        if w in ("count", "count_if"):
            if len(a) != 3 or w == "count" and not no_effects(a[2]) or w == "count" and plain and E != "std::string": return None
            f = (lambda e: ("", f"{e} == {u.text(a[2])}")) if w == "count" else lambda e: _calls(u, a[2], [e], E=E)
            if f("x") is None: return None
            return value(f"int {r} = 0;{nl}" + s.loop(lambda e, i: (lambda g: f"{g[0]}if ({g[1]}) {{ {r}++; }}")(f(e))) + nl, r)
        if s.way == "r": return None
        if w == "is_sorted":
            if plain and len(a) == 2 or len(a) > 3: return None
            i = N("i"); f = ("", f"{s.at(i)} < {s.at(i + ' - 1')}") if len(a) == 2 else _calls(u, a[2], [s.at(i), s.at(i + " - 1")], E=E)
            if f is None: return None
            return value(f"bool {r} = true;{nl}for (int {i} = {s.num(s.a)} + 1; {i} < {s.num(s.b)}; {i}++) {{ {f[0]}if ({f[1]}) {{ {r} = false; break; }} }}{nl}", r)
        q = _end(u, a[2])
        if not q or q[1] == "b" and "$n" in q[2] or len(a) != 3 or s.a != "0" or q[1] == "r" and q[2] != "0": return None
        other = lambda i: f"{q[0]}[{i}]" if q[1:] == ("b", "0") else f"{q[0]}[{q[2]} + {i}]" if q[1] == "b" else f"{q[0]}[static_cast<int>({q[0]}.size()) - 1 - {i}]"
        return value(f"bool {r} = true;{nl}" + s.loop(lambda e, i: f"if (!({e} == {other(i)})) {{ {r} = false; break; }}") + nl, r)
    if not whole: return None
    done = lambda t: [(*_whole(u, c), t)]
    if w == "reverse_copy":
        q = _sink(u, a[2]) if len(a) == 3 else None
        if q is None or s.way == "r" or q[1] is not None and _sq(q[1]) == _sq(s.v): return None
        i, k = N("i"), N("k"); back = u.text(a[2]).strip().find("inserter") >= 0 or q[1] is None
        return done(("" if back else f"int {k} = 0;{nl}") + f"for (int {i} = {s.num(s.b)} - 1; {i} >= {s.num(s.a)}; {i}--) {{ {q[0](s.at(i), i if back else k)}{'' if back else f' {k}++;'} }}")
    if w in ("copy", "copy_if", "transform"):
        k = {"copy": 2, "copy_if": 2, "transform": len(a) - 2}[w]
        if len(a) != {"copy": 3, "copy_if": 4}.get(w, len(a)) or w == "transform" and len(a) not in (4, 5): return None
        q = _sink(u, a[k])
        if q is None or q[1] is not None and _sq(q[1]) == _sq(s.v) and w != "transform": return None
        n = N("k") if s.way == "r" or s.a != "0" or w == "copy_if" else None; back = u.text(a[k]).strip().find("inserter") >= 0 or q[1] is None
        def body(e, i):
            if w == "copy": f = ("", e)
            elif w == "copy_if": f = _calls(u, a[3], [e], E=E)
            elif len(a) == 4: f = _calls(u, a[3], [e], q[2], E)
            else:
                z = _end(u, a[2])
                if not z or z[1] != "b" or "$n" in z[2] or s.way == "r" or s.a != "0": raise ValueError
                f = _calls(u, a[4], [e, f"{z[0]}[{i}]" if z[2] == "0" else f"{z[0]}[{z[2]} + {i}]"])
            if f is None: raise ValueError
            j = n if n and not back else i; step = f" {n}++;" if n and not back else ""
            return f"{f[0]}if ({f[1]}) {{ {q[0](e, j)}{step} }}" if w == "copy_if" else f"{f[0]}{q[0](f[1], j)}{step}"
        try: t = s.loop(body)
        except ValueError: return None
        return done((f"int {n} = 0;{nl}" if n and not back else "") + t)
    if s.way == "r": return None
    if w in ("partial_sum", "adjacent_difference"):
        q = _sink(u, a[2])
        if q is None or len(a) > 4 or s.a != "0" or q[1] and _sq(q[1]) == _sq(s.v) and w != "partial_sum": return None
        r = N("sum"); i = N("i")
        f = _calls(u, a[3], [r, s.at(i)] if w == "partial_sum" else [s.at(i), r]) if len(a) == 4 else ("", f"{r} + {s.at(i)}" if w == "partial_sum" else f"{s.at(i)} - {r}")
        if f is None or E == "std::string": return None
        n = s.num(s.b); head = f"if ({n} > 0) {{ {E} {r} = {s.at('0')}; {q[0](r, '0')} "
        if w == "partial_sum": return done(head + f"for (int {i} = 1; {i} < {n}; {i}++) {{ {f[0]}{r} = static_cast<{E}>({f[1]}); {q[0](r, i)} }} }}")
        return done(head + f"for (int {i} = 1; {i} < {n}; {i}++) {{ {f[0]}{q[0](f[1], i)} {r} = {s.at(i)}; }} }}")
    if w in ("replace", "replace_if"):
        if len(a) != 4 or not no_effects(a[3]) or w == "replace" and not no_effects(a[2]): return None
        f = (lambda e: ("", f"{e} == {u.text(a[2])}")) if w == "replace" else lambda e: _calls(u, a[2], [e], E=E)
        if f("x") is None: return None
        return done(s.loop(lambda e, i: (lambda g: f"{g[0]}if ({g[1]}) {{ {e} = {u.text(a[3])}; }}")(f(e))))
    if w == "generate":
        f = _calls(u, a[2], [], E) if len(a) == 3 else None
        return None if f is None else done(s.loop(lambda e, i: f"{f[0]}{e} = {f[1]};"))
    if w in ("fill", "iota"):
        if plain or len(a) != 3 or not no_effects(a[2]): return None
        if w == "fill": return done(s.loop(lambda e, i: f"{e} = {u.text(a[2])};"))
        n = N("next"); return done(f"{E} {n} = {u.text(a[2])};{nl}" + s.loop(lambda e, i: f"{e} = {n}; {n}++;"))
    if w == "for_each":
        if len(a) != 3: return None
        f = _strip(a[2]); L = _lambda(u, a[2])
        if L is not None:
            if len(L[0]) != 1 or re.search(r"\breturn\b", L[2]): return None
            return done(s.loop(lambda e, i: f"{L[1][0]} {L[0][0]} = {e}; {L[2]}"))
        if f.kind != K.DECL_REF_EXPR or f.referenced is None or f.referenced.kind != K.FUNCTION_DECL: return None
        return done(s.loop(lambda e, i: f"{u.text(f)}({e});"))
    def turned(p, q):
        i, j, t = N("i"), N("j"), N("t")
        return f"int {i} = {p};{nl}int {j} = {q} - 1;{nl}while ({i} < {j}) {{ {E} {t} = {s.at(i)}; {s.at(i)} = {s.at(j)}; {s.at(j)} = {t}; {i}++; {j}--; }}"
    if w == "reverse": return None if plain and E != "std::string" or len(a) != 2 else done(turned(s.num(s.a), s.num(s.b)))
    if w == "rotate":
        m = _end(u, a[1])
        if len(a) != 3 or not m or m[1] != "b" or _sq(m[0]) != _sq(s.v): return None
        k = N("cut"); return done(f"int {k} = {s.num(m[2])};{nl}" + nl.join([turned(s.num(s.a), k), turned(k, s.num(s.b)), turned(s.num(s.a), s.num(s.b))]))
    if w == "swap_ranges":
        q = _end(u, a[2])
        if not q or q[1] != "b" or "$n" in q[2] or s.a != "0": return None
        t = N("t"); return done(s.loop(lambda e, i: f"{E} {t} = {e}; {e} = {q[0]}[{i if q[2] == '0' else q[2] + ' + ' + i}]; {q[0]}[{i if q[2] == '0' else q[2] + ' + ' + i}] = {t};"))
    return None


def stretches(path, flags):
    n = 0; skip = set()
    while n < 60:
        if not WORD.search(path.read_bytes()): return n
        u = Unit(path, flags)
        if u.errs: return n
        hit = None
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling not in NAMES or not _mine(c, path) or c.extent.start.offset in skip or c.referenced is None or _mine(c.referenced, path) or u.fn(c) is None: continue
            if any(x.kind == K.MEMBER_REF_EXPR for x in _kids(c)[:1]) or re.match(r"[\w.\[\]]+\s*(?:\.|->)", u.text(c).split("(")[0]): continue      # (a method: `s.replace(..)`)
            hit = _one(u, c)
            if hit: break
        if not hit: return n
        o = c.extent.start.offset; _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "stretches"): skip.add(o); continue
        n += 1; skip.clear()
    return n


def plus_signs(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.UNARY_OPERATOR or not _mine(c, path) or u.src[c.extent.start.offset:c.extent.start.offset + 1] != b"+" or u.src[c.extent.start.offset + 1:c.extent.start.offset + 2] == b"+": continue
        o = c.extent.start.offset; x = _strip(_kids(c)[0]); k = x.type.get_canonical().kind
        if k in INTS[:6] or k in (TK.DOUBLE, TK.FLOAT): edits.append((o, o + 1, " " if re.match(rb"\w", u.src[o - 1:o]) else ""))
        elif k in (TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.SHORT, TK.USHORT, TK.BOOL): edits.append((o, c.extent.end.offset, f"static_cast<int>({u.src[o + 1:c.extent.end.offset].decode(errors='replace').strip()})"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "plus_signs") else len(edits)


def returned_sets(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"return" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.RETURN_STMT or not _mine(c, path) or not _kids(c) or c.extent.start.offset in skip: continue
            e = _strip(_kids(c)[0])
            if e.kind == K.BINARY_OPERATOR and u.op(e) == "=": l, r = _kids(e)
            elif e.kind == K.CALL_EXPR and e.spelling == "operator=" and len(list(e.get_arguments())) == 2: l, r = e.get_arguments()
            else: continue
            T = re.sub(r"^const ", "", _bare(l.type).spelling); T = "std::string" if T.startswith("std::basic_string<char") else T
            f = u.fn(c)
            if re.search(r"[<(\[]", T) or f is None or f.result_type.get_canonical().kind == TK.LVALUEREFERENCE or u.up(c) is None: continue
            t = fresh(u.src, "set"); o = c.extent.start.offset; ind = "\n" + _indent_at(u.src, o); block = u.up(c).kind == K.COMPOUND_STMT
            hit = [(*_whole(u, c), ("" if block else "{ ") + f"{T} {t} = {u.text(r)};{ind}{u.text(l)} = {t};{ind}return {t};" + ("" if block else " }"))]; skip.add(o); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "returned_sets"): continue
        n += 1; skip.clear()
    return n

"""V104: forms that turned up in a pool of 142 programs drawn at random, and in small programs written for each common part of the language.

  named_literals  `"a" + std::string("b") + c`: the made text gets a name just before the statement. `std::string s = std::string("x");` is `= "x"`
  text_tables     `std::vector<std::string> g(n, std::string(w, '.'));`, `resize(n, t)`, `assign(n, t)` of a table of texts or of the program's structs: a loop of push_back
  ctor_defaults   `Matrix(int r, int c, int v = int())`: the value is written where an object is made, and the constructor has no default
  plain_numbers   `std::map<uint32_t, uint64_t>`, `std::vector<std::size_t>`: `unsigned int`, `unsigned long`, the names the other rules know
  read_only       `void f(Vector& a)` that never changes a takes a `const Vector&`, and a method that changes nothing is const: the compiler says which can be
  tuple_compares  `std::tie(a, b) < std::tie(c, d)`, `std::make_tuple(..) == std::make_tuple(..)`: one test after the other
  named_tables    `std::set<char>(w.begin(), w.end()).size()`: a set, map or vector made on the way gets a name
  pair_compares   `p == q`, `p < q` of two pairs: their parts
  unused_templates   a template that nothing uses goes
  local_structs   a struct declared in a function stands before it
  digit_ranges    `for (char c : std::to_string(n)) ..`: the digits in an array of their own, without a text for each number
  named_ranges    `for (char c : std::to_string(n))`: the text gets a name
  call_operators  `acc(2.0)` of a class with operator(): a method with a name
  array_tables    `const std::array<std::array<int, 3>, 2> t = {{ .. }};` outside the functions: `const int t[2][3] = { .. };`
  char_choices    `char l = c ? '.' : 'O';`: an if
  struct_assigns  `b = F{x, y};` of a struct of numbers: `F t{x, y}; b = t;`
  unnamed_params  `double zero(double, double) { return 0; }`: the parameters get names
  key_casts       `m[i]` where i is a size_t and the keys are ints: `m[static_cast<int>(i)]`
  array_ranges    `f(a, a + 7)` of a template, where a is an array of 7 numbers: a vector, `f(a.begin(), a.end())`
  output_params   a parameter that is a std::back_inserter: the vector itself; `*out++ = x;` is `out.push_back(x);`
  stepped_finds   `*++std::find(v.begin(), v.end(), x)`: `*(std::find(v.begin(), v.end(), x) + 1)`
  local_aliases   `typedef .. T;` of a number in a function or class: each use says the type
  global_fills    `const std::map<char, int> value = {{'I', 1}, ..};` outside the functions: filled at the start of main
  whole_params    `void show(std::vector<std::vector<int>> m)` that never changes m takes it by const reference; `for (std::vector<int> v : m)` too
  one_letters     `std::string(1, st.top())`: `std::string one; one += st.top();`
  letter_assigns  `s = w[0];`, a letter given to a text: `char c = w[0]; s = ""; s += c;`
  global_params   texts and tables of texts outside the functions belong to main, which hands them to the functions that use them
  pair_gets       `std::get<0>(p)` of a pair: `p.first`
  long_lambdas    a lambda of several statements that the library is given only calls a function: `[&](int a, int b) { return topstack_fn1(a, b, v); }`
  type_names      a variable called like a struct (`matrix matrix = f();`) gets a name of its own
  list_params     a parameter `std::initializer_list<double> v` is a `const std::vector<double>& v`
  append_returns  `return out.append("x");`: `out += "x"; return out;`
  place_params    `const It& it` where It is an iterator of a vector: `It it`
  vector_swaps    `std::swap(a, b);`, `a.swap(b);` of vectors, texts or structs: through a third one
  element_sets    `v[at + j] = mul(a, b);` of a table of structs: the place and the value get names
  element_asks    `names[i].text.size()`: the text gets a name; in a while loop's test, inside the loop
  read_all        `std::copy(std::istream_iterator<T>(in), std::istream_iterator<T>(), std::back_inserter(v));` and a vector made from the two: `while (in >> x) v.push_back(x);`
  text_searches   `s.find_first_not_of(" ")`, find_first_of, find_last_of, find_last_not_of: a function of the program
  text_elements   `names[i] += "x";`, `p->text.pop_back();`: through a variable that names the same text
  listed_rows     `std::vector<std::vector<int>> all = {a, b, f(3)};`: one push_back for each row
  erase_steps     `it = v.erase(it);`: the later elements move by one, and `it` stays where it is

What does not compile afterwards is undone."""
import re
import clang.cindex as cl
import certify_rewrites as cr
import public_names
from certify_rewrites import _parse, K, _walk, _kids, _apply, _mine, _strip, _indent_at
from array_rewrites import Unit, _whole, fresh, refused, no_effects, nid, FUNC, LOOPS
from container_forms import _vec, _str

TK = cl.TypeKind
_NUM = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.CHAR_S, TK.UCHAR, TK.SCHAR, TK.SHORT, TK.USHORT, TK.BOOL, TK.DOUBLE, TK.FLOAT)
LIT = r'(?:"(?:\\.|[^"\\\n])*"\s*)+'
PLACE = r"(?:this->)?\w+(?:\.\w+)*"


def _block_stmt(u, c):
    """The statement of a block that c is somewhere in, also through a loop's head; None in a lambda."""
    x = c
    while True:
        p = u.parent.get(nid(x))
        if p is None or p.kind == K.LAMBDA_EXPR or p.kind in FUNC and x.kind != K.COMPOUND_STMT: return None
        if p.kind == K.COMPOUND_STMT: return x
        x = p


def named_literals(path, flags):
    n = 0; skip = set()
    while n < 80:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb'(?:std::)?string\s*[({]\s*"', u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CXX_FUNCTIONAL_CAST_EXPR or not _mine(c, path) or not _str(c.type) or c.extent.start.offset in skip or u.fn(c) is None: continue
            m = re.fullmatch(rf"(?:std::)?string\s*[({{]\s*({LIT})[)}}]", u.text(c), re.S)
            if not m or "\\0" in m[1]: continue
            p = u.up(c); a, b = c.extent.start.offset, c.extent.end.offset
            while p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR and p.extent.start.offset == a: p = u.up(p)
            if p is not None and p.kind == K.VAR_DECL and re.search(r"=\s*$", u.src[p.extent.start.offset:a].decode(errors="replace")) and _str(p.type) and "auto" not in u.src[p.extent.start.offset:a].decode(errors="replace"): hit = [(a, b, m[1].strip())]
            else:
                st = _block_stmt(u, c)
                if st is None or st.extent.start.offset == a: skip.add(a); continue
                o = st.extent.start.offset; t = fresh(u.src, "lit"); hit = [(o, o, f"std::string {t} = {m[1].strip()};\n{_indent_at(u.src, o)}"), (a, b, t)]
            skip.add(a); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "named_literals"): continue
        n += 1; skip.clear()
    return n


def _own_struct(u, c, T):
    t = (c.type if c.kind == K.VAR_DECL else _kids(_kids(c)[0])[0].type).get_canonical()
    if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
    e = t.get_template_argument_type(0).get_canonical()
    return e.kind == TK.RECORD and re.fullmatch(r"\w+", T) is not None and _mine(e.get_declaration(), u.path)


def text_tables(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"vector" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if not _mine(c, path) or c.extent.start.offset in skip or u.fn(c) is None: continue
            T = _vec(c.type) if c.kind == K.VAR_DECL else _vec(_kids(_kids(c)[0])[0].type) if c.kind == K.CALL_EXPR and c.spelling in ("resize", "assign") and _kids(c) and _kids(_kids(c)[0]) else None
            if T is None or T != "std::string" and not _own_struct(u, c, T): continue
            if c.kind == K.VAR_DECL and c.type.kind not in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE):
                p = u.parent.get(nid(c))
                if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or re.match(r"\s*(?:static|const\s+static|constexpr)\b", u.text(p)): continue
                k = next((x for x in (y for y, _ in _walk(c)) if x.kind == K.CALL_EXPR and x.spelling == "vector"), None)
                a = [x for x in k.get_arguments() if x.extent.end.offset > x.extent.start.offset] if k is not None else []
                if not 1 <= len(a) <= 2 or "{" in u.text(c).split(c.spelling, 1)[-1].split("(")[0] or "=" in u.text(c).split("(")[0] and "auto" in u.text(c) or not re.search(rf"\b{c.spelling}\s*\(|=\s*std::vector\s*<\s*[\w:]+\s*>\s*\(", u.text(c)) or T != "std::string" and len(a) != 2: continue
                if a[0].type.get_canonical().kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG): continue
                v, head, at = c.spelling, f"std::vector<{T}> {c.spelling};", _whole(u, p)
            elif c.kind == K.CALL_EXPR and c.spelling in ("resize", "assign") and u.is_stmt(c):
                a = [x for x in c.get_arguments() if x.extent.end.offset > x.extent.start.offset]; v = u.text(_kids(_kids(c)[0])[0]).strip()
                if not re.fullmatch(PLACE, v) or not 1 <= len(a) <= 2 or T != "std::string" and len(a) != 2 or a[0].type.get_canonical().kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG): continue
                head, at = f"{v}.clear();" if c.spelling == "assign" else "", _whole(u, c)
            else: continue
            nl = "\n" + _indent_at(u.src, at[0]); m, i, t = fresh(u.src, "n"), fresh(u.src, "i"), fresh(u.src, "same")
            one = u.text(a[1]).strip() if len(a) == 2 else '""'
            pre = f"{T} {t} = {one};{nl}" if len(a) == 2 else ""; one = t if len(a) == 2 else one
            rest = f"for (int {i} = 0; {i} < {m}; {i}++) {{ {v}.push_back({one}); }}"
            if not head: rest = f"while (static_cast<int>({v}.size()) > {m}) {{ {v}.pop_back(); }}{nl}for (int {i} = static_cast<int>({v}.size()); {i} < {m}; {i}++) {{ {v}.push_back({one}); }}"
            hit = [(*at, f"int {m} = static_cast<int>({u.text(a[0])});{nl}{pre}{head}{nl if head else ''}{rest}")]; skip.add(c.extent.start.offset); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "text_tables"): continue
        n += 1; skip.clear()
    return n


def _constant(t, T):
    """The default value t written out, or None when it is not a constant."""
    t = t.strip()
    if re.fullmatch(r'"(?:\\.|[^"\\\n])*"|-?[\d.]+(?:[eE][-+]?\d+)?\w*|true|false|\'(?:\\.|[^\'\\])\'|nullptr|NULL', t): return t
    if re.fullmatch(r"(?:int|unsigned|long|size_t|std::size_t|short|T)\s*\(\s*\)|\{\s*\}", t) and T in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG): return "0"
    if re.fullmatch(r"(?:double|float)\s*\(\s*\)|\{\s*\}", t) and T in (TK.DOUBLE, TK.FLOAT): return "0.0"
    if re.fullmatch(r"(?:std::)?string\s*\(\s*\)", t): return '""'
    return None


def ctor_defaults(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags)
        if u.errs: return n
        fs = {}
        for c, _ in _walk(u.tu.cursor):
            if c.kind in (K.CONSTRUCTOR, K.CXX_METHOD) and _mine(c, path) and c.extent.start.offset < c.extent.end.offset and c.canonical.hash not in skip: fs.setdefault(c.canonical.hash, {})[c.extent.start.offset] = c
        hit = None
        for h, ds in fs.items():
            ps = []
            for d in ds.values():
                for i, p in enumerate(d.get_arguments()):
                    m = re.match(r"\s*=\s*(.*)$", u.src[p.location.offset + len(p.spelling):p.extent.end.offset].decode(errors="replace"), re.S)
                    if m: ps.append((i, p, _constant(m[1], p.type.get_canonical().kind)))
            if not ps: continue
            skip.add(h); d = next(iter(ds.values()))
            if any(t is None or not p.spelling for _, p, t in ps) or d.kind == K.CXX_METHOD and d.is_virtual_method(): continue
            text = {i: t for i, _, t in ps}; k = len(list(d.get_arguments())); first = min(text)
            if set(text) != set(range(first, k)): continue
            edits, ok = {}, True
            for c, p in _walk(u.tu.cursor):
                if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.canonical.hash != h or not _mine(c, path): continue
                a, b = c.extent.start.offset, c.extent.end.offset
                have = [x for x in c.get_arguments() if x.extent.end.offset > x.extent.start.offset and a <= x.extent.start.offset and x.extent.end.offset <= b and not any(x.extent.start.offset == q.extent.start.offset for _, q, _ in ps)]
                if len(have) == k: continue
                if len(have) < first: ok = False; break
                more = ", ".join(text[i] for i in range(len(have), k)); last = u.src[b - 1:b]
                if last in (b")", b"}"): edits[b - 1] = (b - 1, b - 1, (", " if have else "") + more)
                elif p.kind == K.VAR_DECL and not have and p.type.get_canonical().kind == TK.RECORD and re.fullmatch(rf"[\w:<>,\s]+\s{p.spelling}", u.text(p)): edits[p.extent.end.offset] = (p.extent.end.offset, p.extent.end.offset, f"({more})")
                else: ok = False; break
            # an object made without a word (a field, an element of a table, a base) has no place for it
            if d.kind == K.CONSTRUCTOR and first == 0:
                S = d.semantic_parent
                for c, _ in _walk(u.tu.cursor):
                    if not _mine(c, path): continue
                    t = c.type.get_canonical().spelling if c.kind in (K.FIELD_DECL, K.VAR_DECL) else ""
                    if c.kind == K.CXX_BASE_SPECIFIER and c.type.get_canonical().get_declaration().hash == S.hash: ok = False
                    if c.kind in (K.FIELD_DECL, K.VAR_DECL) and c.type.get_canonical().kind != TK.RECORD and re.search(rf"\b{S.spelling}\b", t) and "[" in t: ok = False
                    if c.kind == K.FIELD_DECL and c.type.get_canonical().kind == TK.RECORD and c.type.get_canonical().get_declaration().hash == S.hash: ok = False
            if not ok: continue
            for _, p, _ in ps: edits[p.location.offset] = (p.location.offset + len(p.spelling), p.extent.end.offset, "")
            hit = sorted(edits.values()); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "ctor_defaults"): continue
        n += 1
    return n


def tuple_compares(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\b(?:tie|make_tuple|make_pair|forward_as_tuple)\s*\(", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or not re.fullmatch(r"operator(?:<|>|<=|>=|==|!=|<=>)", c.spelling) or not _mine(c, path) or c.extent.start.offset in skip or u.fn(c) is None: continue
            z = sorted(c.get_arguments(), key=lambda x: x.extent.start.offset)
            if len(z) != 2: continue
            sides = []
            for x in z:
                x = _strip(x)
                while x.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR) and x.spelling not in ("tie", "make_tuple", "make_pair", "forward_as_tuple") and len(_kids(x)) == 1: x = _strip(_kids(x)[0])
                if x.kind == K.CALL_EXPR and x.spelling in ("tie", "make_tuple", "make_pair", "forward_as_tuple"): sides.append(list(x.get_arguments()))
            if len(sides) != 2 or len(sides[0]) != len(sides[1]) or not sides[0]: continue
            op = re.sub(r"/\*.*?\*/|//[^\n]*|\s", "", u.src[z[0].extent.end.offset:z[1].extent.start.offset].decode(errors="replace"), flags=re.S)
            if op not in ("<", ">", "<=", ">=", "==", "!="): continue
            pre, st, texts = "", u.stmt(c), []
            for x in sides[0] + sides[1]:
                t = u.text(x).strip()
                if not no_effects(x):
                    T = x.type.get_canonical().spelling
                    if st is None or u.maybe(c, st) or not re.fullmatch(r"(?:const )?(?:unsigned |long |short )*(?:int|long|char|double|float|bool|short)", T): break
                    k = fresh(u.src, "side"); pre += f"{T.replace('const ', '')} {k} = {t};\n{_indent_at(u.src, st.extent.start.offset)}"; t = k
                texts.append(t if re.fullmatch(r"[\w.]+(?:\[\w+\])?(?:\.\w+)*", t) else f"({t})")
            if len(texts) != 2 * len(sides[0]): continue
            m = len(sides[0]); A, B = texts[:m], texts[m:]
            if op in ("==", "!="): e = " && ".join(f"{a} == {b}" for a, b in zip(A, B)); e = f"({e})" if op == "==" else f"!({e})"
            else:
                if op in (">", "<="): A, B = B, A
                e = f"{A[-1]} < {B[-1]}"
                for a, b in list(zip(A, B))[-2::-1]: e = f"{a} < {b} || (!({b} < {a}) && ({e}))"
                e = f"({e})" if op in ("<", ">") else f"!({e})"
            hit = ([(st.extent.start.offset, st.extent.start.offset, pre)] if pre else []) + [(c.extent.start.offset, c.extent.end.offset, e)]; skip.add(c.extent.start.offset); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "tuple_compares"): continue
        n += 1; skip.clear()
    return n


def named_tables(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\b(?:set|map|unordered_set|unordered_map|vector)\s*<[^;{}]*>\s*[({]", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind not in (K.CXX_FUNCTIONAL_CAST_EXPR, K.CALL_EXPR) or not _mine(c, path) or c.extent.start.offset in skip or u.fn(c) is None: continue
            t = u.text(c); m = re.match(r"((?:std::)?(?:set|unordered_set|map|unordered_map|vector)\s*<[^;{}()]*>)\s*([({].*[)}])$", t, re.S)
            if not m or not re.match(r"std::(?:set|unordered_set|map|unordered_map|vector)<", c.type.get_canonical().spelling): continue
            p = u.up(c)
            while p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR and p.extent.start.offset == c.extent.start.offset: p = u.up(p)
            st = u.stmt(c)
            if p is None or p.kind != K.MEMBER_REF_EXPR or st is None or u.maybe(c, st) or st.extent.start.offset == c.extent.start.offset: continue      # (an argument or a value: vector_values and container_forms)
            o = st.extent.start.offset; k = fresh(u.src, "table"); hit = [(o, o, f"{m[1]} {k}{m[2]};\n{_indent_at(u.src, o)}"), (c.extent.start.offset, c.extent.end.offset, k)]; skip.add(c.extent.start.offset); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "named_tables"): continue
        n += 1; skip.clear()
    return n


NAMES = {"uint32_t": "unsigned int", "int32_t": "int", "uint64_t": "unsigned long", "int64_t": "long", "size_t": "unsigned long", "uint16_t": "unsigned short", "int16_t": "short", "ptrdiff_t": "long", "uint8_t": "unsigned char", "int8_t": "signed char"}
_NAME = re.compile(r"(?<![\w:])(?:std\s*::\s*)?(" + "|".join(NAMES) + r")\b")


def plain_numbers(path, flags):
    src = path.read_bytes(); t = src.decode(errors="surrogateescape")
    if not _NAME.search(t) or re.search(rf"\b(?:using|typedef)\b[^;]*\b(?:{'|'.join(NAMES)})\s*[;=]", t): return 0
    b = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|#[^\n]*', lambda m: re.sub(r"[^\n]", " ", m[0]), t, flags=re.S); out, k = [], 0
    for m in re.finditer(r"\b(?:vector|map|set|unordered_map|unordered_set|pair|list|deque|queue|stack|priority_queue|array|tuple|optional|function)\s*<", b):
        d, i = 0, m.end() - 1
        while i < len(b) and b[i] not in ";{":
            d += (b[i] == "<") - (b[i] == ">")
            if d == 0: break
            i += 1
        if d == 0: out += [(m.end() + x.start(), m.end() + x.end(), NAMES[x[1]]) for x in _NAME.finditer(b[m.end():i])]
    for a, e, w in sorted(set(out), reverse=True): t = t[:a] + w + t[e:]
    if not out: return 0
    path.write_bytes(t.encode(errors="surrogateescape"))
    return 0 if refused(path, src, flags, "plain_numbers") else len(set(out))


def pair_compares(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"pair" not in u.src: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("operator==", "operator!=", "operator<", "operator>", "operator<=>") or not _mine(c, path) or u.fn(c) is None or any(a <= c.extent.start.offset < b for a, b, _ in edits): continue
        z = sorted(c.get_arguments(), key=lambda x: x.extent.start.offset)
        if len(z) != 2 or not all(re.match(r"(?:const )?std::pair<", (x.type.get_pointee() if x.type.kind == TK.LVALUEREFERENCE else x.type).get_canonical().spelling) for x in z) or not all(no_effects(x) and re.fullmatch(r"[\w.\[\]]+", u.text(x).strip()) for x in z): continue
        op = u.src[z[0].extent.end.offset:z[1].extent.start.offset].decode(errors="replace").strip(); a, b = (u.text(x).strip() for x in z)
        if op in ("==", "!="): t = ("!" if op == "!=" else "") + f"({a}.first == {b}.first && {a}.second == {b}.second)"
        elif op in ("<", ">"):
            if op == ">": a, b = b, a
            t = f"({a}.first < {b}.first || (!({b}.first < {a}.first) && {a}.second < {b}.second))"
        else: continue
        edits.append((c.extent.start.offset, c.extent.end.offset, t))
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "pair_compares") else len(edits)


def erase_steps(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or b"erase" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "erase" or not _mine(c, path) or c.extent.start.offset in skip or not _kids(c) or not _kids(_kids(c)[0]): continue
            o = _kids(_kids(c)[0])[0]; T = _vec(o.type); a = [x for x in c.get_arguments() if u.text(x)]; v = u.text(o).strip()
            if T is None or len(a) != 1 or not re.fullmatch(PLACE, v) or "__normal_iterator" not in a[0].type.get_canonical().spelling: continue
            t = u.text(a[0]).strip(); p = u.up(c); to = None
            if u.is_stmt(c): at = _whole(u, c)
            elif p is not None and p.kind == K.CALL_EXPR and p.spelling == "operator=" and u.is_stmt(p) and re.fullmatch(r"\w+", u.text(list(p.get_arguments())[0]).strip()): at = _whole(u, p); to = u.text(list(p.get_arguments())[0]).strip()
            else: continue
            if not re.fullmatch(r"\w+", t): continue                                          # (`v.begin() + k`: container_forms)
            nl = "\n" + _indent_at(u.src, at[0]); k, i = fresh(u.src, "gone"), fresh(u.src, "i"); size = f"static_cast<int>({v}.size())"
            hit = [(*at, f"int {k} = static_cast<int>({t} - {v}.begin());{nl}for (int {i} = {k}; {i} < {size} - 1; {i}++) {{ {v}[{i}] = {v}[{i} + 1]; }}{nl}{v}.pop_back();" + (f"{nl}{to} = {v}.begin() + {k};" if to else ""))]
            skip.add(c.extent.start.offset); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "erase_steps"): continue
        n += 1; skip.clear()
    return n


_CHANGED = r"(?:\s*(?:[-+*/%&|^]|<<|>>)?=(?!=)|\s*(?:\+\+|--)|\s*\.\s*(?:push_back|emplace_back|pop_back|clear|resize|assign|insert|erase|swap|push_front|pop_front|push|pop|append)\s*\()"


def _points(d):
    """A class with a pointer in it: a const one can still change what it points to."""
    return any(k.kind == K.FIELD_DECL and k.type.get_canonical().kind in (TK.POINTER, TK.LVALUEREFERENCE) for k in _kids(d)) if d is not None else False


def read_only(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    groups = {}
    for d, _ in _walk(u.tu.cursor):
        if d.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR) or not _mine(d, path) or d.spelling == "main" or d.kind == K.CXX_METHOD and d.is_virtual_method() or public_names.keeps(d): continue
        h, body = d.canonical.hash, next((k for k in _kids(d) if k.kind == K.COMPOUND_STMT), None); t = u.text(body) if body is not None else ""
        for i, p in enumerate(d.get_arguments()):
            r = p.type.get_pointee() if p.type.kind == TK.LVALUEREFERENCE else None
            if r is None or r.is_const_qualified() or r.get_canonical().is_const_qualified() or not p.spelling and body is not None or r.get_canonical().kind in (TK.POINTER, TK.CONSTANTARRAY, TK.INCOMPLETEARRAY): continue
            if r.get_canonical().kind == TK.RECORD and _points(r.get_canonical().get_declaration()): continue
            if re.search(r"stream|random|mersenne|linear_cong|distribution", r.get_canonical().spelling): continue
            g = groups.setdefault((h, i), [[], True]); g[0].append((p.extent.start.offset, "const "))
            if p.spelling and re.search(rf"(?<![\w.>])(?:(?:\+\+|--)\s*{p.spelling}\b|{p.spelling}(?:\.\w+|\[[^\[\]]*\])*{_CHANGED}|&\s*{p.spelling}\b(?!\s*&))|>>\s*{p.spelling}\b|swap\s*\([^()]*\b{p.spelling}\b", t): g[1] = False
        if d.kind == K.CXX_METHOD and not _points(d.semantic_parent) and not d.is_static_method() and not d.is_const_method() and not d.spelling.startswith("operator="):
            ps = list(d.get_arguments()); at = ps[-1].extent.end.offset if ps else d.location.offset + len(d.spelling); q = u.src.find(b")", at)
            if q > 0 and re.match(rb"\)\s*(?:\{|;|override|noexcept|final|->|:)", u.src[q:]): groups.setdefault((h, -1), [[], True])[0].append((q + 1, " const"))
    todo = [g[0] for g in groups.values() if g[1] and g[0]]
    if not todo: return 0
    tries = [24]
    def fits(gs):
        """The groups of gs that can stay together."""
        if not gs or tries[0] <= 0: return []
        tries[0] -= 1; put(gs + kept)
        if not _parse(path, flags)[1]: return gs
        if len(gs) == 1: return []
        m, was = len(gs) // 2, len(kept); a = fits(gs[:m]); kept.extend(a); b = fits(gs[m:]); del kept[was:]
        return a + b
    def put(gs):
        out = u.src
        for o, w in sorted({e for g in gs for e in g}, reverse=True): out = out[:o] + w.encode() + out[o:]
        path.write_bytes(out)
    kept = []; good = []
    for _ in range(3):                                                               # (a const method may let another one be const)
        new = fits([g for g in todo if g not in good])
        if not new: break
        good += new; kept[:] = good
    put(good)
    if not good or _parse(path, flags)[1]: path.write_bytes(u.src); return 0
    return len(good)


def listed_rows(path, flags):
    n = 0; skip = set()
    while n < 30:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"vector\s*<\s*(?:std::)?vector", u.src): return n
        for d, p in _walk(u.tu.cursor):
            if d.kind != K.VAR_DECL or not _mine(d, path) or d.extent.start.offset in skip or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or u.fn(d) is None or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT: continue
            if not re.match(r"(?:const )?std::vector<std::vector<(?!std::vector<)", d.type.get_canonical().spelling) or re.match(r"\s*(?:static|constexpr)\b", u.text(p)): continue
            t = u.text(d); m = re.fullmatch(rf"(.*?\b{d.spelling})\s*=?\s*\{{(.*)\}}\s*", t, re.S)
            if not m or "auto" in m[1]: continue
            from lambdas import _split
            es = _split(m[2])
            if not es or len(es) > 40 or all(e.startswith("{") for e in es) or any(re.search(rf"\b{d.spelling}\b", e) for e in es) or re.match(r"[\w.]+\s*,\s*std::vector", m[2].strip()) or re.search(r"\b(?:begin|end)\s*\(", es[0]): continue
            T = re.sub(r"^\s*(?:const\s+)?", "", m[1]); w = re.match(r"(.*)\b" + d.spelling + "$", T, re.S)[1].strip(); row = re.sub(r"^(?:std::)?vector\s*<(.*)>$", r"\1", w, flags=re.S).strip()
            nl = "\n" + _indent_at(u.src, p.extent.start.offset); out = [f"{T};"]
            for e in es:
                if re.fullmatch(r"\w+", e): out.append(f"{d.spelling}.push_back({e});")
                else: r = fresh(u.src, "row"); out += [f"{row} {r} = {e};", f"{d.spelling}.push_back({r});"]
            hit = [(*_whole(u, p), nl.join(out))]; skip.add(d.extent.start.offset); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "listed_rows"): continue
        n += 1; skip.clear()
    return n


def text_elements(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or b"topstack::Str" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.extent.start.offset in skip or not u.is_stmt(c): continue
            if c.spelling == "operator+=": x = list(c.get_arguments())[0]
            elif c.spelling in ("push_back", "pop_back", "append", "append_int", "append_double", "clear", "truncate") and _kids(c) and _strip(_kids(c)[0]).kind == K.MEMBER_REF_EXPR and _kids(_strip(_kids(c)[0])): x = _kids(_strip(_kids(c)[0]))[0]
            else: continue
            x = _strip(x)
            if re.sub(r"^const ", "", x.type.get_canonical().spelling) != "topstack::Str" or x.kind == K.DECL_REF_EXPR or x.kind == K.MEMBER_REF_EXPR and (not _kids(x) or re.fullmatch(r"\w+(?:\.\w+)*", u.text(x).strip())): continue
            a, b = c.extent.start.offset, c.extent.end.offset; t = fresh(u.src, "text"); skip.add(a)
            hit = [(a, a, f"topstack::Str {t} = {u.text(x)};\n{_indent_at(u.src, a)}"), (x.extent.start.offset, x.extent.end.offset, t)]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "text_elements"): continue
        n += 1; skip.clear()
    return n


SCAN = """// std::string's find_first_of (in: true) and find_first_not_of (in: false), from a place on
static std::size_t topstack_scan(const std::string& s, const std::string& letters, int from, bool in) {
    int n = static_cast<int>(s.size());
    int m = static_cast<int>(letters.size());
    int i = from;
    while (i >= 0 && i < n) {
        char c = s[i];
        bool has = false;
        for (int j = 0; j < m; j++) { char d = letters[j]; if (c == d) { has = true; } }
        if (has == in) { return static_cast<std::size_t>(i); }
        i = i + 1;
    }
    return std::string::npos;
}
"""
SCAN_ONE = """// find_first_of and find_first_not_of of one letter, and find_last_of and find_last_not_of
static std::size_t topstack_scan_letter(const std::string& s, char letter, int from, bool in) {
    int n = static_cast<int>(s.size());
    int i = from;
    while (i >= 0 && i < n) {
        char c = s[i];
        if ((c == letter) == in) { return static_cast<std::size_t>(i); }
        i = i + 1;
    }
    return std::string::npos;
}
"""
SCAN_BACK_ONE = """static std::size_t topstack_scan_back_letter(const std::string& s, char letter, int from, bool in) {
    int n = static_cast<int>(s.size());
    int i = from;
    if (i < 0 || i >= n) { i = n - 1; }
    while (i >= 0 && i < n) {
        char c = s[i];
        if ((c == letter) == in) { return static_cast<std::size_t>(i); }
        i = i - 1;
    }
    return std::string::npos;
}
"""
SCAN_BACK = """// find_last_of and find_last_not_of
static std::size_t topstack_scan_back(const std::string& s, const std::string& letters, int from, bool in) {
    int n = static_cast<int>(s.size());
    int m = static_cast<int>(letters.size());
    int i = from;
    if (i < 0 || i >= n) { i = n - 1; }
    while (i >= 0 && i < n) {
        char c = s[i];
        bool has = false;
        for (int j = 0; j < m; j++) { char d = letters[j]; if (c == d) { has = true; } }
        if (has == in) { return static_cast<std::size_t>(i); }
        i = i - 1;
    }
    return std::string::npos;
}
"""


def text_searches(path, flags):
    from common_forms import _before_functions
    n = 0
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\bfind_(?:first|last)_", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling not in ("find_first_of", "find_first_not_of", "find_last_of", "find_last_not_of") or not _mine(c, path) or not _kids(c) or not _kids(_kids(c)[0]): continue
            o = _kids(_kids(c)[0])[0]; a = [x for x in c.get_arguments() if x.extent.end.offset > x.extent.start.offset and x.extent.start.offset > c.extent.start.offset]
            if not _str(o.type) or not 1 <= len(a) <= 2 or b"->" in u.src[o.extent.end.offset:a[0].extent.start.offset]: continue
            back = "last" in c.spelling; t = u.text(a[0]).strip(); k = a[0].type.get_canonical().kind
            one = k in (TK.CHAR_S, TK.SCHAR)
            f = ("-1" if back else "0") if len(a) == 1 else f"static_cast<int>({u.text(a[1])})"
            name = ("topstack_scan_back" if back else "topstack_scan") + ("_letter" if one else "")
            hit = [(c.extent.start.offset, c.extent.end.offset, f"{name}({u.text(o)}, {t}, {f}, {'false' if 'not' in c.spelling else 'true'})")]
            if f"{name}(const std::string&".encode() not in u.src: p = _before_functions(u.tu, path); hit.append((p, p, ((SCAN_BACK_ONE if back else SCAN_ONE) if one else SCAN_BACK if back else SCAN) + "\n"))
            break
        if hit is None: return n
        if b"#include <string>" not in u.src: hit.append((0, 0, "#include <string>\n"))
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "text_searches"): return n
        n += 1
    return n


_IN = r"(?:std::)?istream_iterator\s*<\s*([\w:]+)\s*>\s*[({]\s*(\w+(?:::\w+)?)\s*[)}]\s*,\s*(?:(?:std::)?istream_iterator\s*<\s*[\w:]+\s*>\s*(?:\(\s*\)|\{\s*\})|\{\s*\})"


def read_all(path, flags):
    src = path.read_bytes(); t = src.decode(errors="surrogateescape")
    if "istream_iterator" not in t: return 0
    n = [0]
    def loop(ind, T, s, v):
        n[0] += 1; x = fresh(src, "read"); T = "std::string" if T in ("string", "std::string") else T
        return f"{ind}{T} {x}{'' if T == 'std::string' else ' = 0'};\n{ind}while ({s} >> {x}) {{ {v}.push_back({x}); }}"
    t = re.sub(r"^([ \t]*)(?:std::)?copy\s*\(\s*" + _IN + r"\s*,\s*(?:std::)?back_inserter\s*\(\s*([\w.]+)\s*\)\s*\)\s*;", lambda m: loop(m[1], m[2], m[3], m[4]), t, flags=re.M)
    t = re.sub(r"^([ \t]*)(?:const\s+)?((?:std::)?vector\s*<\s*[\w:]+\s*>)\s+(\w+)\s*[({]\s*\(?\s*" + _IN + r"\s*[)}]\s*;", lambda m: f"{m[1]}{m[2]} {m[3]};\n" + loop(m[1], m[4], m[5], m[3]), t, flags=re.M)
    if not n[0]: return 0
    path.write_bytes(t.encode(errors="surrogateescape"))
    return 0 if refused(path, src, flags, "read_all") else n[0]


def element_sets(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"vector" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "operator=" or not _mine(c, path) or not u.is_stmt(c) or c.extent.start.offset in skip: continue
            a = list(c.get_arguments())
            if len(a) != 2: continue
            l, r = _strip(a[0]), _strip(a[1])
            while r.kind == K.UNEXPOSED_EXPR and len(_kids(r)) == 1: r = _strip(_kids(r)[0])
            t = c.type.get_canonical(); t = t.get_pointee().get_canonical() if t.kind == TK.LVALUEREFERENCE else t
            if t.kind != TK.RECORD or not _mine(t.get_declaration(), path) or l.kind != K.CALL_EXPR or l.spelling != "operator[]" or r.kind != K.CALL_EXPR or r.referenced is None or r.referenced.kind == K.CONSTRUCTOR or r.spelling == "operator[]": continue
            i = list(l.get_arguments())[1]; w = u.text(i).strip(); T = t.spelling.replace("(anonymous namespace)::", "")
            if not no_effects(i) or not re.fullmatch(r"\w+", T): continue
            o = c.extent.start.offset; nl = "\n" + _indent_at(u.src, o); v = fresh(u.src, "value"); pre = f"{T} {v} = {u.text(a[1])};{nl}"; ed = []
            if not re.fullmatch(r"\w+", w): k = fresh(u.src, "place"); pre += f"int {k} = static_cast<int>({w});{nl}"; ed.append((i.extent.start.offset, i.extent.end.offset, k))
            hit = [(o, o, pre), *ed, (a[1].extent.start.offset, a[1].extent.end.offset, v)]; skip.add(o); break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "element_sets"): continue
        n += 1; skip.clear()
    return n


def element_asks(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or b"topstack::Str" not in u.src and b"enum" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in u.defs and c.extent.start.offset not in skip and u.fn(c) is not None:      # `name(colours[i])` of an enum
                e = next((z for z in c.get_arguments() if z.type.get_canonical().kind == TK.ENUM and "[" in u.text(z) and no_effects(z)), None); st = u.stmt(c)
                if e is not None and st is not None and not u.maybe(c, st):
                    t = fresh(u.src, "name"); o = st.extent.start.offset; hit = [(o, o, f"{e.type.get_canonical().spelling.replace('(anonymous namespace)::', '')} {t} = {u.text(e)};\n{_indent_at(u.src, o)}"), (e.extent.start.offset, e.extent.end.offset, t)]; skip.add(c.extent.start.offset); break
            if c.kind != K.CALL_EXPR or c.spelling not in ("size", "empty", "find", "substr", "operator[]", "length") or not _mine(c, path) or c.extent.start.offset in skip or u.fn(c) is None: continue
            m = _strip(_kids(c)[0]) if _kids(c) else None
            x = _strip(list(c.get_arguments())[0]) if c.spelling == "operator[]" else _strip(_kids(m)[0]) if m is not None and m.kind == K.MEMBER_REF_EXPR and _kids(m) else None
            if x is None or re.sub(r"^const ", "", x.type.get_canonical().spelling) != "topstack::Str" or "[" not in u.text(x) or not no_effects(x): continue
            t = fresh(u.src, "text"); a, b = x.extent.start.offset, x.extent.end.offset; skip.add(c.extent.start.offset); st = u.stmt(c)
            if st is not None and not u.maybe(c, st) and st.kind != K.DECL_STMT or st is not None and st.kind == K.DECL_STMT:
                o = st.extent.start.offset; hit = [(o, o, f"topstack::Str {t} = {u.text(x)};\n{_indent_at(u.src, o)}"), (a, b, t)]; break
            w = c
            while w is not None and not (w.kind == K.WHILE_STMT): w = u.parent.get(nid(w)) if w.kind not in FUNC else None
            if w is None or not _kids(w)[0].extent.start.offset <= a < _kids(w)[0].extent.end.offset or _kids(w)[-1].kind != K.COMPOUND_STMT or u.maybe(c, w): continue
            q, d = _kids(w)[0], _kids(w)[-1]; e = u.src[q.extent.start.offset:a].decode() + t + u.src[b:q.extent.end.offset].decode(); o = d.extent.start.offset + 1; ind = _indent_at(u.src, w.extent.start.offset) + "    "
            hit = [(q.extent.start.offset, q.extent.end.offset, "true"), (o, o, f"\n{ind}topstack::Str {t} = {u.text(x)};\n{ind}if (!({e})) {{ break; }}")]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "element_asks"): continue
        n += 1; skip.clear()
    return n


def vector_swaps(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"swap" not in u.src: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("swap", "iter_swap") or not _mine(c, path) or not u.is_stmt(c) or c.referenced is None or _mine(c.referenced, path) or u.fn(c) is None: continue
        a = list(c.get_arguments()); m = _strip(_kids(c)[0])
        if len(a) == 1 and m.kind == K.MEMBER_REF_EXPR and _kids(m): a = [_kids(m)[0], a[0]]
        if len(a) != 2 or not all(no_effects(x) and re.fullmatch(r"[\w.\[\]+\- ()<>:]+", u.text(x).strip()) for x in a) or c.spelling == "iter_swap": continue
        t = a[0].type.get_canonical(); t = t.get_pointee().get_canonical() if t.kind == TK.LVALUEREFERENCE else t; T = _vec(t)
        if T is not None: T = _table_name(t) if "std::vector<" in T or "<" in T else f"std::vector<{T}>"
        elif _str(t): T = "std::string"
        elif t.kind == TK.RECORD and _mine(t.get_declaration(), path): T = t.spelling.replace("(anonymous namespace)::", "")
        if T is None or T != "std::string" and not T.startswith("std::vector<") and not re.fullmatch(r"\w+", T): continue
        if T.startswith("std::vector<") and not all(re.fullmatch(PLACE, u.text(x).strip()) for x in a): continue
        x, y = (u.text(z).strip() for z in a); v = fresh(u.src, "swap"); nl = "\n" + _indent_at(u.src, c.extent.start.offset)
        edits.append((*_whole(u, c), f"{T} {v};{nl}{v} = {x};{nl}{x} = {y};{nl}{y} = {v};" if T.startswith("std::vector<") else f"{T} {v} = {x};{nl}{x} = {y};{nl}{y} = {v};"))
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "vector_swaps") else len(edits)


def _table_name(t):
    import row_tables
    T = row_tables._table(t); return f"std::vector<std::vector<{T}>>" if T else None


def unused_templates(path, flags):
    n = 0
    while n < 30:
        u = Unit(path, flags); hit = None
        if u.errs or b"template" not in u.src and b"std::function" not in u.src: return n
        code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', b"", u.src, flags=re.S)
        takers = [f for f in u.fns if f.kind == K.FUNCTION_DECL and f.spelling != "main" and any(re.match(r"(?:const )?std::function<", q.type.get_canonical().spelling.replace("&", "")) for q in f.get_arguments())]
        for c in u.templates + takers:                                           # (and a function that takes a std::function, when every call got a copy of its own)
            if c.kind not in (K.FUNCTION_TEMPLATE, K.CLASS_TEMPLATE, K.FUNCTION_DECL) or not c.spelling or not re.fullmatch(r"\w+", c.spelling) or c.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
            own = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', b"", u.src[c.extent.start.offset:c.extent.end.offset], flags=re.S); w = rb"\b" + c.spelling.encode() + rb"\b"
            if len(re.findall(w, code)) == len(re.findall(w, own)): hit = [(c.extent.start.offset, c.extent.end.offset + (u.src[c.extent.end.offset:c.extent.end.offset + 1] == b";"), "")]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "unused_templates"): return n
        n += 1
    return n


def local_structs(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\b(?:struct|class|enum)\b", u.src): return n
        for c, p in _walk(u.tu.cursor):
            if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL, K.ENUM_DECL) or not _mine(c, path) or not c.is_definition() or p is None or p.kind != K.DECL_STMT or not c.spelling or "(" in c.spelling or c.spelling in skip: continue
            f = u.fn(p); a, b = p.extent.start.offset, p.extent.end.offset
            if f is None or len(_kids(p)) != 1: continue
            others = [d for d, _ in _walk(u.tu.cursor) if d.spelling == c.spelling and d.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.ENUM_DECL, K.FUNCTION_DECL, K.VAR_DECL, K.CLASS_TEMPLATE) and d.location.offset != c.location.offset and _mine(d, path)]
            skip.add(c.spelling)
            if others: continue
            top = f
            while u.parent.get(nid(top)) is not None and u.parent[nid(top)].kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): top = u.parent[nid(top)]
            o = top.extent.start.offset; text = u.src[a:b].decode(errors="replace")
            if not public_names.one_program(): text = f"namespace {{\n{text}\n}}  // namespace"                # V105: another file may have a struct of that name
            hit = [(o, o, text + "\n\n"), (a, b, "")]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "local_structs"): continue
        n += 1
    return n


def digit_ranges(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"to_string" not in u.src: return n
        for c, p in _walk(u.tu.cursor):
            if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT or c.extent.start.offset in skip: continue
            e = next((k for k in _kids(c) if k.kind.is_expression() and not k.kind == K.COMPOUND_STMT), None); v = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None); b = _kids(c)[-1]
            x = _strip(e) if e is not None else None
            while x is not None and x.kind == K.UNEXPOSED_EXPR and len(_kids(x)) == 1: x = _strip(_kids(x)[0])
            if x is None or v is None or x.kind != K.CALL_EXPR or x.spelling != "to_string" or x.referenced is None or _mine(x.referenced, path) or not v.spelling or ";" in u.text(c)[:b.extent.start.offset - c.extent.start.offset]: continue
            T = list(x.referenced.get_arguments())[0].type.get_canonical(); E = v.type.get_pointee() if v.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else v.type; signed = T.kind in (TK.INT, TK.LONG, TK.LONGLONG)
            if not signed and T.kind not in (TK.UINT, TK.ULONG, TK.ULONGLONG) or E.get_canonical().kind != TK.CHAR_S: continue
            o = c.extent.start.offset; skip.add(o); nl = "\n" + _indent_at(u.src, o); a = u.text(list(x.get_arguments())[0]).strip(); w, d, k, l = (fresh(u.src, s) for s in ("value", "digits", "at", "left"))
            size = {TK.INT: 11, TK.UINT: 10}.get(T.kind, 20); U = "unsigned int" if size < 12 else "unsigned long long"
            head = f"{T.spelling} {w} = {a};{nl}{U} {l} = static_cast<{U}>({w});{nl}" + (f"if ({w} < 0) {{ {l} = 0 - {l}; }}{nl}" if signed else "")
            head += f"char {d}[{size}] = {{}};{nl}int {k} = {size};{nl}while ({k} > 0 && ({l} > 0 || {k} == {size})) {{ {k} = {k} - 1; {d}[{k}] = static_cast<char>('0' + static_cast<int>({l} % 10)); {l} = {l} / 10; }}{nl}"
            if signed: head += f"if ({w} < 0 && {k} > 0) {{ {k} = {k} - 1; {d}[{k}] = '-'; }}{nl}"
            head += f"while ({k} < {size}) {{ char {v.spelling} = {d}[{k}]; {k} = {k} + 1;"
            if b.kind == K.COMPOUND_STMT: hit = [(o, b.extent.start.offset + 1, head)]
            else: z = _whole(u, b)[1]; hit = [(o, b.extent.start.offset, head + " "), (z, z, " }")]
            break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "digit_ranges"): continue
        n += 1; skip.clear()
    return n


def named_ranges(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\bfor\s*\(", u.src): return n
        for c, p in _walk(u.tu.cursor):
            if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT or c.extent.start.offset in skip: continue
            e = next((k for k in _kids(c) if k.kind.is_expression() and not k.kind == K.COMPOUND_STMT), None)
            x = _strip(e) if e is not None else None
            while x is not None and x.kind == K.UNEXPOSED_EXPR and len(_kids(x)) == 1: x = _strip(_kids(x)[0])
            if x is None or not _str(x.type) or x.kind not in (K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) or x.spelling in ("operator[]", "at", "back", "front"): continue
            o = c.extent.start.offset; skip.add(o); t = fresh(u.src, "text"); hit = [(o, o, f"std::string {t} = {u.text(e)};\n{_indent_at(u.src, o)}"), (e.extent.start.offset, e.extent.end.offset, t)]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "named_ranges"): continue
        n += 1; skip.clear()
    return n


def call_operators(path, flags):
    n = 0; skip = set()
    while n < 10:
        u = Unit(path, flags); hit = None
        if u.errs or b"operator()" not in u.src.replace(b" ", b""): return n
        for f, _ in _walk(u.tu.cursor):
            if f.kind != K.CXX_METHOD or f.spelling != "operator()" or not _mine(f, path) or not f.is_definition() or f.canonical.hash in skip or f.semantic_parent.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or f.semantic_parent.hash != f.lexical_parent.hash: continue
            h = f.canonical.hash; S = f.semantic_parent; skip.add(h)
            if sum(1 for k in _kids(S) if k.kind == K.CXX_METHOD and k.spelling == "operator()") != 1: continue
            m = re.compile(rb"operator\s*\(\s*\)").search(u.src, f.extent.start.offset); ed = [(m.start(), m.end(), "topstack_call")]; ok = m.end() < f.extent.end.offset; at = set()
            for c, _ in _walk(u.tu.cursor):
                if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == h and _mine(c, path):
                    o = _strip(list(c.get_arguments())[0]) if list(c.get_arguments()) else None
                    if o is None or o.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or not re.match(rb"\s*\(", u.src[o.extent.end.offset:]): ok = False; break
                    ed.append((o.extent.end.offset, o.extent.end.offset, ".topstack_call")); at.add(o.extent.start.offset)
            # an object that is handed to something else is called there
            for x, _ in _walk(u.tu.cursor):
                if x.kind == K.CALL_EXPR and _mine(x, path) and x.referenced is not None and not (x.referenced.canonical.hash == h) and x.referenced.kind != K.CONSTRUCTOR:
                    for a in x.get_arguments():
                        t = a.type.get_canonical(); t = t.get_pointee().get_canonical() if t.kind == TK.LVALUEREFERENCE else t
                        if t.kind == TK.RECORD and t.get_declaration().hash == S.hash and not _mine(x.referenced, path): ok = False
            if ok and at: hit = ed; break
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "call_operators"): continue
        n += 1
    return n


_ARRAY = re.compile(r"^((?:static\s+|inline\s+)*)(?:const|constexpr)\s+(?:static\s+)?std::array\s*<\s*(?:std::array\s*<\s*([\w: ]+?)\s*,\s*(\w+)\s*>|([\w: ]+?))\s*,\s*(\w+)\s*>\s+(\w+)\s*=?\s*\{", re.M)


def array_tables(path, flags):
    from lambdas import _close, _blank
    n = 0; at = 0
    while n < 20:
        src = path.read_bytes(); t = src.decode(errors="surrogateescape"); b = _blank(t); m = _ARRAY.search(b, at)
        if not m: return n
        at = m.end(); e = _close(b, m.end() - 1); v = m[6]; two = m[2] is not None
        if e < 0 or b[:m.start()].count("{") != b[:m.start()].count("}"): continue
        inner = t[m.end():e].strip()
        if inner.startswith("{") and (two and re.match(r"\{\s*\{", inner) or not two) and _close(_blank(inner), 0) == len(inner) - 1: inner = inner[1:-1].strip()
        if two: inner = re.sub(r"\{\s*\{([^{}]*)\}\s*\}", r"{\1}", inner)
        rest = b[:m.start()] + b[e + 1:]
        if not two and re.search(rf"\b{v}\b(?!\s*\[)(?!\s*\.\s*size\s*\()(?!\s*\))", rest) or two and re.search(rf"\b{v}\b(?!\s*\[)(?!\s*\.\s*size\s*\()", rest): continue
        T = (m[2] or m[4]).strip()
        if not re.fullmatch(r"(?:unsigned |long |short )*(?:int|long|char|short|double|float|bool|unsigned)|(?:std::)?u?int\d+_t|(?:std::)?size_t", T): continue
        new = t[:m.start()] + f"{m[1]}const {T} {v}" + (f"[{m[5]}][{m[3]}]" if two else f"[{m[5]}]") + " = {" + inner + "}" + re.sub(rf"\b{v}\s*\.\s*size\s*\(\s*\)", m[5], t[e + 1:])
        path.write_bytes(new.encode(errors="surrogateescape"))
        if refused(path, src, flags, "array_tables"): continue
        n += 1; at = 0
    return n


def char_choices(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"?" not in u.src: return 0
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.VAR_DECL or not _mine(c, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or c.type.get_canonical().kind != TK.CHAR_S or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT: continue
        e = _strip(_kids(c)[-1]) if _kids(c) else None
        if e is None or e.kind != K.CONDITIONAL_OPERATOR: continue
        q, a, b = _kids(e)
        if not no_effects(a) or not no_effects(b) or re.search(r"\?", u.text(a) + u.text(b)): continue
        nl = "\n" + _indent_at(u.src, p.extent.start.offset); edits.append((*_whole(u, p), f"char {c.spelling} = '\\0';{nl}if ({u.text(q)}) {{ {c.spelling} = {u.text(a)}; }} else {{ {c.spelling} = {u.text(b)}; }}"))
    for c, p in _walk(u.tu.cursor):                                              # `return c ? x : y;` and `t[i] = c ? x : y;`
        ret = c.kind == K.RETURN_STMT and _kids(c); put = c.kind == K.BINARY_OPERATOR and u.op(c) == "=" and c.type.get_canonical().kind in (TK.CHAR_S, TK.LVALUEREFERENCE)
        if not (ret or put) or not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT or not u.is_stmt(c): continue
        e = _strip(_kids(c)[-1])
        while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
        if e.kind != K.CONDITIONAL_OPERATOR or e.type.get_canonical().kind != TK.CHAR_S: continue
        q, a, b = _kids(e); f = u.fn(c)
        if "?" in u.text(a) + u.text(b) or ret and (f is None or f.result_type.get_canonical().kind != TK.CHAR_S) or put and not no_effects(_kids(c)[0]): continue
        o = c.extent.start.offset; i = _indent_at(u.src, o)
        if ret: t = f"if ({u.text(q)}) {{ return {u.text(a)}; }}\n{i}return {u.text(b)};"
        else: x = u.text(_kids(c)[0]); t = f"if ({u.text(q)}) {{ {x} = {u.text(a)}; }} else {{ {x} = {u.text(b)}; }}"
        edits.append((*_whole(u, c), t))
    used = u.src
    for c, p in _walk(u.tu.cursor):                                              # `s += c ? x : y;` and `s.push_back(c ? x : y);`
        if c.kind != K.CALL_EXPR or c.spelling not in ("operator+=", "push_back") or not _mine(c, path) or not u.is_stmt(c) and not (p is not None and p.kind == K.UNEXPOSED_EXPR and u.is_stmt(p)): continue
        e = _strip(list(c.get_arguments())[-1]) if list(c.get_arguments()) else None
        while e is not None and e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
        if e is None or e.kind != K.CONDITIONAL_OPERATOR or e.type.get_canonical().kind != TK.CHAR_S: continue
        o = c.extent.start.offset; l = u.src[o:e.extent.start.offset].decode(errors="replace"); m = re.match(r"([\w.]+)\s*(?:\+=|\.\s*push_back\s*\()\s*\(*\s*$", l)
        q, a, b = _kids(e)
        if not m or "?" in u.text(a) + u.text(b): continue
        i = _indent_at(u.src, o); v = fresh(used, "letter"); used += b" " + v.encode(); w0, w1 = _whole(u, c)
        edits.append((w0, w1, f"char {v} = '\\0';\n{i}if ({u.text(q)}) {{ {v} = {u.text(a)}; }} else {{ {v} = {u.text(b)}; }}\n{i}" + (f"{m[1]} += {v};" if c.spelling == "operator+=" else f"{re.split(chr(92) + '.' + chr(92) + 's*push_back', m[0])[0]}.push_back({v});")))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "char_choices") else len(edits)


def struct_assigns(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    used = u.src
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "operator=" or not _mine(c, path) or not (u.is_stmt(c) or p is not None and p.kind == K.UNEXPOSED_EXPR and u.is_stmt(p)): continue
        m = re.fullmatch(r"(\w+(?:\.\w+)*)\s*=\s*(\w+)\s*(\{.*\})", u.text(c), re.S)
        if not m: continue
        d = c.type.get_canonical(); d = d.get_pointee().get_canonical() if d.kind == TK.LVALUEREFERENCE else d
        r = d.get_declaration()
        if d.kind != TK.RECORD or r.spelling != m[2] or not _mine(r, path) or not all(k.type.get_canonical().kind in _NUM for k in _kids(r) if k.kind == K.FIELD_DECL): continue
        t = fresh(used, "made"); used += b" " + t.encode(); a, b = _whole(u, c)
        edits.append((a, b, f"{m[2]} {t}{m[3]};\n{_indent_at(u.src, c.extent.start.offset)}{m[1]} = {t};"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "struct_assigns") else len(edits)


def unnamed_params(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    used = u.src
    for f in u.fns:
        if not _mine(f, path) or f.spelling.startswith("operator"): continue
        for q in f.get_arguments():
            t = u.text(q)
            if q.spelling or not t or re.search(r"[(\[=]", t): continue
            v = fresh(used, "unused"); used += b" " + v.encode(); edits.append((q.extent.end.offset, q.extent.end.offset, " " + v))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "unnamed_params") else len(edits)


_KEYED = re.compile(r"^(?:const )?std::(?:unordered_)?(?:multi)?(?:map|set)<\s*((?:unsigned |long |short |signed )*(?:int|long|char|short|unsigned))\s*[,>]")


def key_casts(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("operator[]", "at", "count", "find", "contains", "erase", "insert", "emplace") or not _mine(c, path) or not _kids(c): continue
        o = _strip(_kids(c)[0]); o = _strip(_kids(o)[0]) if c.spelling != "operator[]" and o.kind == K.MEMBER_REF_EXPR and _kids(o) else o
        m = _KEYED.match(o.type.get_canonical().spelling); a = list(c.get_arguments()); a = a[1:] if c.spelling == "operator[]" else a
        if not m or not a or c.spelling in ("insert", "emplace") and len(a) > 1 and "map" not in m[0]: continue
        k = a[0]
        while k.kind == K.UNEXPOSED_EXPR and len(_kids(k)) == 1: k = _kids(k)[0]
        t = k.type.get_canonical()
        if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
        T = re.sub(r"^const ", "", t.spelling)
        if t.kind not in _NUM or t.kind in (TK.DOUBLE, TK.FLOAT) or T == m[1] or k.kind in (K.INTEGER_LITERAL, K.CHARACTER_LITERAL, K.CXX_STATIC_CAST_EXPR): continue
        edits += [(k.extent.start.offset, k.extent.start.offset, f"static_cast<{m[1]}>("), (k.extent.end.offset, k.extent.end.offset, ")")]
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "key_casts") else len(edits) // 2


def array_ranges(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\btemplate\b", u.src): return n
        for d, p in _walk(u.tu.cursor):
            if d.kind != K.VAR_DECL or not _mine(d, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or d.type.kind != TK.CONSTANTARRAY or d.type.element_type.get_canonical().kind not in _NUM or u.fn(d) is None or d.extent.start.offset in skip: continue
            N, v = d.type.element_count, d.spelling; m = re.fullmatch(rf"((?:const\s+)?)([\w:<> ]+?)\s+{v}\s*\[[^\]]*\]\s*=?\s*(\{{.*\}})", u.text(d), re.S); skip.add(d.extent.start.offset)
            f = u.fn(d); uses = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
            z = _kids(d)[-1] if _kids(d) else None
            if not m or not uses or z is None or z.kind != K.INIT_LIST_EXPR or len(_kids(z)) != N: continue
            ed = [(d.extent.start.offset, d.extent.end.offset, f"{m[1]}std::vector<{m[2]}> {v} = {m[3]}")]; ok = any_range = False; ok = True
            for x in uses:
                y = u.up(x)
                while y is not None and y.kind == K.UNEXPOSED_EXPR: y = u.up(y)
                a, b = x.extent.start.offset, x.extent.end.offset
                if y is not None and y.kind == K.ARRAY_SUBSCRIPT_EXPR: continue
                if y is not None and y.kind == K.CXX_FOR_RANGE_STMT: continue
                if y is not None and y.kind == K.BINARY_OPERATOR and u.op(y) == "+" and (w := re.fullmatch(rf"{v}\s*\+\s*(.+)", u.text(y), re.S)):
                    any_range = True; whole = w[1].strip() == str(N) or re.fullmatch(rf"\(?\s*sizeof\s*\(?\s*{v}\s*\)?\s*/\s*sizeof\s*\(?\s*(?:{v}\s*\[\s*0\s*\]|\*\s*{v}|{re.escape(m[2])})\s*\)?\s*\)?", w[1].strip())
                    ed.append((y.extent.start.offset, y.extent.end.offset, f"{v}.end()" if whole else f"{v}.begin() + {w[1]}")); continue
                if y is not None and y.kind == K.CALL_EXPR and y.spelling in ("begin", "end") and re.fullmatch(rf"(?:std::)?{y.spelling}\s*\(\s*{v}\s*\)", u.text(y)): any_range = True; ed.append((y.extent.start.offset, y.extent.end.offset, f"{v}.{y.spelling}()")); continue
                if y is not None and y.kind == K.CALL_EXPR and u.text(x) == v: ed.append((a, b, f"{v}.begin()")); continue
                if any(e[0] <= a and b <= e[1] for e in ed): continue
                ok = False; break
            if not ok or not any_range: continue
            ed = sorted(set(e for e in ed if not any(o is not e and o[0] <= e[0] and e[1] <= o[1] and o[:2] != e[:2] for o in ed)))
            hit = ed; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if b"#include <vector>" not in u.src: path.write_bytes(b"#include <vector>\n" + path.read_bytes())
        if refused(path, u.src, flags, "array_ranges"): continue
        n += 1; skip.clear()
    return n


def output_params(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or b"back_insert" not in u.src: return n
        for f in u.fns:
            for k, q in enumerate(f.get_arguments()):
                m = re.match(r"std::back_insert_iterator<(std::vector<.*>)>$", re.sub(r", std::allocator<[^<>]*(?:<[^<>]*>)?[^<>]*>", "", q.type.get_canonical().spelling).replace(" >", ">"))
                if not m or not q.spelling or (f.canonical.hash, k) in skip or f.kind != K.FUNCTION_DECL: continue
                skip.add((f.canonical.hash, k)); v = q.spelling; body = next((x for x in _kids(f) if x.kind == K.COMPOUND_STMT), None)
                if body is None: continue
                ed = [(q.extent.start.offset, q.extent.end.offset, f"{m[1]}& {v}")]; o = body.extent.start.offset; b = u.text(body); uses = len(re.findall(rf"\b{v}\b", b)); got = 0
                for z in re.finditer(rf"\*\s*{v}\s*(?:\+\+)?\s*=(?!=)\s*([^;{{}}]+);(?:\s*\+\+\s*{v}\s*;)?", b): ed.append((o + z.start(), o + z.end(), f"{v}.push_back({z[1].strip()});")); got += len(re.findall(rf"\b{v}\b", z[0]))
                if got != uses: continue
                ok = True
                for c, _ in _walk(u.tu.cursor):
                    if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash and _mine(c, path):
                        a = list(c.get_arguments()); w = re.fullmatch(r"\s*(?:std::)?back_inserter\s*\(\s*([\w.]+)\s*\)\s*", u.text(a[k])) if len(a) > k else None
                        if not w or any(re.search(rf"\b{re.escape(w[1])}\b", u.text(z)) for i, z in enumerate(a) if i != k): ok = False; break
                        ed.append((a[k].extent.start.offset, a[k].extent.end.offset, w[1]))
                if ok: hit = ed; break
            if hit: break
        if hit is None: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "output_params"): continue
        n += 1
    return n


def stepped_finds(path, flags):
    from lambdas import _close, _blank
    src = path.read_bytes(); t = src.decode(errors="surrogateescape"); n = 0; at = 0
    while True:
        b = _blank(t); m = re.compile(r"\*\s*(\+\+|--)\s*(?=std::(?:find|find_if|max_element|min_element|lower_bound|upper_bound)\s*(\())").search(b, at)
        if not m: break
        e = _close(b, m.start(2)); at = m.end()
        if e < 0: break
        t = t[:m.start()] + "*(" + t[m.end():e + 1] + (" + 1)" if m[1] == "++" else " - 1)") + t[e + 1:]; n += 1
    if not n: return 0
    path.write_bytes(t.encode(errors="surrogateescape")); return 0 if refused(path, src, flags, "stepped_finds") else n


def local_aliases(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\btypedef\b|\busing\b", u.src): return n
        for c, p in _walk(u.tu.cursor):
            if c.kind not in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) or not _mine(c, path) or p is None or c.underlying_typedef_type.get_canonical().kind not in _NUM or c.extent.start.offset in skip: continue
            a = c.extent.start.offset; X = c.spelling; skip.add(a); T = re.sub(r"^const ", "", c.underlying_typedef_type.get_canonical().spelling)
            scope = u.up(p) if p.kind == K.DECL_STMT else p
            if scope is None or not re.match(r"typedef\b|using\b", u.text(c)) or "," in re.sub(r"<.*>|\(.*\)", "", u.text(c), flags=re.S): continue
            whole = scope.kind in (K.TRANSLATION_UNIT, K.NAMESPACE); lo, hi = (0, len(u.src)) if whole else (scope.extent.start.offset, scope.extent.end.offset)
            if any(d.spelling == X and d.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL, K.FUNCTION_DECL, K.CXX_METHOD, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL, K.TEMPLATE_TYPE_PARAMETER) and _mine(d, path) and d.location.offset != c.location.offset and lo <= d.location.offset < hi for d, _ in _walk(u.tu.cursor)): continue
            e = c.extent.end.offset; e += len(re.match(rb"\s*;", u.src[e:])[0]) if re.match(rb"\s*;", u.src[e:]) else 0; ed = [(a, e, "")]
            for t in u.tu.cursor.get_tokens():
                o = t.extent.start.offset
                if t.kind == cl.TokenKind.IDENTIFIER and t.spelling == X and lo <= o < hi and not a <= o < e and not re.search(rb"(?:\.|->)\s*$", u.src[max(0, o - 4):o]):
                    q = re.search(rb"[\w:]+::\s*$", u.src[lo:o])                       # `Class::T`
                    call = re.match(rb"\s*[({]", u.src[o + len(X):]) and " " in T
                    ed.append((lo + q.start() if q else o, o + len(X), f"({T})" if call and u.src[o + len(X):].lstrip()[:1] == b"(" else T))
            hit = ed; break
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "local_aliases"): continue
        n += 1; skip.clear()
    return n


_TABLE = re.compile(r"^(?:const )?std::(map|set|unordered_map|unordered_set)<")


def global_fills(path, flags):
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\b(?:map|set)\s*<", u.src): return n
        root = next((f for f in u.fns if f.spelling == "main" and f.is_definition()), None)
        if root is None: return n
        body = next(k for k in _kids(root) if k.kind == K.COMPOUND_STMT); tops = [d for d, q in _walk(u.tu.cursor) if d.kind == K.VAR_DECL and _mine(d, path) and q is not None and q.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)]
        if any(d.type.get_canonical().kind == TK.RECORD and _mine(d.type.get_canonical().get_declaration(), path) for d in tops): return n                         # its constructor could look into the table
        todo = []
        for d in tops:
            m = _TABLE.match(d.type.get_canonical().spelling); o = d.extent.start.offset
            if not m or o in skip: continue
            skip.add(o); init = u.src[d.location.offset + len(d.spelling):d.extent.end.offset].decode(errors="replace").strip(); q = re.fullmatch(r"=?\s*\{(.*)\}", init, re.S)
            if not q or not q[1].strip(): continue
            xs = [x.strip() for x in cr._split_top(q[1]) if x.strip()]; out = []; keys = []
            if any(re.search(rf"\b{d.spelling}\b", u.text(o2)) for o2 in tops if o2.hash != d.hash) or any(re.search(rf"\b{o2.spelling}\b", init) for o2 in tops if o2.hash != d.hash and _TABLE.match(o2.type.get_canonical().spelling)): continue
            for x in xs:
                if "map" in m[1]:
                    z = re.fullmatch(r"(?:std::)?(?:pair\s*<.*?>\s*|make_pair\s*)?[({](.*)[)}]", x, re.S); z = cr._split_top(z[1]) if z else []
                    if len(z) != 2: out = None; break
                    keys.append(z[0].strip()); out.append(f"{d.spelling}[{z[0].strip()}] = {z[1].strip()};")
                else: out.append(f"{d.spelling}.insert({x});")
            if out is None or "map" in m[1] and (len(set(keys)) != len(keys) or not all(re.fullmatch(r"[-+]?[\d.]+[uUlL]*|'(?:\\.|[^'])+'|\"(?:\\.|[^\"\\])*\"|\w+(?:::\w+)*", k) for k in keys)): continue
            head = re.sub(r"^((?:static|inline)\s+)*const\s+", lambda k: k[1] or "", u.src[o:d.location.offset].decode())
            if "constexpr" in head: continue
            a = body.extent.start.offset + 1; hit = [(o, d.extent.end.offset, head + d.spelling), (a, a, "\n    " + "\n    ".join(out))]; break
        if hit is None: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "global_fills"): continue
        n += 1; skip.clear()
    return n


_HOLDS = re.compile(r"^std::(?:vector|map|set|unordered_map|unordered_set|multimap|multiset|deque|list)<")


def whole_params(path, flags):
    """What compiles with a const parameter does not change it; nobody else may change what was handed over while the function runs."""
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        calls = {}
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path): calls.setdefault(c.referenced.canonical.hash, []).append(c)
        for f in u.fns:
            if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not _mine(f, path) or f.spelling.startswith("operator") or f.is_virtual_method() or public_names.keeps(f): continue
            for k, q in enumerate(f.get_arguments()):
                t = q.type.get_canonical()
                if not _HOLDS.match(re.sub(r"^const ", "", t.spelling)) or t.kind != TK.RECORD or not q.spelling or (f.canonical.hash, k) in skip: continue
                skip.add((f.canonical.hash, k)); ok = True
                if any(z.hash != q.hash and z.type.kind in (TK.LVALUEREFERENCE, TK.POINTER) and not z.type.get_pointee().is_const_qualified() and not re.search(r"\w*stream", z.type.spelling) for z in f.get_arguments()): continue
                for c in calls.get(f.canonical.hash, []):
                    a = list(c.get_arguments()); e = _strip(a[k]) if len(a) > k else None
                    while e is not None and e.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR) and len(_kids(e)) == 1 and e.spelling not in ("move",): e = _strip(_kids(e)[0])
                    if e is None or e.kind == K.MEMBER_REF_EXPR or e.kind == K.DECL_REF_EXPR and (e.referenced is None or e.referenced.semantic_parent is None or e.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)) and not e.type.is_const_qualified(): ok = False; break
                    if e.kind == K.CALL_EXPR and e.spelling in ("operator[]", "at", "front", "back"): ok = False; break
                if not ok: continue
                ed = []
                for d, _ in _walk(u.tu.cursor):
                    if d.kind == f.kind and _mine(d, path) and d.canonical.hash == f.canonical.hash:
                        p = list(d.get_arguments())[k]; w = u.text(p); m = re.fullmatch(rf"(?:const\s+)?(.*?)\s*(\b{q.spelling})?", w, re.S)
                        if "=" in w or not m: ed = None; break
                        ed.append((p.extent.start.offset, p.extent.end.offset, f"const {m[1].strip()}&" + (f" {m[2]}" if m[2] else "")))
                if ed: hit = ed; break
            if hit: break
        if hit is None:
            for c, _ in _walk(u.tu.cursor):
                if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or u.fn(c) is None or ("for", c.extent.start.offset) in skip: continue
                v = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None); skip.add(("for", c.extent.start.offset))
                if v is None or v.type.get_canonical().kind != TK.RECORD or not _HOLDS.match(re.sub(r"^const ", "", v.type.get_canonical().spelling)): continue
                m = re.match(rf"for\s*\(\s*(?:const\s+)?([^;:&]*?(?:::[^;:&]*?)*)\s+{v.spelling}\s*:\s*([\w.]+)\s*\)", u.text(c))
                b = _kids(c)[-1]
                if not m or re.search(rf"\b{m[2].split('.')[0]}\b", u.text(b)): continue
                r = next((x for x, _ in _walk(c) if x.kind == K.DECL_REF_EXPR and x.spelling == m[2].split(".")[0]), None)
                if r is None or r.referenced is None or r.referenced.semantic_parent is None or r.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) and not r.type.is_const_qualified(): continue
                o = c.extent.start.offset; h = f"for (const {m[1]}& {v.spelling} : {m[2]})"; hit = [(o, o + len(m[0].encode()), h)]; break
        if hit is None: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "whole_params"): continue
        n += 1; skip.clear()
    return n


def one_letters(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"string\s*[({]\s*1\s*,", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind not in (K.CXX_FUNCTIONAL_CAST_EXPR, K.CALL_EXPR) or not _mine(c, path) or c.extent.start.offset in skip: continue
            m = re.fullmatch(r"(?:std::)?string\s*([({])\s*1\s*,\s*(.+?)\s*[)}]", u.text(c), re.S)
            if not m: continue
            skip.add(c.extent.start.offset); st = u.stmt(c)
            if st is None or u.maybe(c, st) or u.fn(c) is None or st.kind in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.IF_STMT): continue
            e = next((x for x, _ in _walk(c) if u.text(x).strip() == m[2] and x.type.get_canonical().kind in (TK.CHAR_S, TK.SCHAR, TK.LVALUEREFERENCE)), None)
            if e is None or any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) or x.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.LAMBDA_EXPR) or x.kind == K.UNARY_OPERATOR and re.search(r"\+\+|--", u.text(x)) for x, _ in _walk(st)): continue
            o = st.extent.start.offset; k = fresh(u.src, "one"); i = _indent_at(u.src, o); hit = [(o, o, f"std::string {k};\n{i}{k} += {m[2]};\n{i}"), (c.extent.start.offset, c.extent.end.offset, k)]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "one_letters"): continue
        n += 1; skip.clear()
    return n


def letter_assigns(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"string" not in u.src: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "operator=" or not _mine(c, path) or not u.is_stmt(c) or len(_kids(c)) < 2: continue
        s, x = _kids(c)[0], _strip(list(c.get_arguments())[-1]); name = u.text(s).strip()
        if not _str(s.type) or x.type.get_canonical().kind != TK.CHAR_S or not re.fullmatch(PLACE, name): continue
        a, b = _whole(u, c); nl = "\n" + _indent_at(u.src, a); v = u.text(x).strip()
        if re.fullmatch(r"\w+|'(?:\\.|[^'\\])+'", v): edits.append((a, b, f'{name} = "";{nl}{name} += {v};'))
        else: w = fresh(u.src, "letter"); edits.append((a, b, f'char {w} = {v};{nl}{name} = "";{nl}{name} += {w};'))
    if not edits: return 0
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "letter_assigns") else len(edits)


def _holds_text(t, path):
    """V105: a container of the program's own structs (a pair became one) that have a text in them."""
    t = t.get_canonical()
    for i in range(max(t.get_num_template_arguments(), 0)):
        e = t.get_template_argument_type(i).get_canonical(); c = e.get_declaration()
        if e.kind != TK.RECORD: continue
        if _mine(c, path) and any("basic_string<char>" in f.type.get_canonical().spelling for f in _kids(c) if f.kind == K.FIELD_DECL) or not _mine(c, path) and _holds_text(e, path): return True
    return False


def global_params(path, flags):
    n = 0; skip = set()
    while n < 30:
        u = Unit(path, flags); hit = None
        if u.errs or b"string" not in u.src or b"main" not in u.src: return n
        root = next((f for f in u.fns if f.spelling == "main" and f.is_definition()), None)
        if root is None: return n
        tops = [(d, q) for d, q in _walk(u.tu.cursor) if d.kind == K.VAR_DECL and _mine(d, path) and q is not None and q.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)]; fnof = {}
        for d, _ in tops:
            t = d.type.get_canonical().spelling; o = d.extent.start.offset; X = d.spelling
            if not re.match(r"(?:const )?std::(?:__cxx11::)?(?:vector|map|set|unordered_map|unordered_set|basic_string|deque|list)<", t) or "basic_string<char" not in t and not _holds_text(d.type, path) or o in skip or d.type.kind == TK.LVALUEREFERENCE: continue
            skip.add(o); w = u.text(d)
            if "constexpr" in w.split("=")[0] or "thread_local" in w or re.match(r"[^=({]*,", re.sub(r"<.*>", "", w)): continue
            tail = u.src[d.location.offset + len(X):d.extent.end.offset].decode(errors="replace"); T = re.sub(r"\b(?:static|inline|extern)\s+", "", u.src[o:d.location.offset].decode(errors="replace")).strip(); const = T.startswith("const ") or T.endswith(" const")
            if any(re.search(rf"\b{X}\b", u.text(o2)) for o2, _ in tops if o2.hash != d.hash) or any(re.search(rf"\b{o2.spelling}\b", tail) for o2, _ in tops if o2.hash != d.hash): continue
            if sum(1 for y, _ in _walk(u.tu.cursor) if y.spelling == X and y.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL, K.FUNCTION_DECL, K.CXX_METHOD) and _mine(y, path)) != 1: continue
            # the functions that use it, and those that call them
            need, calls, ok = {}, [], True; F = (K.FUNCTION_DECL,)
            for x, _ in _walk(u.tu.cursor):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash:
                    f = u.fn(x)
                    if f is None or f.kind not in F or f.spelling.startswith("operator") or u.text(x) != X: ok = False; break
                    need[f.canonical.hash] = f
                if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in F and _mine(x.referenced, path) and _mine(x, path): calls.append((x, x.referenced.canonical.hash, u.fn(x)))
            if not ok or not need: continue
            grown = True
            while grown and ok:
                grown = False
                for x, h, f in calls:
                    if h in need:
                        if f is None or f.kind not in F or f.spelling.startswith("operator"): ok = False; break
                        if f.canonical.hash not in need: need[f.canonical.hash] = f; grown = True
            mh = root.canonical.hash
            if not ok or mh not in need or any(h == mh for _, h, _ in calls): continue
            body = next(k for k in _kids(root) if k.kind == K.COMPOUND_STMT); a = body.extent.start.offset + 1; e = d.extent.end.offset
            ed = [(o, e + (1 if u.src[e:e + 1] == b";" else 0), ""), (a, a, f"\n    {T} {X}{tail};")]; P = f"{T}& {X}"
            names = [x for x, _ in _walk(u.tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in F and x.referenced.canonical.hash in need]
            if len(names) != sum(1 for _, h, _ in calls if h in need): continue                 # one is handed on as a value
            for y, _ in _walk(u.tu.cursor):
                if y.kind in F and _mine(y, path) and y.canonical.hash in need and y.canonical.hash != mh:
                    m = re.compile(rb"\b" + y.spelling.encode() + rb"\s*\(\s*(void\s*)?").search(u.src, y.extent.start.offset)
                    if not m: ok = False; break
                    z = m.end(); ed.append((m.start(1) if m[1] and u.src[z:z + 1] == b")" else z, z, P + ("" if u.src[z:z + 1] == b")" else ", ")))
            for x, h, f in calls:
                if h in need:
                    m = re.compile(rb"\s*\(\s*").match(u.src, _kids(x)[0].extent.end.offset)
                    if not m or u.src[x.extent.start.offset:x.extent.start.offset + 1] == b"(": ok = False; break
                    z = m.end(); ed.append((z, z, X + ("" if u.src[z:z + 1] == b")" else ", ")))
            if ok: hit = ed; break
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "global_params"): continue
        n += 1; skip.clear()
    return n


def pair_gets(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or not re.search(rb"\bget\s*<\s*[01]\s*>", u.src): return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "get" or not _mine(c, path) or len(list(c.get_arguments())) != 1: continue
        a = list(c.get_arguments())[0]; t = a.type.get_canonical(); m = re.match(r"(?:std::)?get\s*<\s*([01])\s*>\s*\(", u.text(c))
        if not m or not re.match(r"(?:const )?std::pair<", t.spelling.replace("&", "")): continue
        x = u.text(a).strip(); o = c.extent.start.offset; k = o + len(m[0].encode())
        if re.fullmatch(r"[\w.\[\]\s()>-]+", x): edits += [(o, k, "" if re.match(r"[\w.\[\]\s]+$", x) else "("), (a.extent.end.offset, c.extent.end.offset, ("" if re.match(r"[\w.\[\]\s]+$", x) else ")") + (".first" if m[1] == "0" else ".second"))]
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "pair_gets") else len(edits) // 2


def long_lambdas(path, flags):
    import lambdas as lm
    n = 0; skip = set()
    while n < 30:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\[[\w\s&=,]*\]\s*\(", u.src): return n
        for c, p in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.referenced is None or _mine(c.referenced, path) or u.fn(c) is None or u.fn(c).kind == K.FUNCTION_TEMPLATE: continue
            for a in c.get_arguments():
                f = _strip(a)
                while f.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR) and len(_kids(f)) == 1: f = _strip(_kids(f)[0])
                if f.kind != K.LAMBDA_EXPR or f.extent.start.offset in skip: continue
                skip.add(f.extent.start.offset); b = next((k for k in _kids(f) if k.kind == K.COMPOUND_STMT), None)
                if b is None or len(_kids(b)) < 2 or not any(x.kind == K.RETURN_STMT for x, _ in _walk(b)): continue
                L = lm.Lifted(u, f)
                if not L.ok or L.ret == "void": continue
                ps = lm._split(L.params); names = [re.search(r"(\w+)\s*$", q) for q in ps]
                if not all(names): continue
                k = fresh(u.src, "fn"); t = u.text(f); at = lm._top(u, u.fn(c)).extent.start.offset; o = f.extent.start.offset
                head = u.src[o:b.extent.start.offset].decode(errors="replace").rstrip()
                hit = [(at, at, L.text(k) + "\n\n"), (o, f.extent.end.offset, f"{head} {{ return {k}({', '.join([m[1] for m in names] + [x for x, _ in L.caught])}); }}")]; break
            if hit: break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "long_lambdas"): continue
        n += 1; skip.clear()
    return n


def type_names(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    types = {c.spelling for c, _ in _walk(u.tu.cursor) if c.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE) and _mine(c, path) and c.spelling}; ds = {}; used = u.src
    for d, p in _walk(u.tu.cursor):
        if d.kind in (K.VAR_DECL, K.PARM_DECL) and d.spelling in types and _mine(d, path) and not (p is not None and p.kind in (K.LAMBDA_EXPR,)):
            v = fresh(used, d.spelling + "_"); used += b" " + v.encode(); ds[d.hash] = v; edits.append((d.location.offset, d.location.offset + len(d.spelling), v))
    if not ds: return 0
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in ds and _mine(x, path) and u.text(x) == x.spelling: edits.append((x.extent.start.offset, x.extent.end.offset, ds[x.referenced.hash]))
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "type_names") else len(ds)


def list_params(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or b"initializer_list" not in u.src: return 0
    before = [(c.extent.start.offset, c.referenced.location.offset) for c, _ in _walk(u.tu.cursor) if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path) and _mine(c.referenced, path)]
    for f, _ in _walk(u.tu.cursor):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR) or not _mine(f, path): continue
        ps = list(f.get_arguments())
        for q in ps:
            m = re.fullmatch(rf"(?:const\s+)?(?:std::)?initializer_list\s*<(.*)>\s*(?:const\s*)?&?&?\s*({q.spelling})?", u.text(q), re.S)
            if not m or f.kind == K.CONSTRUCTOR and len(ps) == 1 and sum(1 for k in _kids(f.semantic_parent) if k.kind == K.CONSTRUCTOR and len(list(k.get_arguments())) > 0) > 1: continue      # `S{1, 2}` would mean another constructor
            edits.append((q.extent.start.offset, q.extent.end.offset, f"const std::vector<{m[1]}>& {q.spelling}".rstrip()))
    if not edits: return 0
    inc = b"" if b"#include <vector>" in u.src else b"#include <vector>\n"
    _apply(path, u.src, sorted(set(edits)))
    if inc: path.write_bytes(inc + path.read_bytes())
    if refused(path, u.src, flags, "list_params"): return 0
    # the same constructors and functions are meant by the same calls
    v = Unit(path, flags); moved = lambda o: o + len(inc) + sum(len(t.encode()) - (b - a) for a, b, t in set(edits) if b <= o); after = {}
    for c, _ in _walk(v.tu.cursor):
        if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path) and _mine(c.referenced, path): after.setdefault(c.extent.start.offset, set()).add(c.referenced.location.offset)
    if any(moved(r) not in after.get(moved(o), ()) for o, r in before): path.write_bytes(u.src); return 0
    return len(edits)


def append_returns(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs or not re.search(rb"return\s+\w+\s*(?:\.\s*append\s*\(|\+=)", u.src): return 0
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.RETURN_STMT or not _mine(c, path) or p is None: continue
        m = re.fullmatch(r"return\s+(\w+)\s*(?:\.\s*append\s*\((.*)\)|\+=(.*?))\s*;?", u.text(c), re.S); f = u.fn(c)
        if not m or m[2] and "," in re.sub(r'"(?:\\.|[^"\\])*"|\([^()]*\)', "", m[2]): continue
        x = next((k for k, _ in _walk(c) if k.kind == K.DECL_REF_EXPR and k.spelling == m[1]), None)
        if x is None or not _str(x.type): continue
        i = _indent_at(u.src, c.extent.start.offset); a, b = _whole(u, c); e = (m[2] or m[3]).strip(); t = f"{m[1]} += {e};\n{i}return {m[1]};"
        edits.append((a, b, t if p.kind == K.COMPOUND_STMT else "{ " + t + " }"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "append_returns") else len(edits)


def place_params(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    IT = re.compile(r"^const __gnu_cxx::__normal_iterator<")
    for f, _ in _walk(u.tu.cursor):
        if f.kind != K.FUNCTION_DECL or not _mine(f, path): continue
        ps = list(f.get_arguments())
        if any(q.type.kind in (TK.LVALUEREFERENCE, TK.POINTER) and "__normal_iterator" in q.type.get_canonical().spelling and not q.type.get_pointee().get_canonical().is_const_qualified() for q in ps): continue
        for q in ps:
            if q.type.kind != TK.LVALUEREFERENCE or not IT.match(q.type.get_pointee().get_canonical().spelling) or not q.spelling: continue
            m = re.fullmatch(rf"(?:const\s+)?(.*?)\s*(?:\bconst\s*)?&\s*{q.spelling}", u.text(q), re.S)
            if m: edits.append((q.extent.start.offset, q.extent.end.offset, f"{m[1]} {q.spelling}"))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "place_params") else len(edits)

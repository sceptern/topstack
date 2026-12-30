"""V102: spellings around texts that the text rules (string_ops.py, algos.py, strs) did not know.

  tidy_parens       `s.begin( )`, `std::sort ( a )`: `s.begin()`, `std::sort( a )`
  letter_calls      std::count, std::equal with rbegin, *std::max_element, *std::min_element, std::is_sorted and std::next_permutation over a whole text: a function of the file on the text
  literal_results   `const char* name(int c)` that only gives literals back: `std::string name(int c)`
  fixed_streams     `void show(std::ostream& os, int x)` that is always called with std::cout: `void show(int x)`, which prints there
  new_texts         `heap_new<Dog>("d" + n)`: `std::string t = "d" + n; heap_new<Dog>(t)`
  text_copies       `std::string a( b );`: `std::string a = b;`
  pointer_params    `void f(std::vector<T>* v)` that is always called as `f(&x)` and only uses `*v` and `v->`: `void f(std::vector<T>& v)`, `f(x)`      (any class, and a pointer handed on)
"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _mine, _indent_at, _body
from array_rewrites import Unit, refused, fresh, _whole

TK = cl.TypeKind
_CODE = re.compile(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'|^[ \t]*#(?:[^\n\\]|\\.|\\\n)*', re.S | re.M)
WORDS = {b"if", b"while", b"for", b"switch", b"return", b"catch", b"sizeof", b"case", b"throw", b"new", b"delete", b"else", b"do", b"and", b"or", b"not", b"operator", b"int", b"void", b"char", b"double", b"float", b"bool", b"long", b"unsigned", b"auto", b"const", b"decltype", b"alignas", b"noexcept", b"constexpr", b"requires"}


def tidy_parens(path, flags):
    src = path.read_bytes(); out, at, n = [], 0, 0
    if b'R"' in src: return 0
    def tidy(t):
        nonlocal n
        t, a = re.subn(rb"\([ \t]+\)", b"()", t)
        def close(m):
            nonlocal n
            if m[1] in WORDS: return m[0]
            n += 1; return m[1] + b"("
        t = re.sub(rb"\b(\w+)[ \t]+\((?!\s*\*)", close, t); t, b = re.subn(rb"[ \t]*(::)[ \t]*(?=\w)", lambda m: m[1] if m[0] != m[1] else m[0], t) if re.search(rb"\w[ \t]+::[ \t]*\w|\w::[ \t]+\w", t) else (t, 0)
        n += a + b; return t
    for m in _CODE.finditer(src): out += [tidy(src[at:m.start()]), m[0]]; at = m.end()
    out.append(tidy(src[at:]))
    if not n: return 0
    path.write_bytes(b"".join(out))
    return 0 if refused(path, src, flags, "tidy_parens") else n


HELP = {
    "topstack_count_letter": """static long topstack_count_letter(const std::string& s, char c) {
    long n = 0;
    for (int i = 0; i < static_cast<int>(s.size()); i++) { char x = s[i]; if (x == c) { n++; } }
    return n;
}
""", "topstack_mirrored": """// the first n letters of s are its last n, read backwards
static bool topstack_mirrored(const std::string& s, int n) {
    int len = static_cast<int>(s.size());
    for (int i = 0; i < n; i++) {
        int j = len - 1 - i;
        if (i < len && j >= 0) { char a = s[i]; char b = s[j]; if (a != b) { return false; } }
    }
    return true;
}
""", "topstack_most_letter": """static char topstack_most_letter(const std::string& s) {
    if (static_cast<int>(s.size()) < 1) { return '\\0'; }
    char best = s[0];
    for (int i = 1; i < static_cast<int>(s.size()); i++) { char x = s[i]; if (best < x) { best = x; } }
    return best;
}
""", "topstack_least_letter": """static char topstack_least_letter(const std::string& s) {
    if (static_cast<int>(s.size()) < 1) { return '\\0'; }
    char best = s[0];
    for (int i = 1; i < static_cast<int>(s.size()); i++) { char x = s[i]; if (x < best) { best = x; } }
    return best;
}
""", "topstack_letters_sorted": """static bool topstack_letters_sorted(const std::string& s) {
    for (int i = 1; i < static_cast<int>(s.size()); i++) { char a = s[i - 1]; char b = s[i]; if (b < a) { return false; } }
    return true;
}
""", "topstack_next_letters": """// std::next_permutation: false when s was the last one (it is then the first again)
static bool topstack_next_letters(std::string& s) {
    int n = static_cast<int>(s.size());
    int i = n - 2;
    while (i >= 0) { char a = s[i]; char b = s[i + 1]; if (a < b) { break; } i--; }
    if (i >= 0) {
        int j = n - 1;
        char p = s[i];
        while (j > i) { char q = s[j]; if (p < q) { break; } j--; }
        char t = s[j]; s[i] = t; s[j] = p;
    }
    int lo = i + 1;
    int hi = n - 1;
    while (lo < hi) { char a = s[lo]; char b = s[hi]; s[lo] = b; s[hi] = a; lo++; hi--; }
    return i >= 0;
}
"""}


def letter_calls(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\b(?:count|find|equal|max_element|min_element|is_sorted|next_permutation)\s*\(", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind == K.CALL_EXPR and c.spelling in ("operator==", "operator!=") and _mine(c, path) and c.extent.start.offset not in skip:      # `std::find(s.begin(), s.end(), x) != s.end()`
                m = re.fullmatch(r"(?:std::)?find\(\s*([\w.]+)\.c?begin\(\)\s*,\s*([\w.]+)\.c?end\(\)\s*,\s*(.+)\)\s*([!=]=)\s*([\w.]+)\.c?end\(\)", u.text(c).strip(), re.S)
                f = next((x for x, _ in _walk(c) if x.kind == K.CALL_EXPR and x.spelling == "find"), None)
                if m and m[1] == m[2] == m[5] and f is not None and len(list(f.get_arguments())) == 3 and list(f.get_arguments())[2].type.get_canonical().spelling.replace("const ", "") == "char" and any(re.match(r"(?:const )?std::basic_string<char", x.type.get_canonical().spelling) and u.text(x).strip() == m[1] for x, _ in _walk(c)):
                    A = c.extent.start.offset; hit = (A, c.extent.end.offset, f"{m[1]}.find({m[3].strip()}) {m[4]} std::string::npos"); break
            if c.kind != K.CALL_EXPR or c.spelling not in ("count", "equal", "max_element", "min_element", "is_sorted", "next_permutation") or not _mine(c, path) or c.referenced is None or _mine(c.referenced, path) or c.extent.start.offset in skip: continue
            a = [u.text(x).strip() for x in c.get_arguments()]; e = _strip(next(iter(c.get_arguments()), c))
            m = re.fullmatch(r"([\w.]+(?:\[\w+\])?)\.c?begin\(\)", a[0]) if a else None
            t = next((x.type.get_canonical().spelling for x, _ in _walk(e) if m and x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.CALL_EXPR) and u.text(x).strip() == m[1]), "") if m else ""
            if not re.match(r"(?:const )?std::basic_string<char", t): continue
            s = m[1]; whole = len(a) > 1 and re.fullmatch(re.escape(s) + r"\.c?end\(\)", a[1]); A, B = c.extent.start.offset, c.extent.end.offset
            if c.spelling == "count" and whole and len(a) == 3 and list(c.get_arguments())[2].type.get_canonical().spelling.replace("const ", "") == "char": hit = (A, B, f"topstack_count_letter({s}, {a[2]})")
            elif c.spelling == "equal" and len(a) == 3 and re.fullmatch(re.escape(s) + r"\.c?rbegin\(\)", a[2]) and (whole or (q := re.fullmatch(re.escape(s) + r"\.c?begin\(\)\s*\+\s*(.+)", a[1], re.S))): hit = (A, B, f"topstack_mirrored({s}, static_cast<int>({s}.size()))" if whole else f"topstack_mirrored({s}, static_cast<int>({q[1]}))")
            elif c.spelling in ("max_element", "min_element") and whole and len(a) == 2 and u.src[A - 1:A] == b"*": hit = (A - 1, B, f"topstack_{'most' if c.spelling[1] == 'a' else 'least'}_letter({s})")
            elif c.spelling == "is_sorted" and whole and len(a) == 2: hit = (A, B, f"topstack_letters_sorted({s})")
            elif c.spelling == "next_permutation" and whole and len(a) == 2: hit = (A, B, f"topstack_next_letters({s})")
            if hit: break
        if not hit: return n
        h = hit[2].split("(")[0]; eds = [hit]
        if h in HELP and re.search(rb"\b" + h.encode() + rb"\b", u.src) is None:
            ms = [m.end() for m in re.finditer(rb"^[ \t]*#[^\n]*\n", u.src, re.M)]; o = ms[-1] if ms else 0; eds.append((o, o, HELP[h]))
        _apply(path, u.src, eds)
        if refused(path, u.src, flags, "letter_calls"): skip.add(A); continue
        n += 1
    return n


def pointer_params(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        defs, calls, named = {}, {}, set()
        for c, p in _walk(u.tu.cursor):
            if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path): defs.setdefault(c.canonical.hash, []).append(c)
            if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path): calls.setdefault(c.referenced.canonical.hash, []).append(c)
        held = lambda t: re.match(r"std::(?:vector|basic_string|map|set|unordered_map|unordered_set|deque|list)<", re.sub(r"^const ", "", t.get_canonical().get_pointee().get_canonical().spelling)) if t.get_canonical().kind == TK.POINTER else None
        cand = {(h, i) for h, fs in defs.items() for f in fs if f.is_definition() and not (f.kind == K.CXX_METHOD and f.is_virtual_method()) and f.spelling != "main" for i, p in enumerate(f.get_arguments()) if held(p.type) and p.spelling and not p.type.get_canonical().is_const_qualified() and (h, i) not in skip and not any(x.kind.is_expression() for x in _kids(p))}
        param = {}
        for h, i in cand:
            for f in defs[h]:
                if f.is_definition(): param[list(f.get_arguments())[i].hash] = (h, i)
        eds = {k: [] for k in cand}; bad = set(); uses = {k: [] for k in cand}
        for x, _ in _walk(u.tu.cursor):                                   # what the function does with the pointer
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash not in param or not _mine(x, path): continue
            k = param[x.referenced.hash]; y, q = x, u.up(x)
            while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): y, q = q, u.up(q)
            a, b = x.extent.start.offset, x.extent.end.offset
            if q is not None and q.kind == K.UNARY_OPERATOR and u.text(q).startswith("*"):
                z = u.up(q); r = z if z is not None and z.kind == K.PAREN_EXPR else q; eds[k].append((r.extent.start.offset, r.extent.end.offset, x.spelling))
            elif q is not None and q.kind == K.MEMBER_REF_EXPR and re.match(rb"\s*->", u.src[b:]): o = u.src.index(b"->", b); eds[k].append((o, o + 2, "."))
            elif q is not None and q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.canonical.hash in defs:
                j = next((j for j, g in enumerate(q.get_arguments()) if g.extent.start.offset <= a < g.extent.end.offset), None); to = (q.referenced.canonical.hash, j)
                if to in cand: uses[k].append(to)                     # handed on as it is: both change, or neither
                else: eds[k].append((a, b, "&" + x.spelling))
            else: bad.add(k)
        inner = {x.extent.start.offset for x, _ in _walk(u.tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in param}
        for h, i in cand:
            if any(f.kind == K.DECL_REF_EXPR for f in ()): pass
            refs = sum(1 for x, _ in _walk(u.tu.cursor) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.canonical.hash == h and _mine(x, path))
            if refs != len(calls.get(h, [])): bad.add((h, i)); continue
            for c in calls.get(h, []):
                g = list(c.get_arguments())
                if len(g) <= i: bad.add((h, i)); break
                e = _strip(g[i])
                while e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
                if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in param and param[e.referenced.hash] != (h, i) or e.kind == K.DECL_REF_EXPR and e.extent.start.offset in inner: continue
                if e.kind == K.UNARY_OPERATOR and u.text(e).startswith("&") and re.fullmatch(r"&\s*[\w.\[\]]+|&\s*\([\w.\[\]]+\)", u.text(e)): eds[(h, i)].append((e.extent.start.offset, e.extent.end.offset, u.text(e)[1:].strip().strip("()")))
                else: bad.add((h, i)); break
            for f in defs[h]:
                p = list(f.get_arguments())[i]; o = u.src.rfind(b"*", p.extent.start.offset, p.location.offset if p.spelling else p.extent.end.offset)
                if o < 0: bad.add((h, i)); break
                eds[(h, i)].append((o, o + 1, "&"))
        while True:                                                       # one that hands its pointer on to one that stays has to stay as well, and the other way round
            more = {k for k in cand - bad if any(t in bad for t in uses[k])} | {t for k in bad & cand for t in uses[k] if t not in bad}
            if not more: break
            bad |= more
        good = sorted(cand - bad)
        if not good: return n
        _apply(path, u.src, sorted({e for k in good for e in eds[k]}))
        if refused(path, u.src, flags, "pointer_params"): skip |= set(good); continue
        n += len(good)
    return n


def text_copies(path, flags):
    u = Unit(path, flags); eds = []
    if u.errs: return 0
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.VAR_DECL or not _mine(c, path) or not re.match(r"(?:const )?std::basic_string<char", c.type.get_canonical().spelling) or c.type.kind == TK.LVALUEREFERENCE: continue
        a = c.location.offset + len(c.spelling); m = re.fullmatch(r"\s*[({]\s*([A-Za-z_][\w.]*)\s*[)}]\s*", u.src[a:c.extent.end.offset].decode(errors="replace"))
        if m: eds.append((a, c.extent.end.offset, f" = {m[1]}"))
    if not eds: return 0
    _apply(path, u.src, eds)
    return 0 if refused(path, u.src, flags, "text_copies") else len(eds)


def literal_results(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\bchar\b", u.src): return n
        defs = {}
        for c, _ in _walk(u.tu.cursor):
            if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path): defs.setdefault(c.canonical.hash, []).append(c)
        for h, fs in defs.items():
            f = next((x for x in fs if x.is_definition()), None)
            if f is None or f.location.offset in skip or f.result_type.get_canonical().spelling != "const char *" or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
            rs = [r for r, _ in _walk(_body(f)) if r.kind == K.RETURN_STMT and _kids(r)]
            lit = lambda e: (e := _bare(e)).kind == K.STRING_LITERAL or e.kind == K.CONDITIONAL_OPERATOR and all(lit(k) for k in _kids(e)[1:])
            if not rs or not all(lit(_kids(r)[0]) for r in rs): continue
            bad = False
            for c, _ in _walk(u.tu.cursor):
                if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.canonical.hash != h or not _mine(c, path): continue
                q = u.up(c)
                while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q = u.up(q)
                if q is not None and (q.kind in (K.BINARY_OPERATOR, K.UNARY_OPERATOR, K.ARRAY_SUBSCRIPT_EXPR) or q.kind == K.VAR_DECL and "string" not in q.type.get_canonical().spelling or q.kind == K.RETURN_STMT and "string" not in (u.fn(c).result_type.get_canonical().spelling if u.fn(c) is not None else "")): bad = True; break
            if bad: skip.add(f.location.offset); continue
            eds = []
            for d in fs:
                a = d.extent.start.offset; m = re.search(rb"(?:const\s+char|char\s+const)\s*\*\s*(?:const\s+)?(?=(?:\w+::)*$)", u.src[a:d.location.offset])
                if not m: eds = None; break
                eds.append((a + m.start(), a + m.end(), "std::string "))
            if eds is None: skip.add(f.location.offset); continue
            for r in rs:                                                                # a choice of two literals is still one of characters
                e = _bare(_kids(r)[0])
                if e.kind == K.CONDITIONAL_OPERATOR: eds.append((_kids(r)[0].extent.start.offset, _kids(r)[0].extent.end.offset, f"std::string({u.text(_kids(r)[0])})"))
            if b"<string>" not in u.src: eds.append((0, 0, "#include <string>\n"))
            hit = eds; at = f.location.offset; break
        if not hit: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "literal_results"): skip.add(at); continue
        n += 1
    return n


def _bare(e):
    e = _strip(e)
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
    return e


def fixed_streams(path, flags):
    u = Unit(path, flags)
    if u.errs or u.templates or b"ostream" not in u.src: return 0
    defs, calls, refs = {}, {}, {}
    for c, _ in _walk(u.tu.cursor):
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path): defs.setdefault(c.canonical.hash, []).append(c)
        if c.kind == K.CALL_EXPR and c.referenced is not None and _mine(c, path): calls.setdefault(c.referenced.canonical.hash, []).append(c)
        if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and c.referenced is not None and _mine(c, path): refs[c.referenced.canonical.hash] = refs.get(c.referenced.canonical.hash, 0) + 1
    cand, param = {}, {}
    for h, fs in defs.items():
        f = next((x for x in fs if x.is_definition()), None)
        if f is None or f.spelling.startswith("operator") or f.kind == K.CXX_METHOD and f.is_virtual_method() or f.spelling == "main": continue
        i = [i for i, p in enumerate(f.get_arguments()) if re.fullmatch(r"std::basic_ostream<char> &", p.type.get_canonical().spelling)]
        if len(i) == 1 and refs.get(h, 0) == len(calls.get(h, [])) and calls.get(h): cand[h] = i[0]; param[list(f.get_arguments())[i[0]].hash] = h
    while True:                                                                    # each call hands over std::cout, or the stream of another such function
        bad = {h for h, i in cand.items() for c in calls[h] if len(list(c.get_arguments())) <= i or not (re.sub(r"\s", "", u.text(e := _bare(list(c.get_arguments())[i]))) in ("std::cout", "cout") or e.kind == K.DECL_REF_EXPR and e.referenced is not None and param.get(e.referenced.hash) in cand)}
        if not bad: break
        for h in bad: del cand[h]
    if not cand: return 0
    eds = []
    def cut(xs, i):
        """The edit that takes the i-th of the things in a list out."""
        if i + 1 < len(xs): return xs[i].extent.start.offset, xs[i + 1].extent.start.offset, ""
        return (xs[i - 1].extent.end.offset if i else xs[i].extent.start.offset), xs[i].extent.end.offset, ""
    for h, i in cand.items():
        for d in defs[h]: eds.append(cut(list(d.get_arguments()), i))
        for c in calls[h]: eds.append(cut(list(c.get_arguments()), i))
    gone = [(a, b) for a, b, _ in eds]
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.DECL_REF_EXPR and x.referenced is not None and param.get(x.referenced.hash) in cand and _mine(x, path) and not any(a <= x.extent.start.offset < b for a, b in gone): eds.append((x.extent.start.offset, x.extent.end.offset, "std::cout"))
    _apply(path, u.src, sorted(set(eds)))
    return 0 if refused(path, u.src, flags, "fixed_streams") else len(cand)


def new_texts(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or b"heap_new" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "heap_new" or not _mine(c, path) or c.extent.start.offset in skip: continue
            st = u.stmt(c)
            if st is None or u.maybe(c, st): continue
            for a in c.get_arguments():
                if re.match(r"(?:const )?std::basic_string<char", a.type.get_canonical().spelling) and _bare(a).kind != K.DECL_REF_EXPR:
                    t = fresh(u.src, "s"); o = st.extent.start.offset; hit = [(o, o, f"std::string {t} = {u.text(a)};\n{_indent_at(u.src, o)}"), (a.extent.start.offset, a.extent.end.offset, t)]; break
            if hit: break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "new_texts"): skip.add(c.extent.start.offset); continue
        n += 1
    return n

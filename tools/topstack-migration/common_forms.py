"""V95: forms that turned up in programs drawn at random, each a small rewrite to a form the other rules know.

  range_names        `std::begin(v)` of a container is `v.begin()`
  inline_words       `inline` on a function goes: the file is one program
  min_lists          `std::min({a, b, c})` is `std::min(std::min(a, b), c)`
  vector_ptr_params  `void f(std::vector<int>* v)`, always given `&x`, takes a reference
  permutations       `std::next_permutation(v.begin(), v.end())` is a function of its own
  compares           `a.compare(b)` is a function of its own
  finds              `s.find(t)` of a std::string is a function of its own
  string_names       `std::basic_string<char>` is std::string
  const_fields       `const int n;` in a struct loses its const, which only stops copies
  value_results      `const std::string& f()` whose result is only read gives a copy
  bool_tests         `f(x) == true` is `f(x)`
  moves              `std::move(x)` of a variable that isn't used again is `x`
  direct_ctors       a struct whose constructor only fills its fields is made with braces
  number_locals      `const double e = 1e-9;` loses its const; an unread `= NAN` is 0
  whole_floats       `int n = 1e5 + 5;` and `(int)(1e7)` are whole numbers
  float_points       `1e-9`, `5.` and `.5` are `1.0e-9`, `5.0` and `0.5`
  array_sizes        `int a[limit];` with a named constant is `int a[16];`
  float_tests        `std::abs(e - f(x)) < eps` with a float names `f(x)` first
  const_texts        a global or static text that nothing changes stands in each function that reads it
  passed_texts       a global text that changes is main's, and handed to the functions that use it
  array_ranges       `for (T x : a)` over an array counts
  choice_places      `(c ? a : b)[i]` is `(c ? a[i] : b[i])`
  best_elements      `*std::max_element(v.begin(), v.end(), less)` is found by a loop
  plain_tables       a `static const int t[]` in a function is an ordinary array
  lent_letters       `move(s[i], n)` with a `char&` goes through a variable
  struct_tables      a constant table of structs is a vector
  paren_lists        `Point(1, 2)` of a plain struct is `Point{1, 2}`
  std_names          `all_of(v.begin(), ...)` gets its `std::`
  range_puts         `v.assign(w.begin(), w.end())` and `v.insert(v.end(), w.begin(), w.end())`
  uniques            `v.erase(std::unique(...), v.end())`
  padded_texts       `std::setw(8) << name` prints a text with its spaces
  vector_orders      `a < b` of two vectors
  number_params      `const int& n` is `int n`
  named_lists        `auto xs = {1, 2, 3};` is a vector; listed_loops: `for (int x : {1, 2})` too
  made_texts         `std::string t(f(s));` is `std::string t = f(s);`
  math_steps         `int k = static_cast<int>(std::sqrt(x));` declares k first
  literal_names      `const char* text = "...";` that is only handed on is the literal
  shared_arrays      a std::array outside the functions is a vector
  text_params        `void f(const char* s)` that only reads s takes a `const std::string&`
  template_methods   a class template's methods go into it; default_members: `Queue() = default;` goes
  popped_values      `const int& t = top(); s.pop(); return t;` copies
  same_named_templates, printed_templates   templates that share a name, or print
  copied_params      `void f(std::vector<int> v)` that changes v copies it itself
  range_tests        `std::all_of(v.begin() + 1, v.end(), ...)` is a loop
  reverse_loops      `for (auto it = v.rbegin(); it != v.rend(); ++it)` counts down
  double_nots        `if (!(!ok))` is `if (ok)`
  moved_elements     `a.push_back(b.back());` names the element
  letter_steps       `return s[m - 1];` and `t += tolower(s[i]);` name the letter first
  reversed_results   `return {s.rbegin(), s.rend()};` names its string first
  function_params    a function that is given another function (`f(g)`, by pointer or std::function) is written once for each: `f_g()`"""
from text_type import is_text
import re

import clang.cindex as cl
from certify_rewrites import _parse, _walk, _kids, _txt, _strip, _apply, _mine, _body, _indent_at, _fns, _member_fns, ROOT
from plain_forms import _again, _op, _stmts
from cells import _reach

K, TK = cl.CursorKind, cl.TypeKind
SEQ = re.compile(r"(?:const )?std::(?:__cxx11::)?(vector|basic_string|list|deque|set|map|multiset|multimap|unordered_set|unordered_map|array)<")


NUMBERS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.DOUBLE, TK.CHAR_S, TK.BOOL, TK.UCHAR, TK.SHORT, TK.USHORT)


def _class(t):
    c = t.get_canonical()
    if c.kind == TK.LVALUEREFERENCE: c = c.get_pointee()
    if c.spelling.replace("const ", "") == "topstack::Str": return "basic_string"
    m = SEQ.match(c.spelling)
    return None if not m or m[1] == "basic_string" and not is_text(c.spelling) else m[1]


def _decl(src, v):
    """(end, text) of a variable's declaration: clang leaves the last `)` of `T v(x)` out."""
    e = v.extent.end.offset; t = _txt(src, v)
    if t.count("(") == t.count(")") + 1 and src[e:e + 1] == b")": return e + 1, t + ")"
    return e, t


@_again
def range_names(tu, src, path):
    out = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("begin", "end", "cbegin", "cend", "rbegin", "rend", "size") or not _mine(c, path): continue
        a = list(c.get_arguments())
        if len(a) != 1 or c.referenced is None or c.referenced.kind not in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE) or _mine(c.referenced, path): continue
        e = _strip(a[0])
        if e.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or not _class(e.type): continue
        if re.match(r"(std\s*::\s*)?" + c.spelling + r"\s*\(", _txt(src, c)) is None: continue
        out.append((c.extent.start.offset, c.extent.end.offset, f"{_txt(src, e)}.{c.spelling}()"))
    return out


@_again
def inline_words(tu, src, path):
    out = []
    for f, _ in _walk(tu.cursor):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) or not _mine(f, path): continue
        for t in f.get_tokens():
            if t.extent.start.offset >= f.location.offset: break
            if t.spelling == "inline":
                e = t.extent.end.offset
                while src[e:e + 1] in (b" ", b"\t"): e += 1
                out.append((t.extent.start.offset, e, ""))
    return list(dict.fromkeys(out))


@_again
def min_lists(tu, src, path):
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("min", "max") or not _mine(c, path): continue
        a = list(c.get_arguments())
        if len(a) != 1 or not re.match(r"std\s*::\s*(min|max)\s*\(\s*\{", _txt(src, c)): continue
        l = next((x for x, _ in _walk(a[0]) if x.kind == K.INIT_LIST_EXPR), None)
        vs = _kids(l) if l is not None else []
        while len(vs) == 1 and vs[0].kind in (K.UNEXPOSED_EXPR, K.INIT_LIST_EXPR) and len(_kids(vs[0])) > 0 and _txt(src, vs[0]).strip().startswith("{"): vs = _kids(vs[0])
        if len(vs) < 2 or any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) for v in vs for x, _ in _walk(v)): continue
        if any(_strip(v).kind == K.INIT_LIST_EXPR for v in vs) or len({v.type.get_canonical().spelling.replace("const ", "") for v in vs}) != 1: continue
        ts = [_txt(src, v) for v in vs]; T = vs[0].type.get_canonical().spelling.replace("const ", "")
        r = ts[0]
        for t in ts[1:]: r = f"std::{c.spelling}<{T}>({r}, {t})"
        return [(c.extent.start.offset, c.extent.end.offset, r)]


@_again
def vector_ptr_params(tu, src, path):
    fns = _fns(tu, path) + _member_fns(tu, path)
    for f in fns:
        if f.spelling in ("main", ROOT) or f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
        for k, q in enumerate(f.get_arguments()):
            t = q.type.get_canonical()
            if t.kind != TK.POINTER or not _class(t.get_pointee()) or q.type.is_const_qualified(): continue
            star = [x for x in q.get_tokens() if x.spelling == "*"]
            if not star or star[-1].extent.start.offset > q.location.offset: continue
            up = {x.hash: p for x, p in _walk(f) if p is not None}; edits, ok, mine_, passed = [(star[-1].extent.start.offset, star[-1].extent.end.offset, "&")], True, 0, set()
            for x, _ in _walk(tu.cursor):                                                   # its calls
                if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash and _mine(x, path):
                    a = list(x.get_arguments()); mine_ += 1
                    if len(a) <= k: ok = False; break
                    v = _strip(a[k])
                    if v.kind == K.UNARY_OPERATOR and [y.spelling for y in v.get_tokens()][:1] == ["&"]: edits.append((v.extent.start.offset, v.extent.end.offset, _txt(src, _kids(v)[0])))
                    elif v.kind == K.DECL_REF_EXPR and v.referenced is not None and v.referenced.hash == q.hash: passed.add(v.extent.start.offset)      # handed on to itself
                    else: ok = False; break
            if not ok or not mine_: continue
            for x, _ in _walk(_body(f)):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != q.hash or x.extent.start.offset in passed: continue
                p = up.get(x.hash); y = x
                while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): y = p; p = up.get(p.hash)
                if p is not None and p.kind == K.MEMBER_REF_EXPR:
                    o = x.extent.end.offset
                    while src[o:o + 1] in (b" ", b")", b"\n", b"\t"): o += 1
                    if src[o:o + 2] != b"->": ok = False; break
                    edits.append((o, o + 2, "."))
                elif p is not None and p.kind == K.UNARY_OPERATOR and _txt(src, p).startswith("*"):
                    g = up.get(p.hash); a, b = p.extent.start.offset, p.extent.end.offset
                    if g is not None and g.kind == K.PAREN_EXPR: a, b = g.extent.start.offset, g.extent.end.offset
                    edits.append((a, b, q.spelling))
                else: ok = False; break
            if not ok: continue
            for d, _ in _walk(tu.cursor):                                                   # a declaration before the definition
                if d.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and not d.is_definition() and _mine(d, path) and d.canonical.hash == f.canonical.hash:
                    s = [x for x in list(d.get_arguments())[k].get_tokens() if x.spelling == "*"]
                    if not s: ok = False; break
                    edits.append((s[-1].extent.start.offset, s[-1].extent.end.offset, "&"))
            if ok: return edits


def _before_functions(tu, path):
    """Where a helper of the standard types only may stand: before the program's first own declaration."""
    return min(c.extent.start.offset for c in tu.cursor.get_children() if _mine(c, path) and c.kind in (K.FUNCTION_DECL, K.CLASS_DECL, K.STRUCT_DECL, K.NAMESPACE, K.VAR_DECL, K.FUNCTION_TEMPLATE, K.CLASS_TEMPLATE, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL, K.ENUM_DECL))


PERM = """// std::{w}_permutation: the {w} order of the elements, false when it starts again
static bool topstack_{w}_permutation({V}& v) {{
    int n = static_cast<int>(v.size());
    int i = n - 2;
    while (i >= 0) {{
        if (v[i] {lt} v[i + 1]) {{ break; }}
        i = i - 1;
    }}
    int lo = 0;
    if (i >= 0) {{
        lo = i + 1;
        int j = n - 1;
        while (j > i) {{
            if (v[i] {lt} v[j]) {{ break; }}
            j = j - 1;
        }}
        {T} t = v[i];
        v[i] = v[j];
        v[j] = t;
    }}
    int hi = n - 1;
    while (lo < hi) {{
        {T} x = v[lo];
        v[lo] = v[hi];
        v[hi] = x;
        lo = lo + 1;
        hi = hi - 1;
    }}
    return i >= 0;
}}
"""


@_again
def permutations(tu, src, path):
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("next_permutation", "prev_permutation") or not _mine(c, path): continue
        a = list(c.get_arguments())
        if len(a) != 2: continue
        m = [re.fullmatch(r"([\w.]+)\.(begin|end)\(\)", re.sub(r"\s+", "", _txt(src, x))) for x in a]
        if not m[0] or not m[1] or m[0][1] != m[1][1] or (m[0][2], m[1][2]) != ("begin", "end"): continue
        v = next((x for x, _ in _walk(a[0]) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _class(x.type) in ("vector", "basic_string")), None)
        if v is None: continue
        if _class(v.type) == "basic_string": V, T = "std::string", "char"
        else:
            T = v.type.get_canonical().get_template_argument_type(0).get_canonical()
            if T.kind == TK.RECORD or T.kind == TK.POINTER: continue
            T = T.spelling; V = f"std::vector<{T}>"
        w = c.spelling[:4]; f = f"topstack_{w}_permutation"; e = [(c.extent.start.offset, c.extent.end.offset, f"{f}({m[0][1]})")]
        if f"{f}({V}&".encode() not in src: o = _before_functions(tu, path); e.append((o, o, PERM.format(w=w, V=V, T=T, lt="<" if w == "next" else ">")))
        return e


COMPARE = """// std::string's compare: below 0, 0 or above 0; for texts of which one begins the other, how much longer a is
static int topstack_compare(const std::string& a, const std::string& b) {
    int n = static_cast<int>(a.size());
    int m = static_cast<int>(b.size());
    int i = 0;
    while (i < n && i < m) {
        char x = a[i];
        char y = b[i];
        if (x != y) { return static_cast<int>(static_cast<unsigned char>(x)) - static_cast<int>(static_cast<unsigned char>(y)); }
        i = i + 1;
    }
    return n - m;
}
"""


@_again
def compares(tu, src, path):
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "compare" or not _mine(c, path): continue
        a = list(c.get_arguments()); k = _kids(c)
        if len(a) != 1 or not k or k[0].kind != K.MEMBER_REF_EXPR or not _kids(k[0]): continue
        o = _strip(_kids(k[0])[0])
        if _class(o.type) != "basic_string" or re.search(r"->\s*compare", _txt(src, k[0])): continue
        t = _strip(a[0]).type.get_canonical().spelling
        if not ("basic_string<char>" in t or "char" in t and ("[" in t or "*" in t)): continue
        e = [(c.extent.start.offset, c.extent.end.offset, f"topstack_compare({_txt(src, o)}, {_txt(src, a[0])})")]
        if b"static int topstack_compare(" not in src:
            p = _before_functions(tu, path); e.append((p, p, COMPARE))
        if b"#include <string>" not in src: e.append((0, 0, "#include <string>\n"))
        return e


FIND = """// std::string's find of a text, from a place on
static std::size_t topstack_find(const std::string& s, const std::string& t, int from) {
    int n = static_cast<int>(s.size());
    int m = static_cast<int>(t.size());
    int i = from;
    if (n < 0 || m < 0) { return std::string::npos; }
    while (i >= 0 && i <= n - m) {
        int j = 0;
        while (j < m) {
            char x = s[i + j];
            char y = t[j];
            if (x != y) { break; }
            j = j + 1;
        }
        if (j == m) { return static_cast<std::size_t>(i); }
        i = i + 1;
    }
    return std::string::npos;
}
"""


@_again
def finds(tu, src, path):
    """`s.find(t)` of a std::string, not a letter or a literal text."""
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "find" or not _mine(c, path): continue
        a = [x for x in c.get_arguments() if x.extent.end.offset > x.extent.start.offset and _txt(src, x).strip() and x.extent.start.offset >= c.extent.start.offset]; k = _kids(c)
        if not 1 <= len(a) <= 2 or not k or k[0].kind != K.MEMBER_REF_EXPR or not _kids(k[0]): continue
        o = _strip(_kids(k[0])[0]); t = _strip(a[0])
        while t.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR) and len(_kids(t)) == 1: t = _strip(_kids(t)[0])
        if _class(o.type) != "basic_string" or re.search(r"->\s*find", _txt(src, k[0])) or _class(t.type) != "basic_string" or t.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.CALL_EXPR): continue
        f = "0" if len(a) == 1 else f"static_cast<int>({_txt(src, a[1])})"
        e = [(c.extent.start.offset, c.extent.end.offset, f"topstack_find({_txt(src, o)}, {_txt(src, a[0])}, {f})")]
        if b"topstack_find(const std::string&" not in src:
            p = _before_functions(tu, path); e.append((p, p, FIND))
        if b"#include <string>" not in src: e.append((0, 0, "#include <string>\n"))
        return e


@_again
def reversed_results(tu, src, path):
    for c, _ in _walk(tu.cursor):
        if c.kind != K.RETURN_STMT or not _mine(c, path): continue
        m = re.fullmatch(rb"return\s*\{\s*([\w.]+?)\.c?rbegin\(\)\s*,\s*([\w.]+?)\.c?rend\(\)\s*\}", src[c.extent.start.offset:c.extent.end.offset])
        if not m or m[1] != m[2]: continue
        f = next((f for f in _fns(tu, path) + _member_fns(tu, path) if f.extent.start.offset <= c.extent.start.offset < f.extent.end.offset), None)
        if f is None or _class(f.result_type) != "basic_string": continue
        a = c.extent.start.offset; ind = _indent_at(src, a); v = m[1].decode()
        return [(a, c.extent.end.offset, f"std::string topstack_back({v}.rbegin(), {v}.rend());\n{ind}return topstack_back")]


@_again
def letter_steps(tu, src, path):
    """`return s[m - 1];` and `t += tolower(s[i]);`: the letter gets a name first."""
    from array_rewrites import fresh
    from certify_rewrites import _conditional_part, _has_block
    for blk, _ in _walk(tu.cursor):
        if blk.kind != K.COMPOUND_STMT or not _mine(blk, path): continue
        for s in _kids(blk):
            if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT, K.DECL_STMT): continue
            a = s.extent.start.offset; ind = _indent_at(src, a)
            if s.kind == K.RETURN_STMT and _kids(s):
                e = _strip(_kids(s)[0])
                if e.kind == K.CALL_EXPR and e.spelling == "operator[]" and _class(_kids(e)[0].type) == "basic_string" and not re.fullmatch(r"\w+\[\w+\]", _txt(src, e)):
                    v = fresh(src, "l"); return [(a, a, f"char {v} = {_txt(src, e)};\n{ind}"), (e.extent.start.offset, e.extent.end.offset, v)]
            scan = _kids(s)[0] if s.kind == K.IF_STMT else s
            if _has_block(scan): continue
            up = {x.hash: p for x, p in _walk(scan)}
            for c, p in _walk(scan):
                if c.kind != K.CALL_EXPR or c.spelling not in ("tolower", "toupper") or c.referenced is None or _mine(c.referenced, path): continue
                q = list(c.get_arguments())
                if len(q) != 1 or _conditional_part(c, scan, up) or re.search(r"\+\+|--|=", _txt(src, q[0])): continue
                x = q[0]
                while x.kind == K.UNEXPOSED_EXPR and len(_kids(x)) == 1: x = _kids(x)[0]
                T = x.type.get_canonical().spelling.replace("const ", "")
                if T not in ("char", "int", "unsigned char"): continue
                if any(y.kind == K.CALL_EXPR and y.referenced is not None and _mine(y.referenced, path) or re.search(r"\+\+|--", _txt(src, y)) for y, _ in _walk(scan)): continue
                v, w = fresh(src, "l"), fresh(src, "m")
                return [(a, a, f"{T} {v} = {_txt(src, q[0])};\n{ind}int {w} = {c.spelling}({v});\n{ind}"), (c.extent.start.offset, c.extent.end.offset, w)]


@_again
def bool_tests(tu, src, path):
    """`f(x) == true` is `f(x)`, `f(x) == false` is `!f(x)`: of a bool only."""
    for x, _ in _walk(tu.cursor):
        if x.kind != K.BINARY_OPERATOR or not _mine(x, path) or len(_kids(x)) != 2: continue
        l, r = _kids(x); op = src[l.extent.end.offset:r.extent.start.offset].decode().strip()
        if op == "&&" and _strip(r).kind == K.STRING_LITERAL or op == "&&" and r.kind == K.UNEXPOSED_EXPR and next((y for y, _ in _walk(r) if y.kind == K.STRING_LITERAL), None) is not None and re.fullmatch(r'\s*(?:"(?:[^"\\]|\\.)*"\s*)+', _txt(src, r)):
            return [(x.extent.start.offset, x.extent.end.offset, _txt(src, l))]                # assert(ok && "what went wrong")
        if op not in ("==", "!="): continue
        core = lambda y: core(_kids(y)[0]) if y.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(y)) == 1 else y
        a, b = core(l), core(r)
        if a.kind == K.CXX_BOOL_LITERAL_EXPR: a, b, l, r = b, a, r, l
        if b.kind != K.CXX_BOOL_LITERAL_EXPR or a.type.get_canonical().kind != TK.BOOL or a.kind == K.CXX_BOOL_LITERAL_EXPR: continue
        yes = (_txt(src, b) == "true") == (op == "=="); t = _txt(src, l).strip()
        if not yes: t = f"!{t}" if re.fullmatch(r"[\w.:]+(?:\([^()]*\))?|\(.*\)", t, re.S) and t.count("(") <= 1 else f"!({t})"
        return [(x.extent.start.offset, x.extent.end.offset, t)]


@_again
def moves(tu, src, path):
    """`std::move(x)` of a variable that the function doesn't use again is a copy of x."""
    fns = _fns(tu, path) + _member_fns(tu, path)
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "move" or not _mine(c, path) or len(list(c.get_arguments())) != 1: continue
        v = _strip(list(c.get_arguments())[0]); f = next((f for f in fns if f.extent.start.offset <= c.extent.start.offset < f.extent.end.offset), None)
        if v.kind != K.DECL_REF_EXPR or v.referenced is None or v.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or f is None: continue
        t = v.referenced.type.get_canonical()
        if t.kind == TK.RECORD:
            if t.spelling.startswith(("std::unique_ptr", "std::shared_ptr")) or v.referenced.semantic_parent.kind == K.TRANSLATION_UNIT: continue
            up, x, loop = {y.hash: p for y, p in _walk(f) if p is not None}, c, False
            while x.hash in up:
                x = up[x.hash]
                if x.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT) and v.referenced.extent.start.offset < x.extent.start.offset: loop = True
            if loop or any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == v.referenced.hash and y.extent.start.offset >= c.extent.end.offset for y, _ in _walk(f)): continue
        elif t.kind == TK.LVALUEREFERENCE or t.kind == TK.RVALUEREFERENCE: continue
        if not re.match(r"(std\s*::\s*)?move\s*\(", _txt(src, c)): continue
        return [(c.extent.start.offset, c.extent.end.offset, v.spelling)]


@_again
def string_names(tu, src, path):
    """`std::basic_string<char>`, as an instance of a template is written, is std::string."""
    return [(m.start(), m.end(), "std::string") for m in re.finditer(rb"std::(?:__cxx11::)?basic_string<char(?:, std::char_traits<char>(?:, std::allocator<char> ?)?)?>", src)]


@_again
def const_fields(tu, src, path):
    """`const std::string name;` in a struct: the compiler has checked that nothing changes it; the const only stops copies."""
    out = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.FIELD_DECL or not _mine(c, path) or not c.type.is_const_qualified() or c.type.get_canonical().kind in (TK.LVALUEREFERENCE, TK.POINTER, TK.CONSTANTARRAY): continue
        ts = [t for t in c.get_tokens() if t.spelling == "const" and t.extent.start.offset < c.location.offset]
        if len(ts) != 1: continue
        e = ts[0].extent.end.offset
        while src[e:e + 1] == b" ": e += 1
        out.append((ts[0].extent.start.offset, e, ""))
    return list(dict.fromkeys(out))


@_again
def value_results(tu, src, path):
    """`const std::string& f()` whose result is only read on the spot gives a copy."""
    fns = _fns(tu, path) + _member_fns(tu, path)
    for f in fns:
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling.startswith("operator") or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
        t = f.result_type
        if t.kind != TK.LVALUEREFERENCE or not t.get_pointee().is_const_qualified(): continue
        if _class(t) != "basic_string" and t.get_pointee().get_canonical().kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.DOUBLE, TK.FLOAT, TK.BOOL, TK.CHAR_S, TK.LONGLONG, TK.ULONGLONG): continue
        ok = True
        for x, p in _walk(tu.cursor):
            if x.kind == K.VAR_DECL and x.type.kind == TK.LVALUEREFERENCE and _mine(x, path) and any(y.kind == K.CALL_EXPR and y.referenced is not None and y.referenced.canonical.hash == f.canonical.hash for y, _ in _walk(x)): ok = False; break
            if x.kind == K.UNARY_OPERATOR and _mine(x, path) and _txt(src, x).startswith("&") and _kids(x) and _strip(_kids(x)[0]).kind == K.CALL_EXPR and _strip(_kids(x)[0]).referenced is not None and _strip(_kids(x)[0]).referenced.canonical.hash == f.canonical.hash: ok = False; break
        if not ok: continue
        edits = []
        for c, _ in _walk(tu.cursor):
            if c.kind != f.kind or not _mine(c, path) or c.canonical.hash != f.canonical.hash: continue
            head = src[c.extent.start.offset:c.location.offset]
            k = re.search(rb"\bconst\s+", head); a = head.rfind(b"&")
            if not k or a < 0: return None
            o = c.extent.start.offset; edits += [(o + k.start(), o + k.end(), ""), (o + a, o + a + 1, "")]
        return edits


def direct_ctors(path, flags):
    """A struct without methods whose constructors only hand their parameters to its fields is made with braces, before plain_objects would write it a `T_make`."""
    from certify_rewrites import ctor_aggregate
    tu, errs = _parse(path, flags)
    if errs: return 0
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path): continue
        ks = _kids(c); cs = [k for k in ks if k.kind == K.CONSTRUCTOR]
        if cs and all(_body(k) is not None and not _kids(_body(k)) for k in cs) and all(k.kind in (K.FIELD_DECL, K.CONSTRUCTOR, K.CXX_ACCESS_SPEC_DECL) for k in ks): return ctor_aggregate(path, flags)
    return 0


@_again
def number_locals(tu, src, path):
    """`const double eps = 1e-9;` in a function loses its const; `double t = NAN;` starts at 0 when it is given a value before anything reads it."""
    out = []
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or v.type.get_canonical().kind not in (TK.FLOAT, TK.DOUBLE) or v.storage_class == cl.StorageClass.STATIC: continue
        f = next((f for f in _fns(tu, path) + _member_fns(tu, path) if f.extent.start.offset <= v.extent.start.offset < f.extent.end.offset), None)
        if f is None or len(_kids(p)) != 1: continue
        t = _txt(src, v)
        if m := re.match(r"(const\s+|constexpr\s+)(?=\w)", t): out.append((v.extent.start.offset, v.extent.start.offset + len(m[1]), "")); continue
        m = re.fullmatch(r"(\w+\s+\w+\s*=\s*)(NAN|std::nan\(\"\"\)|std::numeric_limits<\w+>::quiet_NaN\(\))", t)
        if not m: continue
        up = {x.hash: q for x, q in _walk(f) if q is not None}
        refs = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
        if refs:
            a = refs[0]; q = up.get(a.hash)
            if q is None or q.kind != K.BINARY_OPERATOR or _kids(q)[0].hash != a.hash or _op(src, q) != "=": continue
            b = up.get(q.hash)
            if b is None or b.kind != K.COMPOUND_STMT or any(not b.extent.start.offset <= x.extent.start.offset < b.extent.end.offset for x in refs): continue
            if any(q.extent.start.offset <= x.extent.start.offset < q.extent.end.offset for x in refs[1:]): continue
        out.append((v.extent.start.offset + m.start(2), v.extent.start.offset + m.end(2), "0.0"))
    return out


@_again
def whole_floats(tu, src, path):
    """`int n = 1e5 + 5;` is `int n = 100005;`, `(int)(1e7)` is `10000000`: literals only, and every step is exact."""
    import ast
    from fractions import Fraction
    INTS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG)
    core = lambda y: core(_kids(y)[0]) if y.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(y)) == 1 else y
    def value(t):
        def ev(e):
            if isinstance(e, ast.Constant) and type(e.value) in (int, float): return Fraction(t2[e.col_offset:e.end_col_offset])
            if isinstance(e, ast.BinOp) and type(e.op) in (ast.Add, ast.Sub, ast.Mult):
                a, b = ev(e.left), ev(e.right); return a + b if isinstance(e.op, ast.Add) else a - b if isinstance(e.op, ast.Sub) else a * b
            raise ValueError
        if not re.fullmatch(r"[\d.eE+\-*() ]+", t) or re.search(r"\b0\d", t): return None
        t2 = t.strip()
        try: v = ev(ast.parse(t2, mode="eval").body)
        except (ValueError, SyntaxError): return None
        return int(v) if v.denominator == 1 and 0 <= v <= 2147483647 else None
    out = []
    for x, _ in _walk(tu.cursor):
        if not _mine(x, path): continue
        if x.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR): e = next((y for y in _kids(x) if y.kind.is_expression()), None); at = x
        elif x.kind == K.VAR_DECL: e = next((y for y in _kids(x)[::-1] if y.kind.is_expression()), None); at = e
        elif x.kind == K.UNEXPOSED_EXPR and len(_kids(x)) == 1: e = at = _kids(x)[0]                       # V104: handed to a function: `f(1e9 + 1)`
        else: continue
        if e is None or x.type.get_canonical().kind not in INTS or core(e).type.get_canonical().kind != TK.DOUBLE: continue
        n = value(_txt(src, core(e)))
        if n is not None: out.append((at.extent.start.offset, at.extent.end.offset, str(n)))
    return out[:1]


@_again
def float_points(tu, src, path):
    """`1e-9`, `5.` and `.5` are `1.0e-9`, `5.0` and `0.5`: the same numbers, as the checker reads them."""
    out = {}
    for x, _ in _walk(tu.cursor):
        if x.kind != K.FLOATING_LITERAL or not _mine(x, path): continue
        m = re.match(rb"(\d*)(\.\d*)?([eE][+-]?\d+)?[fF]?(?![\w.])", src[x.extent.start.offset:x.extent.start.offset + 60])
        if not m or not (m[1] or m[2]) or m[1] and m[2] and len(m[2]) > 1 or not (m[2] or m[3]): continue
        a = x.extent.start.offset
        out[a] = (a, a + m.end(2 if m[2] else 1), f"{(m[1] or b'0').decode()}.{(m[2] or b'')[1:].decode() or '0'}")
    return list(out.values())


@_again
def array_sizes(tu, src, path):
    """`int a[limit];` with a named constant is `int a[16];`."""
    out = []
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or v.type.get_canonical().kind != TK.CONSTANTARRAY: continue
        o = v.location.offset + len(v.spelling); m = re.match(rb"\s*\[\s*([^\[\]]*[A-Za-z_][^\[\]]*)\](?!\s*\[)", src[o:v.extent.end.offset])
        if m and b"sizeof" not in m[1]: out.append((o + m.start(1), o + m.end(1), str(v.type.get_canonical().element_count)))
        t = v.type.get_canonical()
        if t.element_count <= 4096 and t.element_type.get_canonical().kind in NUMBERS and t.element_type.get_canonical().kind != TK.CHAR_S and v.storage_class != cl.StorageClass.STATIC and re.fullmatch(rb"\s*\[[^\[\]=]*\]\s*", src[o:v.extent.end.offset]) and len(_kids(p)) == 1 \
           and not re.search(rb"std\s*::\s*\w+\s*\(\s*" + v.spelling.encode() + rb"\b", src):       # `std::iota(a, a + n, 0)` has rules of its own
            out.append((v.extent.end.offset, v.extent.end.offset, " = {}"))              # nothing of it was there to be read
    return out


@_again
def float_tests(tu, src, path):
    """`std::abs(e - f(x)) < eps` with a float eps: the program's own call gets a name, and the rest is ordinary arithmetic."""
    from array_rewrites import fresh
    from certify_rewrites import _conditional_part, _has_block
    for s in (s for b, _ in _walk(tu.cursor) if b.kind == K.COMPOUND_STMT and _mine(b, path) for s in _kids(b)):
        if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT): continue
        scan = _kids(s)[0] if s.kind == K.IF_STMT else s
        if _has_block(scan) or not any(x.kind == K.DECL_REF_EXPR and x.type.get_canonical().kind == TK.FLOAT for x, _ in _walk(scan)): continue
        up = {x.hash: p for x, p in _walk(scan)}; cs = [x for x, _ in _walk(scan) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL and _mine(x.referenced, path)]
        cs = [c for c in cs if c.type.get_canonical().kind in NUMBERS and not _conditional_part(c, scan, up)]
        if not cs or len(cs) == 1 and s.kind == K.DECL_STMT and _txt(src, s).rstrip(" ;").endswith(_txt(src, cs[0])) and "=" in _txt(src, s): continue
        c = cs[-1]; v = fresh(src, "f"); a = s.extent.start.offset
        if re.fullmatch(r"[\w.\[\]]+\s*=\s*" + re.escape(_txt(src, c)), _txt(src, s).strip()): continue
        return [(a, a, f"{c.type.get_canonical().spelling} {v} = {_txt(src, c)};\n{_indent_at(src, a)}"), (c.extent.start.offset, c.extent.end.offset, v)]


READS = ("size", "length", "empty", "find", "substr", "begin", "end", "cbegin", "cend", "at", "front", "back", "c_str", "compare", "rfind", "find_first_of", "find_first_not_of", "find_last_of", "rbegin", "rend", "starts_with", "ends_with", "contains", "data")


def _only_read(tu, v, path):
    """Nothing in the program changes the text (or table of texts) v, or keeps a way to."""
    up = {}
    for x, p in _walk(tu.cursor):
        if p is not None: up[x.hash] = p
    for x, _ in _walk(tu.cursor):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.canonical.hash != v.canonical.hash: continue
        y, p = x, up.get(x.hash)
        while p is not None and (p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.ARRAY_SUBSCRIPT_EXPR) or p.kind == K.CALL_EXPR and p.spelling == "operator[]"): y, p = p, up.get(p.hash)
        if p is None: return False
        if p.kind == K.MEMBER_REF_EXPR:
            if p.spelling not in READS: return False
        elif p.kind == K.CALL_EXPR:
            if p.spelling in ("operator=", "operator+=", "operator>>") and list(p.get_arguments())[:1] and list(p.get_arguments())[0].extent.start.offset <= x.extent.start.offset < list(p.get_arguments())[0].extent.end.offset: return False
            f = p.referenced
            if f is not None:
                for a, q in zip(p.get_arguments(), f.get_arguments()):
                    if a.extent.start.offset <= x.extent.start.offset < a.extent.end.offset and q.type.kind == TK.LVALUEREFERENCE and not q.type.get_pointee().is_const_qualified(): return False
        elif p.kind == K.UNARY_OPERATOR and p.type.get_canonical().kind == TK.POINTER: return False
        elif p.kind == K.VAR_DECL and p.type.kind == TK.LVALUEREFERENCE and not p.type.get_pointee().is_const_qualified(): return False
        elif p.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and "=" in _op_text(p) and _op_text(p) not in ("==", "!=", "<=", ">=") and _kids(p)[0].extent.start.offset <= x.extent.start.offset < _kids(p)[0].extent.end.offset: return False
    return True


def _op_text(p):
    a, b = _kids(p); ts = [t for t in p.get_tokens() if a.extent.end.offset <= t.extent.start.offset < b.extent.start.offset]
    return ts[0].spelling if ts else ""


@_again
def const_texts(tu, src, path):
    """A global or static std::string (or table of them) that nothing changes stands in each function that reads it."""
    fns = _fns(tu, path) + _member_fns(tu, path)
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None: continue
        outside = p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE, K.UNEXPOSED_DECL); inside = p.kind == K.DECL_STMT and v.storage_class == cl.StorageClass.STATIC and len(_kids(p)) == 1
        if not outside and not inside: continue
        t = v.type.get_canonical(); arr = t.kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY)
        e = t.element_type.get_canonical() if arr else t
        if e.kind != TK.RECORD or _class(e) != "basic_string": continue
        m = re.search(rb"\b" + v.spelling.encode() + (rb"\s*\[[^\]]*\]" if arr else rb"") + rb"\s*(?:=\s*(.+)|\(\s*(\".*\")\s*\)|(\{.*\}))\s*$", src[v.extent.start.offset:v.extent.end.offset], re.S)
        if not m: continue
        i = next(g for g in m.groups() if g).decode()
        if not re.fullmatch(r'[\s{},]*(?:"(?:[^"\\]|\\.)*"[\s{},]*)*', re.sub(r"//[^\n]*|/\*.*?\*/", "", i, flags=re.S)) or not _only_read(tu, v, path): continue
        if any(x.kind == K.CXX_UNARY_EXPR and v.spelling in _txt(src, x) for x, _ in _walk(tu.cursor)): continue
        new = f"const std::vector<std::string> {v.spelling} = {i};" if arr else f"const std::string {v.spelling} = {i};"
        a = p.extent.start.offset if inside else v.extent.start.offset; b = _semi(src, p.extent.end.offset if inside else v.extent.end.offset)
        if inside: return [(a, b, new)] + ([(0, 0, "#include <vector>\n")] if arr and b"#include <vector>" not in src else [])
        if sum(1 for c in tu.cursor.get_children() if c.kind == K.VAR_DECL and c.extent.start.offset == v.extent.start.offset) != 1: continue
        users = [f for f in fns if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == v.canonical.hash for x, _ in _walk(_body(f)))]
        n = sum(1 for x, _ in _walk(tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == v.canonical.hash)
        if n != sum(1 for f in users for x, _ in _walk(_body(f)) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == v.canonical.hash): continue
        edits = [(a, b, "")]
        if v.semantic_parent.kind in (K.CLASS_DECL, K.STRUCT_DECL):                        # `const std::string Shop::name = "x";`: what the class says of it goes too
            d = v.canonical; edits.append((d.extent.start.offset, _semi(src, d.extent.end.offset), ""))
        for f in users: o = _body(f).extent.start.offset + 1; edits.append((o, o, f"\n    {new}"))
        return edits + ([(0, 0, "#include <vector>\n")] if arr and b"#include <vector>" not in src else [])


def _semi(src, o):
    while src[o:o + 1] in (b" ", b"\t", b"\n"): o += 1
    return o + 1 if src[o:o + 1] == b";" else o


def passed_texts(path, flags):
    """A global std::string that the program changes, or a vector that starts with elements, or a static one in a function, is a local of main, handed by reference to every function that uses it, itself or through another."""
    n = 0
    while n < 12:
        tu, errs = _parse(path, flags); src = path.read_bytes()
        if errs: return n
        fns = [f for f in _fns(tu, path) + _member_fns(tu, path)]; main = next((f for f in fns if f.spelling == "main"), None); hit = None
        if main is None: return n
        for v, up_ in _walk(tu.cursor):
            if v.kind != K.VAR_DECL or not _mine(v, path) or v.type.is_const_qualified() or v.type.get_canonical().kind != TK.RECORD or _class(v.type) not in ("basic_string", "vector") or up_ is None: continue
            inside = up_.kind == K.DECL_STMT and v.storage_class == cl.StorageClass.STATIC and len(_kids(up_)) == 1
            if not inside and up_.kind != K.TRANSLATION_UNIT: continue
            vec = _class(v.type) == "vector"; d_ = _decl(src, v)[1]
            if vec:                                                                         # numbers or texts; an empty one outside the functions can stay there
                e_ = v.type.get_canonical().get_template_argument_type(0).get_canonical()
                if e_.kind not in NUMBERS and _class(e_) != "basic_string" or not inside and re.search(r"\b" + v.spelling + r"\s*(\{\s*\})?\s*$", d_): continue
            if (inside or vec) and any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) or x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and not x.referenced.type.is_const_qualified() for x, _ in _walk(v)): continue
            if v.storage_class == cl.StorageClass.EXTERN or not inside and sum(1 for c in tu.cursor.get_children() if c.kind == K.VAR_DECL and c.extent.start.offset == v.extent.start.offset) != 1: continue
            at = lambda x: next((f for f in fns if f.extent.start.offset <= x.extent.start.offset < f.extent.end.offset), None)
            uses = [at(x) for x, _ in _walk(tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
            if not uses or any(f is None for f in uses): continue
            to = _reach(fns); direct = {f.canonical.hash for f in uses}; need = {f.canonical.hash: f for f in fns if f.canonical.hash in direct or to[f.canonical.hash] & direct}
            if main.canonical.hash in to[main.canonical.hash]: continue
            others = {h: f for h, f in need.items() if f.spelling != "main"}
            if any(f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling.startswith("operator") or f.kind == K.CXX_METHOD and f.is_virtual_method() or h in to[h] and not vec for h, f in others.items()): continue
            if any(x.kind in (K.VAR_DECL, K.PARM_DECL) and x.spelling == v.spelling and x.hash != v.hash and at(x) is not None and at(x).canonical.hash in need for x, _ in _walk(tu.cursor)): continue
            calls = [x for x, _ in _walk(tu.cursor) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in others and _mine(x, path)]
            names = sum(1 for x, _ in _walk(tu.cursor) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.canonical.hash in others)
            if names != len(calls) or any(at(x) is None or at(x).canonical.hash not in need for x in calls): continue
            t = re.sub(r"^\s*(static|inline)\s+", "", d_); o = _body(main).extent.start.offset + 1; T_ = "std::string" if not vec else "std::vector<" + ("std::string" if e_.kind == TK.RECORD else e_.spelling) + ">"
            edits = [(up_.extent.start.offset if inside else v.extent.start.offset, _semi(src, up_.extent.end.offset if inside else _decl(src, v)[0]), ""), (o, o, f"\n    {t};")]; ok = True
            for c, _ in _walk(tu.cursor):
                if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path) and c.canonical.hash in others:
                    q = next((k for k in c.get_tokens() if k.spelling == "(" and k.extent.start.offset >= c.location.offset), None)
                    if q is None: ok = False; break
                    e = q.extent.end.offset; none = re.match(rb"\s*void\s*\)", src[e:e + 40])
                    edits.append((e, e + (len(none[0]) - 1 if none else 0), f"{T_}& {v.spelling}" + (", " if list(c.get_arguments()) else "")))
            for x in calls:
                a = [y for y in x.get_arguments() if y.extent.end.offset > y.extent.start.offset]
                e = a[0].extent.start.offset if a else x.extent.end.offset - 1
                edits.append((e, e, v.spelling + (", " if a else "")))
            if not ok: continue
            was = src; _apply(path, src, edits)
            if _parse(path, flags)[1]: path.write_bytes(was); continue
            hit = v; break
        if hit is None: return n
        n += 1
    return n


@_again
def struct_tables(tu, src, path):
    """`const Date dates[] = {{1800, 1}, ...};`, only read by place, is a vector of the same elements; one outside the functions stands in each that reads it."""
    fns = _fns(tu, path) + _member_fns(tu, path)
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or v.type.get_canonical().kind not in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY): continue
        inside = p.kind == K.DECL_STMT and len(_kids(p)) == 1; E = v.type.get_canonical().element_type
        if not inside and p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE) or E.get_canonical().kind != TK.RECORD: continue
        d = E.get_canonical().get_declaration()
        if not _mine(d, path) or not d.spelling or d.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
        t = src[v.extent.start.offset:v.extent.end.offset].decode(errors="replace"); m = re.fullmatch(r"((?:static|const|constexpr)\s+)*(?:struct\s+)?([\w:]+)\s+" + v.spelling + r"\s*\[[^\]]*\]\s*=?\s*(\{.*\})\s*", t, re.S)
        if not m or "." in re.sub(r'"(?:[^"\\]|\\.)*"|\d+\.\d*|\.\d+', "", m[3]) and re.search(r"\{\s*\.\w", m[3]): continue
        const = re.match(r"(?:static\s+)?(?:const|constexpr)\b", t) is not None
        if not const and (not inside or "static" in t.split("=")[0]): continue
        up = {x.hash: q for x, q in _walk(tu.cursor) if q is not None}; ok, users = True, []
        for x, _ in _walk(tu.cursor):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.canonical.hash != v.canonical.hash: continue
            y, q = x, up.get(x.hash)
            while q is not None and q.kind == K.UNEXPOSED_EXPR: y, q = q, up.get(q.hash)
            if q is None or q.kind not in (K.ARRAY_SUBSCRIPT_EXPR, K.CXX_FOR_RANGE_STMT) and not (q.kind in (K.VAR_DECL, K.DECL_STMT) and "__range" in (q.spelling or "") ): ok = False; break
            f = next((f for f in fns if f.extent.start.offset <= x.extent.start.offset < f.extent.end.offset), None)
            if f is None: ok = False; break
            if not inside or "static" in _txt(src, p).split("=")[0]:                      # V105: the table ends with the function now: no place in it may leave
                r = up.get(q.hash)
                while r is not None and r.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.MEMBER_REF_EXPR, K.CONDITIONAL_OPERATOR): r = up.get(r.hash)
                if f.result_type.get_canonical().kind in (TK.LVALUEREFERENCE, TK.POINTER) or r is not None and r.kind == K.UNARY_OPERATOR and _txt(src, r).startswith("&"): ok = False; break
            if all(g.hash != f.hash for g in users): users.append(f)
        if not ok or not users or len(users) > 4: continue
        new = f"std::vector<{m[2]}> {v.spelling} = {m[3]};"; inc = [(0, 0, "#include <vector>\n")] if b"#include <vector>" not in src else []
        if inside: return [(p.extent.start.offset, _semi(src, p.extent.end.offset), new)] + inc
        if any(x.kind == K.DECL_REF_EXPR for x, _ in _walk(v)): continue
        return [(v.extent.start.offset, _semi(src, v.extent.end.offset), "")] + [(_body(f).extent.start.offset + 1,) * 2 + (f"\n    {new}",) for f in users] + inc


@_again
def array_ranges(tu, src, path):
    """`for (const T& x : a)` over an array of a known length counts."""
    from array_rewrites import fresh
    for w, _ in _walk(tu.cursor):
        if w.kind != K.CXX_FOR_RANGE_STMT or not _mine(w, path): continue
        ks = _kids(w); v = next((k for k in ks if k.kind == K.VAR_DECL), None); e = next((k for k in ks[:-1] if k.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and k.type.get_canonical().kind == TK.CONSTANTARRAY), None)
        if v is None or e is None: continue
        t = v.type
        if t.kind == TK.LVALUEREFERENCE:
            if not t.get_pointee().is_const_qualified(): continue
        E = e.type.get_canonical().element_type
        if E.get_canonical().kind not in NUMBERS + (TK.RECORD,) or E.get_canonical().kind == TK.RECORD and E.get_canonical().spelling.replace("const ", "").startswith("std::"): continue
        T = re.sub(r"^const\s+", "", E.spelling); i = fresh(src, "i"); b = ks[-1]; ind = _indent_at(src, w.extent.start.offset)
        head = f"for (int {i} = 0; {i} < {e.type.get_canonical().element_count}; {i}++) {{\n{ind}    {T} {v.spelling} = {_txt(src, e)}[{i}];"
        if b.kind == K.COMPOUND_STMT: return [(w.extent.start.offset, b.extent.start.offset + 1, head)]
        z = _semi(src, b.extent.end.offset); return [(w.extent.start.offset, b.extent.start.offset, head + f"\n{ind}    "), (z, z, f"\n{ind}}}")]


@_again
def choice_places(tu, src, path):
    """`(c ? a : b)[i]` of two arrays is `(c ? a[i] : b[i])`."""
    for x, _ in _walk(tu.cursor):
        if x.kind != K.ARRAY_SUBSCRIPT_EXPR or not _mine(x, path): continue
        a, i = _kids(x); c = a
        while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(c)) == 1: c = _kids(c)[0]
        if c.kind != K.CONDITIONAL_OPERATOR: continue
        q, l, r = _kids(c); t = _txt(src, i)
        return [(x.extent.start.offset, x.extent.end.offset, f"({_txt(src, q)} ? {_txt(src, l)}[{t}] : {_txt(src, r)}[{t}])")]


@_again
def best_elements(tu, src, path):
    """`*std::max_element(v.begin(), v.end(), less)`, with a comparison of the program's own or of texts, is found by a loop before the statement."""
    from array_rewrites import fresh
    from certify_rewrites import _conditional_part, _has_block
    for s in (s for b, _ in _walk(tu.cursor) if b.kind == K.COMPOUND_STMT and _mine(b, path) for s in _kids(b)):
        if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT): continue
        scan = _kids(s)[0] if s.kind == K.IF_STMT else s
        if _has_block(scan): continue
        up = {x.hash: p for x, p in _walk(scan)}
        for c, _ in _walk(scan):
            if c.kind != K.CALL_EXPR or c.spelling not in ("max_element", "min_element") or c.referenced is None or _mine(c.referenced, path) or _conditional_part(c, scan, up): continue
            a = list(c.get_arguments()); m = [re.fullmatch(r"([\w.]+)\.c?(begin|end)\(\)", re.sub(r"\s+", "", _txt(src, x))) for x in a[:2]]
            if len(a) not in (2, 3) or not all(m) or m[0][1] != m[1][1] or (m[0][2], m[1][2]) != ("begin", "end"): continue
            q = up.get(c.hash)
            while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q = up.get(q.hash)
            if q is None or not re.match(r"\*\s*(std\s*::\s*)?" + c.spelling, _txt(src, q)): continue
            if len(a) == 3:
                f = _strip(a[2])
                while f.kind == K.UNEXPOSED_EXPR and len(_kids(f)) == 1: f = _strip(_kids(f)[0])
                if f.kind != K.DECL_REF_EXPR or f.referenced is None or f.referenced.kind != K.FUNCTION_DECL or not _mine(f.referenced, path): continue
                less = lambda x, y: f"{f.spelling}({x}, {y})"
            else:
                T = q.type.get_canonical()
                if _class(T) != "basic_string": continue
                less = lambda x, y: f"{x} < {y}"
            v = m[0][1]; b, i = fresh(src, "b"), fresh(src, "i"); o = s.extent.start.offset; ind = _indent_at(src, o)
            test = less(f"{v}[{b}]", f"{v}[{i}]") if c.spelling == "max_element" else less(f"{v}[{i}]", f"{v}[{b}]")
            pre = f"int {b} = 0;\n{ind}for (int {i} = 1; {i} < static_cast<int>({v}.size()); {i}++) {{\n{ind}    if ({test}) {{ {b} = {i}; }}\n{ind}}}\n{ind}"
            return [(o, o, pre), (q.extent.start.offset, q.extent.end.offset, f"{v}[{b}]")]


@_again
def plain_tables(tu, src, path):
    """A `static const int t[] = {...}` in a function, of numbers or of plain structs, is an ordinary array: nothing changes it."""
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or v.type.get_canonical().kind != TK.CONSTANTARRAY: continue
        t = v.type.get_canonical(); e = t.element_type
        while e.get_canonical().kind == TK.CONSTANTARRAY: e = e.get_canonical().element_type
        E = e.get_canonical()
        if E.kind not in NUMBERS + (TK.RECORD,) or E.spelling.replace("const ", "").startswith("std::") or t.element_count > 256: continue
        h = src[v.extent.start.offset:v.location.offset].decode(); n = re.sub(r"\b(static|constexpr|const)\b\s*", "", h)
        a = p.extent.start.offset
        if re.search(r"\bconst(expr)?\b", h): return [(a, v.location.offset, re.sub(r"\b(static|constexpr|const)\b\s*", "", src[a:v.location.offset].decode()))]


@_again
def lent_letters(tu, src, path):
    """`move(s[i], n)`, where move takes a `char&`: the element goes in and out of a variable. Not where the call can reach the text or the vector in another way."""
    from array_rewrites import fresh
    fns = _fns(tu, path) + _member_fns(tu, path)
    for f in fns:
        for b, _ in _walk(f):
            if b.kind != K.COMPOUND_STMT: continue
            for s in _kids(b):
                c = _strip(s)
                while c.kind == K.UNEXPOSED_EXPR and len(_kids(c)) == 1: c = _strip(_kids(c)[0])
                if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.kind != K.FUNCTION_DECL or not _mine(c.referenced, path): continue
                for a, q in zip(c.get_arguments(), c.referenced.get_arguments()):
                    if q.type.kind != TK.LVALUEREFERENCE or q.type.get_pointee().is_const_qualified() or q.type.get_pointee().get_canonical().kind not in NUMBERS: continue
                    e = _strip(a)
                    if not (e.kind == K.CALL_EXPR and e.spelling == "operator[]" or e.kind == K.ARRAY_SUBSCRIPT_EXPR) or not re.fullmatch(r"\w+\s*\[[^\[\]()]*\]", _txt(src, e)) or re.search(r"\+\+|--", _txt(src, e)): continue
                    v = _strip(_kids(e)[0])
                    if v.kind != K.DECL_REF_EXPR or v.referenced is None or v.referenced.semantic_parent.kind == K.TRANSLATION_UNIT: continue
                    if sum(1 for x, _ in _walk(c) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.referenced.hash) != 1: continue
                    ix = [x.referenced.hash for x, _ in _walk(_kids(e)[-1]) if x.kind == K.DECL_REF_EXPR and x.referenced is not None]
                    if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in ix for o in c.get_arguments() if o.hash != a.hash for x, _ in _walk(o)): continue
                    T = q.type.get_pointee().get_canonical().spelling; t = fresh(src, "g"); o = s.extent.start.offset; ind = _indent_at(src, o); z = _semi(src, s.extent.end.offset)
                    return [(o, o, f"{T} {t} = {_txt(src, e)};\n{ind}"), (a.extent.start.offset, a.extent.end.offset, t), (z, z, f"\n{ind}{_txt(src, e)} = {t};")]


@_again
def paren_lists(tu, src, path):
    """C++20's `Point(1, 2)` of a struct without constructors is `Point{1, 2}`; `std::vector<int> v({1, 2})` is `std::vector<int> v = {1, 2}`."""
    for c, p in _walk(tu.cursor):
        if not _mine(c, path): continue
        if c.kind == K.CXX_FUNCTIONAL_CAST_EXPR:                                           # V104: with texts in it, clang puts a node in between
            x = next((k for k in _kids(c) if k.kind.is_expression()), None)
            while x is not None and x.kind == K.UNEXPOSED_EXPR and len(_kids(x)) == 1: x = _kids(x)[0]
            if x is not None and x.kind == K.CXX_PAREN_LIST_INIT_EXPR: c, p = x, c
        if c.kind == K.CXX_PAREN_LIST_INIT_EXPR:
            t = _txt(src, c); m = re.fullmatch(r"([\w:]+)\s*\((.*)\)", t, re.S); T = c.type.get_canonical().spelling.replace("const ", "")
            fs = [f.type.get_canonical() for f in c.type.get_canonical().get_fields()]; ks = _kids(c)
            if len(fs) != len(ks): ks = [None] * len(fs)
            def item(x, f): return f"static_cast<{f.spelling}>({x})" if f.kind in NUMBERS + (TK.FLOAT,) and (not re.fullmatch(r"\s*(-?\d+|true|false|-?\d+\.\d+)\s*", x) or f.kind in (TK.UINT, TK.ULONG, TK.ULONGLONG, TK.UCHAR, TK.USHORT) and "-" in x or "." in x and f.kind not in (TK.DOUBLE, TK.FLOAT)) else x
            from certify_rewrites import _split_top
            if not m and p is not None and p.kind == K.CXX_FUNCTIONAL_CAST_EXPR and (m := re.fullmatch(r"([\w:]+)\s*\((.*)\)", _txt(src, p), re.S)): c = p
            if m:
                a = _split_top(m[2]); return [(c.extent.start.offset, c.extent.end.offset, f"{m[1]}{{{', '.join(item(x.strip(), f) for x, f in zip(a, fs))}}}")]
            if p is not None and p.kind == K.VAR_DECL:
                m = re.fullmatch(r"(.*\b" + p.spelling + r")\s*\((.*)\)\s*", _decl(src, p)[1], re.S)
                if m: a = _split_top(m[2]); return [(p.extent.start.offset, _decl(src, p)[0], f"{m[1]}{{{', '.join(item(x.strip(), f) for x, f in zip(a, fs))}}}")]
        if c.kind == K.VAR_DECL and c.type.get_canonical().spelling.startswith("std::vector<std::vector<"):         # `rows{n, std::vector<int>(m, 0)}`
            m = re.fullmatch(r"(.*\b" + c.spelling + r")\s*\{\s*([^{}]*?,\s*(?:std\s*::\s*)?vector\s*<[^<>]*>\s*\([^{}]*\))\s*\}", _txt(src, c), re.S)
            if m and not re.match(r"\s*(std\s*::\s*)?vector\b", m[2]): return [(c.extent.start.offset, c.extent.end.offset, f"{m[1]}({m[2]})")]
        if c.kind == K.VAR_DECL and _class(c.type) == "vector":
            m = re.fullmatch(r"(.*\b" + c.spelling + r")\s*\(\s*(\{.*\})\s*\)\s*", _decl(src, c)[1], re.S)
            if m: return [(c.extent.start.offset, _decl(src, c)[0], f"{m[1]} = {m[2]}")]


@_again
def std_names(tu, src, path):
    """`all_of(v.begin(), ...)`, found through its arguments, is `std::all_of(...)`."""
    out = []
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.kind not in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE) or not _mine(c, path) or _mine(c.referenced, path) or c.spelling.startswith("operator"): continue
        p = c.referenced.semantic_parent; o = c.extent.start.offset
        while p is not None and p.kind == K.NAMESPACE and p.spelling.startswith("_"): p = p.semantic_parent
        if p is None or p.kind != K.NAMESPACE or p.spelling != "std" or not re.match(re.escape(c.spelling).encode() + rb"\s*[(<]", src[o:]): continue
        out.append((o, o, "std::"))
    return out


@_again
def range_puts(tu, src, path):
    """`v.assign(w.begin(), w.end())` is `v = w` where the types are the same; `v.insert(v.end(), w.begin(), w.end())` puts them in one by one."""
    from array_rewrites import fresh
    for s in _stmts(tu, path):
        c = _strip(s)
        while c.kind == K.UNEXPOSED_EXPR and len(_kids(c)) == 1: c = _strip(_kids(c)[0])
        if c.kind != K.CALL_EXPR or c.spelling not in ("assign", "insert") or not _kids(c) or _kids(c)[0].kind != K.MEMBER_REF_EXPR or not _kids(_kids(c)[0]): continue
        v = _strip(_kids(_kids(c)[0])[0]); a = [re.sub(r"\s+", "", _txt(src, x)) for x in c.get_arguments() if x.extent.end.offset > x.extent.start.offset]; V = _txt(src, v)
        if _class(v.type) != "vector" or len(a) != (2 if c.spelling == "assign" else 3): continue
        if c.spelling == "insert" and a[0] not in (f"{V}.end()", f"{V}.cend()"): continue
        m = [re.fullmatch(r"([\w.]+)\.c?(begin|end)\(\)", x) for x in a[-2:]]
        if not all(m) or m[0][1] != m[1][1] or m[0][1] == V or (m[0][2], m[1][2]) != ("begin", "end"): continue
        w = next((x for x, _ in _walk(list(c.get_arguments())[-1]) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _class(x.type)), None)
        if w is None: continue
        o, z = s.extent.start.offset, _semi(src, s.extent.end.offset); same = w.type.get_canonical().spelling.replace("const ", "") == v.type.get_canonical().spelling.replace("const ", "")
        if c.spelling == "assign" and same: return [(o, z, f"{V} = {m[0][1]};")]
        if _class(w.type) not in ("vector", "set", "list", "deque"): continue
        T = w.type.get_canonical().get_template_argument_type(0).get_canonical()
        if T.kind not in NUMBERS + (TK.FLOAT,) and _class(T) != "basic_string": continue
        n = "std::string" if T.kind == TK.RECORD else T.spelling; x = fresh(src, "e"); ind = _indent_at(src, o)
        clear = f"{V}.clear();\n{ind}" if c.spelling == "assign" else ""
        return [(o, z, f"{clear}for ({'const ' + n + '&' if T.kind == TK.RECORD else n} {x} : {m[0][1]}) {{ {V}.push_back({x}); }}")]


UNIQUE = """// std::unique and the erase after it: of equal neighbours the first stays
static void topstack_unique_{N}({V}& v) {{
    int n = static_cast<int>(v.size());
    int k = 0;
    int i = 0;
    while (i < n) {{
        bool put = true;
        if (k > 0) {{ if (v[k - 1] == v[i]) {{ put = false; }} }}
        if (put) {{ {T} x = v[i]; v[k] = x; k = k + 1; }}
        i = i + 1;
    }}
    while (static_cast<int>(v.size()) > k) {{ v.pop_back(); }}
}}
"""


@_again
def uniques(tu, src, path):
    """`v.erase(std::unique(v.begin(), v.end()), v.end());`, also in two steps."""
    it = r"([\w.]+)\.c?{}\(\)"
    st = list(_stmts(tu, path))
    for i, s in enumerate(st):
        t = re.sub(r"\s+", "", _txt(src, s)); q = None; a, z = s.extent.start.offset, _semi(src, s.extent.end.offset)
        m = re.fullmatch(it.format("erase").replace(r"\.c?erase\(\)", "") + r"\.erase\((?:std::)?unique\(\1\.begin\(\),\1\.end\(\)\),\1\.end\(\)\);?", t)
        if not m and s.kind == K.DECL_STMT and i + 1 < len(st):
            d = re.fullmatch(r"(?:auto|[\w:<>]+?iterator)(\w+)=(?:std::)?unique\(([\w.]+)\.begin\(\),\2\.end\(\)\);?", t)
            if d:
                n = st[i + 1]; m = re.fullmatch(rf"({re.escape(d[2])})\.erase\({d[1]},{re.escape(d[2])}\.end\(\)\);?", re.sub(r"\s+", "", _txt(src, n)))
                name = _kids(s)[0]
                if m and sum(1 for x, _ in _walk(tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == name.hash) == 1: z = _semi(src, n.extent.end.offset)
                else: m = None
        if not m and s.kind == K.DECL_STMT and i + 1 < len(st) and len(_kids(s)) == 1:                 # V105: with a test of its own: one statement, which stretches.py writes out
            name = _kids(s)[0]; d = re.fullmatch(r"(?:auto|[\w:<>]+?iterator)\s*(\w+)\s*=\s*((?:std\s*::\s*)?unique\s*\(\s*([\w.]+?)\s*\.\s*begin.*\))\s*;?", _txt(src, s).strip(), re.S); n = st[i + 1]
            if d and re.fullmatch(rf"{re.escape(d[3])}\.erase\({d[1]},{re.escape(d[3])}\.end\(\)\);?", re.sub(r"\s+", "", _txt(src, n))) and sum(1 for x, _ in _walk(tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == name.hash) == 1:
                return [(a, _semi(src, n.extent.end.offset), f"{d[3]}.erase({d[2]}, {d[3]}.end());")]
        if not m: continue
        v = next((x for x, _ in _walk(s) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _class(x.type) in ("vector", "basic_string") and _txt(src, x) == m[1]), None)
        if v is None: continue
        if _class(v.type) == "basic_string": N, V, T = "text", "std::string", "char"
        else:
            e = v.type.get_canonical().get_template_argument_type(0).get_canonical()
            if e.kind not in NUMBERS and _class(e) != "basic_string": continue
            T = "std::string" if e.kind == TK.RECORD else e.spelling; N = re.sub(r"\W+", "_", T); V = f"std::vector<{T}>"
        es = [(a, z, f"topstack_unique_{N}({m[1]});")]
        if f"topstack_unique_{N}({V}&".encode() not in src: o = _before_functions(tu, path); es.append((o, o, UNIQUE.format(N=N, V=V, T=T)))
        return es


@_again
def padded_texts(tu, src, path):
    """`std::cout << std::setw(8) << name`, a text, prints the text with its spaces. Not where the program sets another fill."""
    from everyday import PADDED
    if re.search(rb"\b(setfill|internal|setf|flags|fill)\s*\(?", re.sub(rb"//[^\n]*", b"", src)) and re.search(rb"\bsetfill\b|\binternal\b|\.setf\(|\.fill\(", src): return None
    if re.search(rb"iosflags|\bflags\s*\(|\bios(?:_base)?\s*::\s*(?:left|right|internal|adjustfield)|\b(?:left|right|internal)\s*\(\s*(?:std\s*::\s*)?c(?:out|err)\b", src): return None      # V100: the side is set some other way
    left_any = re.search(rb"std::left\b|<<\s*left\b", src) is not None
    for s in _stmts(tu, path):
        c = _strip(s)
        while c.kind == K.UNEXPOSED_EXPR and len(_kids(c)) == 1: c = _strip(_kids(c)[0])
        if c.kind != K.CALL_EXPR or c.spelling != "operator<<": continue
        ops, x = [], c
        while _strip(x).kind == K.CALL_EXPR and _strip(x).spelling == "operator<<" and len(list(_strip(x).get_arguments())) == 2: a = list(_strip(x).get_arguments()); ops.insert(0, a[1]); x = a[0]
        side = None
        for i, o in enumerate(ops):
            t = _txt(src, o).strip()
            if re.fullmatch(r"(std::)?left", t): side = "left"
            if re.fullmatch(r"(std::)?right", t): side = "right"
            w = re.fullmatch(r"(?:std\s*::\s*)?setw\s*\((.*)\)", t, re.S)
            if not w or i + 1 >= len(ops): continue
            y = _strip(ops[i + 1])
            while y.kind == K.UNEXPOSED_EXPR and len(_kids(y)) == 1: y = _strip(_kids(y)[0])
            lit = y.kind == K.STRING_LITERAL and re.fullmatch(r'"[^"\\]*"', _txt(src, y)); text = _class(y.type) == "basic_string"
            if not lit and not text or left_any and side is None: continue
            a0, z0 = o.extent.start.offset, ops[i + 1].extent.end.offset; how = side or "right"
            if lit and re.fullmatch(r"\d+", w[1].strip()):
                b = _txt(src, y)[1:-1]; b = b.ljust(int(w[1])) if how == "left" else b.rjust(int(w[1])); return [(a0, z0, f'"{b}"')]
            z = f"std::string({_txt(src, y)})" if lit else _txt(src, ops[i + 1]); f = "topstack_padded" if how == "right" else "topstack_padded_left"
            e = [(a0, z0, f"{f}({z}, {w[1]})")]
            if f"static std::string {f}(".encode() not in src:
                q = _before_functions(tu, path); e.append((q, q, PADDED if how == "right" else PADDED.replace("in front of a text", "after a text on the left").replace("topstack_padded(", "topstack_padded_left(").replace("    std::string t;\n", "    std::string t = s;\n").replace("    t += s;\n", "")))
            if b"#include <string>" not in src: e.append((0, 0, "#include <string>\n"))
            return e


LESS = """// the order of two vectors: the first element that differs decides, else the shorter one is less
static bool topstack_before_{N}(const std::vector<{T}>& a, const std::vector<{T}>& b) {{
    int n = static_cast<int>(a.size());
    int m = static_cast<int>(b.size());
    int i = 0;
    while (i < n && i < m) {{
        if (a[i] < b[i]) {{ return true; }}
        if (b[i] < a[i]) {{ return false; }}
        i = i + 1;
    }}
    return n < m;
}}
"""


@_again
def vector_orders(tu, src, path):
    """`a < b` of two vectors of numbers or texts."""
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("operator<", "operator>", "operator<=>") or not _mine(c, path) or len(list(c.get_arguments())) != 2: continue
        a, b = c.get_arguments()
        if _class(a.type) != "vector" or _class(b.type) != "vector": continue
        op = src[a.extent.end.offset:b.extent.start.offset].decode().strip()
        if op not in ("<", ">", "<=", ">="): continue
        e = a.type.get_canonical(); e = (e.get_pointee() if e.kind == TK.LVALUEREFERENCE else e).get_template_argument_type(0).get_canonical()
        if e.kind not in NUMBERS and _class(e) != "basic_string": continue
        T = "std::string" if e.kind == TK.RECORD else e.spelling; N = re.sub(r"\W+", "_", T); A, B = _txt(src, a), _txt(src, b)
        t = {"<": f"topstack_before_{N}({A}, {B})", ">": f"topstack_before_{N}({B}, {A})", "<=": f"!topstack_before_{N}({B}, {A})", ">=": f"!topstack_before_{N}({A}, {B})"}[op]
        es = [(a.extent.start.offset, b.extent.end.offset, t)]
        if f"topstack_before_{N}(const".encode() not in src: o = _before_functions(tu, path); es.append((o, o, LESS.format(N=N, T=T)))
        return es


@_again
def number_params(tu, src, path):
    """`const int& n` is `int n`: nothing the function can reach changes what the caller gave."""
    fns = [f for f in _fns(tu, path) + _member_fns(tu, path) if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and not f.spelling.startswith("operator") and not (f.kind == K.CXX_METHOD and f.is_virtual_method())]
    calls = {}
    for x, _ in _walk(tu.cursor):
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD): calls.setdefault(x.referenced.canonical.hash, []).append(x)
    names = {}
    for x, _ in _walk(tu.cursor):
        if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(x, path): names[x.referenced.canonical.hash] = names.get(x.referenced.canonical.hash, 0) + 1
    for f in fns:
        cs = calls.get(f.canonical.hash, []); ps = list(f.get_arguments())
        if names.get(f.canonical.hash, 0) > len(cs): continue
        for k, q in enumerate(ps):
            if q.type.kind != TK.LVALUEREFERENCE or not q.type.get_pointee().is_const_qualified() or q.type.get_pointee().get_canonical().kind not in NUMBERS + (TK.FLOAT,): continue
            T = q.type.get_pointee().get_canonical().kind
            if any(o.hash != q.hash and o.type.kind in (TK.LVALUEREFERENCE, TK.POINTER) and not o.type.get_pointee().is_const_qualified() and o.type.get_pointee().get_canonical().kind == T for o in ps): continue
            import aliases, array_rewrites
            u, memo = array_rewrites.Unit(path, None, tu), {}
            bad = any(aliases.meanwhile(u, c, k, f, memo) for c in cs)                       # V104
            for c in cs:
                a = list(c.get_arguments())
                if len(a) <= k: bad = True; break
                e = _strip(a[k])
                if e.kind in (K.MEMBER_REF_EXPR, K.ARRAY_SUBSCRIPT_EXPR) or e.kind == K.CALL_EXPR and e.spelling == "operator[]" and any(o.type.kind == TK.LVALUEREFERENCE and not o.type.get_pointee().is_const_qualified() for o in ps) or e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.kind == K.VAR_DECL and e.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE): bad = True; break
            if bad or any(x.kind == K.UNARY_OPERATOR and _txt(src, x).startswith("&") and _strip(_kids(x)[0]).kind == K.DECL_REF_EXPR and _strip(_kids(x)[0]).referenced is not None and _strip(_kids(x)[0]).referenced.hash == q.hash for x, _ in _walk(_body(f))): continue
            es = []
            for d, _ in _walk(tu.cursor):
                if d.kind == f.kind and _mine(d, path) and d.canonical.hash == f.canonical.hash:
                    p = list(d.get_arguments())[k]; t = _txt(src, p); n = re.sub(r"\bconst\b\s*", "", t, count=1).replace("&", " ", 1); es.append((p.extent.start.offset, p.extent.end.offset, re.sub(r"\s+", " ", n).strip()))
            return es


@_again
def named_lists(tu, src, path):
    """`auto xs = {1, 2, 3};` is a vector of them; `auto names = {"a", "b"};` a vector of texts."""
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or not re.match(r"(const )?std::initializer_list<", v.type.get_canonical().spelling): continue
        m = re.fullmatch(r"(?:const\s+)?(?:auto|std::initializer_list<[^{}]*>)\s*&?\s*" + v.spelling + r"\s*=?\s*(\{.*\})\s*", _txt(src, v), re.S)
        if not m: continue
        e = v.type.get_canonical(); e = e.get_template_argument_type(0).get_canonical()
        T = "std::string" if e.kind == TK.POINTER and e.get_pointee().get_canonical().kind == TK.CHAR_S or _class(e) == "basic_string" else e.spelling.replace("const ", "") if e.kind in NUMBERS + (TK.FLOAT,) else e.get_declaration().spelling if e.kind in (TK.RECORD, TK.ENUM) and _mine(e.get_declaration(), path) else None
        if T: return [(v.extent.start.offset, v.extent.end.offset, f"const std::vector<{T}> {v.spelling} = {m[1]}")] + [(0, 0, f"#include <{h}>\n") for h in ("vector", "string") if f"#include <{h}>".encode() not in src]


@_again
def listed_loops(tu, src, path):
    """`for (int x : {1, 2, 3})` goes over a vector with a name."""
    from array_rewrites import fresh
    for w, _ in _walk(tu.cursor):
        if w.kind != K.CXX_FOR_RANGE_STMT or not _mine(w, path): continue
        t = src[w.extent.start.offset:_kids(w)[-1].extent.start.offset].decode(); m = re.fullmatch(r"for\s*\((.*?[\w\]&])\s*:\s*(\{.*\})\s*\)\s*", t, re.S)
        if not m or ";" in t: continue
        n = fresh(src, "xs"); a = w.extent.start.offset
        up = next((p for x, p in _walk(tu.cursor) if x.hash == w.hash), None)
        if up is None or up.kind != K.COMPOUND_STMT: continue
        return [(a, a, f"auto {n} = {m[2]};\n{_indent_at(src, a)}"), (a + m.start(2), a + m.end(2), n)]


@_again
def made_texts(tu, src, path):
    """`std::string t(f(s));` is `std::string t = f(s);`."""
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or v.type.kind == TK.LVALUEREFERENCE or _class(v.type) != "basic_string": continue
        m = re.fullmatch(r"(.*?\b" + v.spelling + r")\s*\((.*)\)\s*", _decl(src, v)[1], re.S); c = next((k for k in _kids(v) if k.kind in (K.CALL_EXPR, K.UNEXPOSED_EXPR, K.DECL_REF_EXPR)), None)
        if not m or c is None or "=" in m[1]: continue
        from certify_rewrites import _split_top
        if len(_split_top(m[2])) != 1: continue
        e = next((x for x, _ in _walk(c) if _txt(src, x) == m[2] and x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR)), None)
        if e is not None and _class(e.type) == "basic_string": return [(v.extent.start.offset, _decl(src, v)[0], f"{m[1]} = {m[2]}")]


MATH = ("sqrt", "pow", "floor", "ceil", "round", "trunc", "log", "log2", "log10", "exp", "cbrt", "abs", "fabs", "sin", "cos", "tan", "atan2", "atan", "hypot", "lround", "gcd", "lcm")


@_again
def math_steps(tu, src, path):
    """`int k = static_cast<int>(std::sqrt(x));` declares k first: a library's result is ordinary code to the verifier. `a / std::gcd(b, c)` gives the gcd a name."""
    from array_rewrites import fresh
    from certify_rewrites import _conditional_part, _has_block
    lib = lambda x: x.kind == K.CALL_EXPR and x.spelling in MATH and x.referenced is not None and not _mine(x.referenced, path)
    for s in _stmts(tu, path):
        if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT) or _has_block(_kids(s)[0] if s.kind == K.IF_STMT else s): continue
        o = s.extent.start.offset; ind = _indent_at(src, o)
        if s.kind == K.DECL_STMT and len(_kids(s)) == 1 and _kids(s)[0].kind == K.VAR_DECL:
            v = _kids(s)[0]
            if v.type.get_canonical().kind in NUMBERS and v.type.get_canonical().kind != TK.DOUBLE and v.storage_class != cl.StorageClass.STATIC and any(lib(x) for x, _ in _walk(v)):
                m = re.fullmatch(r"(?:const\s+)?([\w:\s]+?)\s+" + v.spelling + r"\s*=\s*(.*)", _txt(src, v), re.S)
                if m and m[1] != "auto" and "constexpr" not in m[1]: return [(o, _semi(src, s.extent.end.offset), f"{m[1]} {v.spelling} = 0;\n{ind}{v.spelling} = {m[2]};")]
        scan = _kids(s)[0] if s.kind == K.IF_STMT else s; up = {x.hash: p for x, p in _walk(scan)}
        for c, _ in _walk(scan):                                                            # a cast of one to a whole number, inside something else
            if c.kind not in (K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) or c.type.get_canonical().kind not in NUMBERS or c.type.get_canonical().kind in (TK.DOUBLE, TK.BOOL) or _conditional_part(c, scan, up): continue
            if not any(lib(x) for x, _ in _walk(c)) or any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) for x, _ in _walk(c)): continue
            t = re.sub(r"\s+", "", _txt(src, s)).rstrip(";"); x = re.sub(r"\s+", "", _txt(src, c))
            if re.fullmatch(r"[\w:]*=?[\w.]+=" + re.escape(x), t) or re.search(r"\+\+|--", _txt(src, scan)): continue
            v = fresh(src, "w"); T = c.type.get_canonical().spelling
            return [(o, o, f"{T} {v} = 0;\n{ind}{v} = {_txt(src, c)};\n{ind}"), (c.extent.start.offset, c.extent.end.offset, v)]
        for c, _ in _walk(scan):
            if not lib(c) or c.spelling not in ("gcd", "lcm") or _conditional_part(c, scan, up): continue
            t = re.sub(r"\s+", "", _txt(src, s)); T = c.type.get_canonical().spelling; x = re.sub(r"\s+", "", _txt(src, c))
            if re.fullmatch(r"[\w:]*=?[\w.]+=" + re.escape(x) + ";?", t) or s.kind == K.DECL_STMT and t.rstrip(";").endswith("=" + x): continue
            if any(y.kind == K.CALL_EXPR and y.referenced is not None and _mine(y.referenced, path) or re.search(r"\+\+|--", _txt(src, y)) for y, _ in _walk(scan)): continue
            v = fresh(src, "d"); return [(o, o, f"{T} {v} = 0;\n{ind}{v} = {_txt(src, c)};\n{ind}"), (c.extent.start.offset, c.extent.end.offset, v)]


@_again
def literal_names(tu, src, path):
    """`const char* text = "...";` that is only printed or handed on is the literal itself in those places."""
    for v, p in _walk(tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind not in (K.DECL_STMT, K.TRANSLATION_UNIT, K.NAMESPACE): continue
        t = v.type.get_canonical()
        if not (t.kind == TK.POINTER and t.get_pointee().kind == TK.CHAR_S and t.get_pointee().is_const_qualified()) or p.kind == K.DECL_STMT and len(_kids(p)) != 1: continue
        m = re.search(r"\b" + v.spelling + r"\s*(?:=\s*\{?|\{)\s*((?:\"(?:[^\"\\]|\\.|\\\n)*\"\s*)+)\}?\s*$", _txt(src, v), re.S)
        if not m or b"/*" in src[v.extent.start.offset:v.extent.end.offset]: continue
        up = {x.hash: q for x, q in _walk(tu.cursor) if q is not None}
        rs = [x for x, _ in _walk(tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == v.canonical.hash]; ok = 0 < len(rs) <= 8
        for x in rs:
            y, q = x, up.get(x.hash)
            while q is not None and q.kind == K.UNEXPOSED_EXPR: y, q = q, up.get(q.hash)
            if q is None or q.kind != K.CALL_EXPR or not _mine(q, path): ok = False; break
            if any(a.kind == K.VAR_DECL and a.type.kind == TK.LVALUEREFERENCE for a in (up.get(q.hash),)) : ok = False; break
            if q.referenced is not None:
                for a, z in zip(q.get_arguments(), q.referenced.get_arguments()):
                    if a.extent.start.offset <= x.extent.start.offset < a.extent.end.offset and z.type.kind == TK.LVALUEREFERENCE and z.type.get_pointee().get_canonical().kind == TK.POINTER: ok = False
        if not ok: continue
        a, b = (p.extent.start.offset, _semi(src, p.extent.end.offset)) if p.kind == K.DECL_STMT else (v.extent.start.offset, _semi(src, v.extent.end.offset))
        if p.kind != K.DECL_STMT and sum(1 for c in tu.cursor.get_children() if c.kind == K.VAR_DECL and c.extent.start.offset == v.extent.start.offset) != 1: continue
        l = re.sub(r"\\\n", "", m[1]).strip()
        return [(a, b, "")] + [(x.extent.start.offset, x.extent.end.offset, l) for x in rs]


@_again
def shared_arrays(tu, src, path):
    """A std::array outside the functions is a vector of that length."""
    for v in tu.cursor.get_children():
        if v.kind != K.VAR_DECL or not _mine(v, path) or v.type.is_const_qualified(): continue
        t = v.type.get_canonical()
        if not t.spelling.startswith("std::array<") or t.get_template_argument_type(0).get_canonical().kind not in NUMBERS: continue
        n = re.search(r",\s*(\d+)U?L*>$", t.spelling); m = re.fullmatch(r"(?:static\s+)?std\s*::\s*array\s*<.*>\s*" + v.spelling + r"\s*(=?\s*\{.*\})?\s*", _txt(src, v), re.S)
        if not n or not m or m[1] and not re.fullmatch(r"=?\s*\{\s*\{?\s*\}?\s*\}", m[1]): continue
        T = t.get_template_argument_type(0).get_canonical().spelling
        return [(v.extent.start.offset, v.extent.end.offset, f"std::vector<{T}> {v.spelling}({n[1]})")] + ([(0, 0, "#include <vector>\n")] if b"#include <vector>" not in src else [])


@_again
def text_params(tu, src, path):
    """`void f(const char* s)`, which makes a std::string of s, prints it or asks its length, takes a `const std::string&`."""
    fns = [f for f in _fns(tu, path) + _member_fns(tu, path) if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and f.spelling != "main" and not f.spelling.startswith("operator")]
    isp = lambda t: t.get_canonical().kind == TK.POINTER and t.get_canonical().get_pointee().kind == TK.CHAR_S and t.get_canonical().get_pointee().is_const_qualified()
    todo = {}
    for f in fns:
        for k, q in enumerate(f.get_arguments()):
            if isp(q.type) and q.spelling: todo[q.hash] = (f, k, q)
    if not todo: return None
    edits = {}
    def fits(h):
        f, k, q = todo[h]; es = []; up = {x.hash: p for x, p in _walk(f) if p is not None}
        for x, _ in _walk(_body(f)):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != h: continue
            y, p = x, up.get(x.hash)
            while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): y, p = p, up.get(p.hash)
            if p is None: return None
            if p.kind == K.ARRAY_SUBSCRIPT_EXPR and _kids(p)[0].hash == y.hash: continue
            if p.kind in (K.VAR_DECL, K.CXX_FUNCTIONAL_CAST_EXPR) and _class(p.type) == "basic_string": continue
            if p.kind != K.CALL_EXPR: return None
            if p.spelling == "strlen": es.append((p.extent.start.offset, p.extent.end.offset, f"{q.spelling}.size()")); continue
            if p.spelling in ("basic_string", "operator<<", "operator+", "operator+=", "operator=", "operator==", "append") and p.kind == K.CALL_EXPR: continue
            if p.spelling == "printf": es.append((x.extent.start.offset, x.extent.end.offset, f"{q.spelling}.c_str()")); continue
            c = p.referenced; ok = False
            if c is not None and c.kind in (K.FUNCTION_DECL, K.CXX_METHOD):
                for a, z in zip(p.get_arguments(), c.get_arguments()):
                    if a.extent.start.offset <= x.extent.start.offset < a.extent.end.offset:
                        d = next((h2 for h2, (g, k2, q2) in todo.items() if g.canonical.hash == c.canonical.hash and list(g.get_arguments()).index(q2) == k2 and list(c.get_arguments()).index(z) == k2), None)
                        ok = d is not None or _class(z.type) == "basic_string"
            if not ok: return None
        for x, _ in _walk(tu.cursor):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash and _mine(x, path):
                a = list(x.get_arguments())
                if len(a) <= k: return None
                e = _strip(a[k])
                if e.kind == K.DECL_REF_EXPR and e.type.get_canonical().kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY) and not e.type.get_canonical().element_type.is_const_qualified(): return None   # c_strings has rules for a text in an array
                while e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
                if e.kind in (K.CXX_NULL_PTR_LITERAL_EXPR, K.GNU_NULL_EXPR, K.INTEGER_LITERAL): return None
        for d, _ in _walk(tu.cursor):
            if d.kind == f.kind and _mine(d, path) and d.canonical.hash == f.canonical.hash:
                p = list(d.get_arguments())[k]
                if "=" in _txt(src, p): return None
                es.append((p.extent.start.offset, p.extent.end.offset, f"const std::string& {p.spelling}"))
        return es
    while True:
        bad = [h for h in todo if fits(h) is None]
        if not bad: break
        for h in bad: del todo[h]
    out = [e for h in todo for e in fits(h)]
    return out + ([(0, 0, "#include <string>\n")] if out and b"#include <string>" not in src else [])


@_again
def methods_inside(tu, src, path):
    """A method of a class template written after the class goes into it."""
    from array_rewrites import _after_head, _tparams, Unit
    for c in (x for x, _ in _walk(tu.cursor) if x.kind == K.CLASS_TEMPLATE and x.is_definition() and _mine(x, path)):
        outs = [x for x, _ in _walk(tu.cursor) if x.semantic_parent is not None and x.semantic_parent.hash == c.hash and x.lexical_parent is not None and x.lexical_parent.hash != c.hash
                and x.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and _mine(x, path) and _body(x) is not None]
        if outs:                                                                            # what stands between the class and its first method outside may be used by them: the class moves down to there
            lo = min(x.extent.start.offset for x in outs); a, z = c.extent.start.offset, _semi(src, c.extent.end.offset); mid = re.sub(rb"//[^\n]*|/\*.*?\*/", b"", src[z:lo], flags=re.S)
            if mid.strip() and not re.search(rb"\b" + c.spelling.encode() + rb"\b", mid) and re.search(rb"\(", mid) and mid.count(b"{") == mid.count(b"}"):
                return [(a, z, ""), (lo, lo, src[a:z].decode() + "\n\n")]
        for x in outs:
            d = next((k for k in _kids(c) if k.canonical.hash == x.canonical.hash and k.hash != x.hash and k.kind == x.kind), None)
            if d is None or _body(d) is not None: continue
            u = Unit(path, FLAGS[0]); h = _after_head(u, x); ps = _tparams(c)
            if h is None or not ps: continue
            qs = re.findall(r"(\w+)\s*(?=[,>])", src[x.extent.start.offset:h].decode())
            if len(qs) != len(ps): continue
            b = _body(x); o = b.extent.start.offset
            if x.kind == K.CONSTRUCTOR:                                                     # with its `: a(x), b(y)`
                q = src.find(b")", max([a.extent.end.offset for a in x.get_arguments()] + [x.location.offset])); o = q + 1
            t = src[o:b.extent.end.offset].decode()
            for a, z in zip(qs, ps):
                if a != z: t = re.sub(rf"\b{a}\b", z, t)
            t = re.sub(rf"\b{c.spelling}\s*(<[^<>;(){{}}]*>)?\s*::\s*(?=\w+\s*\()", "", t)
            e = _semi(src, d.extent.end.offset); a0 = x.extent.start.offset
            # its parameters' names are those of the definition
            dt = src[d.extent.start.offset:d.extent.end.offset].decode()
            for p, r_ in zip(d.get_arguments(), x.get_arguments()):
                if p.spelling != r_.spelling and r_.spelling:
                    if p.spelling: dt = re.sub(rf"\b{p.spelling}\b(?=\s*(?:[,)=]|$))", r_.spelling, dt)
                    else: return None
            return [(d.extent.start.offset, e, dt + " " + t.lstrip()), (a0, _semi(src, x.extent.end.offset), "")]


FLAGS = [None]


def template_methods(path, flags):
    FLAGS[0] = flags
    return methods_inside(path, flags)


@_again
def default_members(tu, src, path):
    """`Queue() = default;`, the only constructor, says nothing; so does `~Queue() = default;`."""
    out = []
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.CLASS_DECL, K.STRUCT_DECL, K.CLASS_TEMPLATE) or not c.is_definition() or not _mine(c, path): continue
        ks = [k for k in _kids(c) if k.kind in (K.CONSTRUCTOR, K.DESTRUCTOR)]; cs = [k for k in ks if k.kind == K.CONSTRUCTOR]
        for k in ks:
            t = src[k.extent.start.offset:_semi(src, k.extent.end.offset)]
            if re.search(rb"=\s*default\s*;?$", t) and not list(k.get_arguments()) and (k.kind == K.DESTRUCTOR and b"virtual" not in t or len(cs) == 1 and k.kind == K.CONSTRUCTOR): out.append((k.extent.start.offset, _semi(src, k.extent.end.offset), ""))
    return out


@_again
def popped_values(tu, src, path):
    """`const int& t = top(); s.pop(); return t;`: t is a copy, as what it refers to is gone by then."""
    for b, _ in _walk(tu.cursor):
        if b.kind != K.COMPOUND_STMT or not _mine(b, path): continue
        ks = _kids(b)
        for i, s in enumerate(ks[:-1]):
            if s.kind != K.DECL_STMT or len(_kids(s)) != 1 or _kids(s)[0].kind != K.VAR_DECL: continue
            v = _kids(s)[0]
            if v.type.kind != TK.LVALUEREFERENCE or not v.type.get_pointee().is_const_qualified() or v.type.get_pointee().get_canonical().kind not in NUMBERS and _class(v.type) != "basic_string": continue
            rest = ks[i + 1:]
            if rest[-1].kind != K.RETURN_STMT or any(not re.fullmatch(r"[\w.>-]*\bpop(?:_back|_front)?\(\);?", re.sub(r"\s+", "", _txt(src, x))) for x in rest[:-1]): continue
            t = _txt(src, v); return [(v.extent.start.offset, v.extent.end.offset, re.sub(r"\bconst\s+", "", t, count=1).replace("&", " ", 1))]


@_again
def same_named_templates(tu, src, path):
    """Two function templates of one name get two names, by what each call means."""
    ts = [c for c, p in _walk(tu.cursor) if c.kind == K.FUNCTION_TEMPLATE and _mine(c, path) and _body(c) is not None and p is not None and p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)]
    for n in {t.spelling for t in ts}:
        g = [t for t in ts if t.spelling == n]
        if len(g) != 2 or n.startswith("operator") or any(x.kind == K.OVERLOADED_DECL_REF and x.spelling == n and _mine(x, path) for x, _ in _walk(tu.cursor)): continue
        if any(x.kind in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE) and x.spelling == n and _mine(x, path) and all(x.hash != t.hash for t in g) for x, _ in _walk(tu.cursor)): continue
        new = f"{n}_other"
        if re.search(rb"\b" + new.encode() + rb"\b", src): continue
        t = g[1]; es = [(t.location.offset, t.location.offset + len(n), new)]
        for x, _ in _walk(tu.cursor):
            if x.kind == K.DECL_REF_EXPR and x.spelling == n and _mine(x, path) and x.referenced is not None and x.referenced.location.offset == t.location.offset:
                o = x.location.offset
                if src[o:o + len(n)].decode() != n: return None
                es.append((o, o + len(n), new))
        return es


@_again
def printed_templates(tu, src, path):
    """`template <typename T> ostream& operator<<(ostream& o, const vector<T>& v)` is written once for each T it prints."""
    from array_rewrites import _targs
    for c, p in _walk(tu.cursor):
        if c.kind != K.FUNCTION_TEMPLATE or c.spelling != "operator<<" or not _mine(c, path) or p is None or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): continue
        m = re.match(r"template\s*<\s*(?:typename|class)\s+(\w+)\s*>\s*", _txt(src, c)); got = []
        if not m: continue
        for x, _ in _walk(tu.cursor):
            if x.kind == K.DECL_REF_EXPR and x.spelling == "operator<<" and _mine(x, path) and x.referenced is not None and x.referenced.location.offset == c.location.offset and x.referenced.kind == K.FUNCTION_DECL:
                a = _targs(x.referenced)
                if a is None or len(a) != 1: got = None; break
                if a[0] not in got: got.append(a[0])
        if not got or len(got) > 4: continue
        b = _txt(src, c)[m.end():]
        return [(c.extent.start.offset, c.extent.end.offset, "\n".join(re.sub(rf"\b{m[1]}\b", a, b) for a in got))]


@_again
def copied_params(tu, src, path):
    """`void f(std::vector<int> v)` that changes its own v takes a `const std::vector<int>&` and makes the copy itself."""
    for f in _fns(tu, path) + _member_fns(tu, path):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling == "main" or _body(f) is None or f.kind == K.CXX_METHOD and f.is_virtual_method(): continue
        for k, q in enumerate(f.get_arguments()):
            if _class(q.type) != "vector" or q.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) or not q.spelling or q.type.is_const_qualified() or _only_read(tu, q, path): continue
            if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash and len(list(x.get_arguments())) <= k for x, _ in _walk(tu.cursor)): continue
            t = _txt(src, q)
            if "=" in t or not re.search(rf"\b{q.spelling}\s*$", t): continue
            T = t[:t.rindex(q.spelling)].strip(); b = _body(f).extent.start.offset + 1; ind = _indent_at(src, _body(f).extent.start.offset) + "    "; n = f"topstack_{q.spelling}_in"
            es = [(b, b, f"\n{ind}{T} {q.spelling} = {n};")]
            for d, _ in _walk(tu.cursor):
                if d.kind == f.kind and _mine(d, path) and d.canonical.hash == f.canonical.hash: p = list(d.get_arguments())[k]; es.append((p.extent.start.offset, p.extent.end.offset, f"const {T}& {n}"))
            return es


@_again
def range_tests(tu, src, path):
    """`std::all_of(v.begin() + 1, v.end(), [](int d) { return d > 0; })` is a loop from that place on."""
    from array_rewrites import Unit, fresh
    from algos import _lambda, _ret
    from certify_rewrites import _conditional_part
    for s in _stmts(tu, path):
        if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT): continue
        scan = _kids(s)[0] if s.kind == K.IF_STMT else s; up = {x.hash: p for x, p in _walk(scan)}
        for c, _ in _walk(scan):
            if c.kind != K.CALL_EXPR or c.spelling not in ("all_of", "any_of", "none_of", "count_if") or c.referenced is None or _mine(c.referenced, path) or _conditional_part(c, scan, up): continue
            a = list(c.get_arguments())
            if len(a) != 3: continue
            m = re.fullmatch(r"([\w.]+)\.c?begin\(\)\+(.+)", re.sub(r"\s+", "", _txt(src, a[0]))); e = re.fullmatch(r"([\w.]+)\.c?end\(\)", re.sub(r"\s+", "", _txt(src, a[1])))
            if not m or not e or m[1] != e[1] or not re.fullmatch(r"[\w.()+-]+", m[2]): continue
            u = Unit(path, FLAGS[0] or ["-std=c++20"]); u.src = src; l = _lambda(u, a[2])
            if not l or len(l[0]) != 1 or (t := _ret(l[2])) is None: continue
            o = s.extent.start.offset; ind = _indent_at(src, o); r_, i = fresh(src, "r"), fresh(src, "i"); v = m[1]
            how = {"all_of": ("bool", "true", f"if (!({t})) {{ {r_} = false; break; }}"), "any_of": ("bool", "false", f"if ({t}) {{ {r_} = true; break; }}"), "none_of": ("bool", "true", f"if ({t}) {{ {r_} = false; break; }}"), "count_if": ("long", "0", f"if ({t}) {{ {r_}++; }}")}[c.spelling]
            return [(o, o, f"{how[0]} {r_} = {how[1]};\n{ind}for (int {i} = static_cast<int>({m[2]}); {i} < static_cast<int>({v}.size()); {i}++) {{\n{ind}    {l[1][0]} {l[0][0]} = {v}[{i}];\n{ind}    {how[2]}\n{ind}}}\n{ind}"), (c.extent.start.offset, c.extent.end.offset, r_)]


@_again
def reverse_loops(tu, src, path):
    """`for (auto it = v.rbegin(); it != v.rend(); ++it)` that only looks at `*it` counts down."""
    from array_rewrites import fresh
    for w, _ in _walk(tu.cursor):
        if w.kind != K.FOR_STMT or not _mine(w, path): continue
        b = _kids(w)[-1]; head = src[w.extent.start.offset:b.extent.start.offset].decode()
        m = re.fullmatch(r"for\s*\(\s*(?:const\s+)?[\w:<>, ]+?\s*&?\s*\b(\w+)\s*=\s*([\w.>-]+?)\s*\.\s*c?rbegin\s*\(\s*\)\s*;\s*(\w+)\s*!=\s*([\w.>-]+?)\s*\.\s*c?rend\s*\(\s*\)\s*;\s*(?:\+\+\s*(\w+)|(\w+)\s*\+\+)\s*\)\s*", head)
        if not m or m[1] != m[3] or m[2] != m[4] or m[1] != (m[5] or m[6]): continue
        v = next((x for x, _ in _walk(w) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _class(x.type) in ("vector", "basic_string") and re.sub(r"\s+", "", _txt(src, x)) == m[2]), None)
        if v is None or re.search(rb"\b" + re.escape(m[2]).encode() + rb"\s*\.\s*(push_back|erase|insert|clear|resize|pop_back|assign)", src[b.extent.start.offset:b.extent.end.offset]): continue
        i = fresh(src, "i"); es = []; it = next((x for x, _ in _walk(w) if x.kind == K.VAR_DECL and x.spelling == m[1]), None); t = src[b.extent.start.offset:b.extent.end.offset].decode()
        n = sum(1 for x, _ in _walk(b) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and it is not None and x.referenced.hash == it.hash)
        t2, k1 = re.subn(rf"\(\s*\*\s*{m[1]}\s*\)|\*\s*{m[1]}\b", f"{m[2]}[{i}]", t); t2, k2 = re.subn(rf"\b{m[1]}\s*->\s*", f"{m[2]}[{i}].", t2)
        if it is None or k1 + k2 != n or re.search(rf"\b{m[1]}\b", re.sub(r'"(?:[^"\\]|\\.)*"|//[^\n]*', "", t2)): continue
        return [(w.extent.start.offset, b.extent.end.offset, f"for (int {i} = static_cast<int>({m[2]}.size()) - 1; {i} >= 0; {i}--) {t2}")]


@_again
def moved_elements(tu, src, path):
    """`a.push_back(b.back());`: the element gets a name, as both vectors change their spelling."""
    from array_rewrites import fresh
    for s in _stmts(tu, path):
        c = _strip(s)
        while c.kind == K.UNEXPOSED_EXPR and len(_kids(c)) == 1: c = _strip(_kids(c)[0])
        if c.kind != K.CALL_EXPR or c.spelling not in ("push_back", "emplace_back") or len(list(c.get_arguments())) != 1: continue
        a = list(c.get_arguments())[0]; k = a.type.get_canonical()
        if not re.search(r"\.\s*(back|front|at)\s*\(", _txt(src, a)) or k.kind not in NUMBERS + (TK.FLOAT,) and _class(k) != "basic_string": continue
        T = "std::string" if k.kind == TK.RECORD else k.spelling.replace("const ", ""); v = fresh(src, "u"); o = s.extent.start.offset
        return [(o, o, f"{T} {v} = {_txt(src, a)};\n{_indent_at(src, o)}"), (a.extent.start.offset, a.extent.end.offset, v)]


def double_nots(path, flags):
    """`if (!(!ok))`, which taking calls out of a test can leave, is `if (ok)`."""
    src = path.read_bytes(); out, n = re.subn(rb"\bif \(!\(!(\w+)\)\)", rb"if (\1)", src)
    if n: path.write_bytes(out)
    return n


def _signature(t):
    """(result, parameters) of a pointer to a function or a std::function."""
    c = t.get_canonical()
    if c.kind == TK.LVALUEREFERENCE: c = c.get_pointee()
    if c.kind == TK.POINTER: c = c.get_pointee()
    if c.kind == TK.RECORD and re.match(r"(const )?std::function<", c.spelling): c = c.get_template_argument_type(0).get_canonical()
    if c.kind != TK.FUNCTIONPROTO: return None
    return c.get_result().get_canonical().spelling, tuple(a.get_canonical().spelling for a in c.argument_types())


@_again
def function_params(tu, src, path):
    fns = [f for f in _fns(tu, path) if f.kind == K.FUNCTION_DECL]; count = {}
    for f in fns: count[f.spelling] = count.get(f.spelling, 0) + 1
    for h in fns:
        if h.spelling in ("main", ROOT) or count[h.spelling] > 1: continue
        for k, q in enumerate(h.get_arguments()):
            sig = _signature(q.type)
            if sig is None or not q.spelling: continue
            calls = [x for x, _ in _walk(tu.cursor) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == h.canonical.hash and _mine(x, path)]
            names = sum(1 for x, _ in _walk(tu.cursor) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.canonical.hash == h.canonical.hash)
            inner = [x for x in calls if h.extent.start.offset <= x.extent.start.offset < h.extent.end.offset]; outer = [x for x in calls if x not in inner]
            if not outer or names != len(calls) or any(len(list(x.get_arguments())) <= k for x in calls): continue
            to, ok = {}, True
            for x in outer:
                g = _strip(list(x.get_arguments())[k])
                while g.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) and len(_kids(g)) == 1: g = _strip(_kids(g)[0])
                if g.kind == K.UNARY_OPERATOR and _txt(src, g).startswith("&"): g = _strip(_kids(g)[0])
                r = g.referenced if g.kind == K.DECL_REF_EXPR else None
                if r is None or r.kind != K.FUNCTION_DECL or not _mine(r, path) or count.get(r.spelling) != 1 or _signature(r.type) != sig: ok = False; break
                to.setdefault(r.spelling, []).append(x)
            if not ok: continue
            b, up = _body(h), {x.hash: p for x, p in _walk(h) if p is not None}
            a0, a1 = h.extent.start.offset, h.extent.end.offset
            def cut(cur, i):
                """The span of argument or parameter i with one comma."""
                l = list(cur.get_arguments()); s, e = l[i].extent.start.offset, l[i].extent.end.offset
                if i + 1 < len(l): return s, l[i + 1].extent.start.offset
                return (l[i - 1].extent.end.offset, e) if i else (s, e)
            uses = []
            for x, _ in _walk(b):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != q.hash: continue
                own = next((y for y in inner if list(y.get_arguments())[k].extent.start.offset <= x.extent.start.offset < list(y.get_arguments())[k].extent.end.offset), None)
                if own is not None: continue
                p = up.get(x.hash); top = x
                while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.UNARY_OPERATOR): top = p; p = up.get(p.hash)      # `(*f)(x)`
                if p is None or p.kind != K.CALL_EXPR or any(y.extent.start.offset <= x.extent.start.offset < y.extent.end.offset for y in list(p.get_arguments())[1 if p.spelling == "operator()" else 0:]): ok = False; break
                e = src.find(b"(", x.extent.end.offset); t = src[p.extent.start.offset:e].decode()
                if not re.fullmatch(r"\(?\s*\*?\s*" + q.spelling + r"\s*\)?\s*", t): ok = False; break
                uses.append((p.extent.start.offset, e))
            if not ok or any(cur.kind == K.FUNCTION_DECL and not cur.is_definition() and cur.canonical.hash == h.canonical.hash for cur, _ in _walk(tu.cursor)): continue
            edits, text = [], {}
            for g, xs in to.items():
                new = f"{h.spelling}_{g}"
                if re.search(rb"\b" + new.encode() + rb"\b", src): ok = False; break
                es = [(h.location.offset, h.location.offset + len(h.spelling), new), (*cut(h, k), "")] + [(s, e, g) for s, e in uses]
                for y in inner: es += [(*cut(y, k), ""), (_kids(y)[0].extent.start.offset, _kids(y)[0].extent.end.offset, new)]
                t = src[a0:a1]
                for s, e, w in sorted(set(es), reverse=True): t = t[:s - a0] + w.encode() + t[e - a0:]
                text[g] = t.decode()
                for x in xs: edits += [(*cut(x, k), ""), (_kids(x)[0].extent.start.offset, _kids(x)[0].extent.end.offset, new)]
            if not ok: continue
            home = {f.hash: f for f in fns + _member_fns(tu, path)}
            first = min((f.extent.start.offset for x in outer for f in home.values() if f.extent.start.offset <= x.extent.start.offset < f.extent.end.offset), default=None)
            if first is None or first < a1: continue
            last = max([a1] + [f.extent.end.offset for f in fns if f.spelling in to and f.extent.end.offset <= first])
            decls = "".join(f"\n\n{t}" for t in text.values())
            return edits + [(a0, a1, ""), (last, last, decls)] if last != a1 else edits + [(a0, a1, decls.strip())]


@_again
def library_tests(tu, src, path):
    """V97: `if (!in)` and `return std::atof(t.c_str())`, where a standard object is asked: the answer goes into a number first."""
    def asks(e):
        """Does e name a local object of the standard library, and nothing of TopStack's?"""
        hit = False
        for x, _ in _walk(e):
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL):
                n = x.referenced.type.get_canonical().spelling
                if "topstack::" in n: return False
                hit = hit or re.search(r"\bstd::(basic_[io]?f?stream|basic_[io]?stringstream|basic_string)<", n) is not None
            if x.kind == K.LAMBDA_EXPR: return False
        return hit
    for c, p in _walk(tu.cursor):
        if not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT or c.kind not in (K.IF_STMT, K.RETURN_STMT, K.WHILE_STMT) or not _kids(c): continue
        e = _kids(c)[0]; a, b, o = e.extent.start.offset, e.extent.end.offset, c.extent.start.offset
        if e.kind == K.DECL_REF_EXPR and c.kind == K.RETURN_STMT or not asks(e) or b"\n" in src[a:b]: continue
        if c.kind == K.IF_STMT and re.match(rb"if\s*(constexpr|\([^()]*;)", src[o:b]): continue
        from array_rewrites import fresh; t = fresh(src, "asked"); text = src[a:b].decode(); ind = _indent_at(src, o)
        if c.kind == K.WHILE_STMT:
            w = _kids(c)[-1]
            if w.kind != K.COMPOUND_STMT or e.kind == K.VAR_DECL: continue
            q = w.extent.start.offset + 1
            return [(a, b, "true"), (q, q, f"\n{ind}    int {t} = ({text}) ? 1 : 0;\n{ind}    if ({t} == 0) {{ break; }}")]
        if c.kind == K.IF_STMT: return [(o, o, f"int {t} = ({text}) ? 1 : 0;\n{ind}"), (a, b, f"{t} == 1")]
        T = e.type.get_canonical()
        if T.kind in (TK.INT, TK.BOOL): return [(o, o, f"int {t} = {text};\n{ind}"), (a, b, t if T.kind == TK.INT else t + " != 0")]
    return []


def default_copies(path, flags):
    """V97: `X(const X&) = default;` and `X& operator=(X&&) = default;`: a struct has these by itself. They go when every copy
    and move that the struct declares is such a line (a deleted or written one would change which of them it has)."""
    from certify_rewrites import _parse
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path): continue
        own = [m for m in _kids(c) if m.kind == K.CONSTRUCTOR and (m.is_copy_constructor() or m.is_move_constructor())
               or m.kind == K.CXX_METHOD and m.spelling == "operator=" and len(list(m.get_arguments())) == 1 and re.sub(r"\bconst |[ &]", "", next(m.get_arguments()).type.get_canonical().spelling) == c.type.get_canonical().spelling.replace(" ", "")]
        cut = []
        for m in own:
            a = m.extent.start.offset; e = src.find(b";", m.location.offset); t = src[a:e]
            if not re.fullmatch(rb"[^{};]*\)\s*(noexcept\s*)?=\s*default\s*", t, re.S): cut = []; break
            cut.append((a, e + 1, ""))
        # (a move that was asked for beside a destructor of its own would become a copy: only where the fields don't care)
        if cut and not any(k.kind == K.FIELD_DECL and re.search(r"\bunique_ptr<|\bthread\b|\bfuture<", k.type.get_canonical().spelling) for k in _kids(c)): edits += cut
    if not edits: return 0
    _apply(path, src, edits)
    from array_rewrites import refused
    return 0 if refused(path, src, flags, "default_copies") else len(edits)

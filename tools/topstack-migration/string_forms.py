"""V78: forms of std::string code that string_rewrites does not take, written in ones that it does.

    const std::string& name() const { return n; }      std::string name() const { return n; }
    for (char& c : s) c = toupper(c);                  for (int i = 0; i < n; i++) { char c = s[i]; c = toupper(c); s[i] = c; }
    std::istringstream in(text); while (in >> w)       int in_at = 0; while (topstack_word(text, in_at, w))
    std::reverse(s.begin(), s.end());                  a loop that swaps from both ends"""
from text_type import is_text
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine
from array_rewrites import Unit, _whole, fresh, refused, _range

TK = cl.TypeKind
WORD = """// `stream >> w` over a string: the next word of s from `at` on; false, and w as it was, when there is none
static bool topstack_word(const std::string& s, int& at, std::string& w) {
    int n = static_cast<int>(s.size());
    int i = at;
    while (i >= 0 && i < n) { char c = s[i]; if (!(c == ' ' || (c >= '\\t' && c <= '\\r'))) { break; } i = i + 1; }
    if (i >= n) { at = n; return false; }
    int b = i;
    while (i >= 0 && i < n) { char d = s[i]; if (d == ' ' || (d >= '\\t' && d <= '\\r')) { break; } i = i + 1; }
    w = s.substr(b, i - b);
    at = i;
    return true;
}
"""


def _is_str(t):
    t = t.get_canonical()
    if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
    return is_text(re.sub(r"^const ", "", t.spelling))


def string_forms(path, flags):
    src = path.read_bytes()
    if not re.search(rb"\bstring\b", src): return 0
    return _getters(path, flags) + _letters(path, flags) + _words(path, flags) + _fields(path, flags) + shown_strings(path, flags) + size_adds(path, flags)


def _getters(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for f, _ in _walk(u.tu.cursor):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not _mine(f, path): continue
        t = f.result_type.get_canonical()
        if t.kind != TK.LVALUEREFERENCE or not t.get_pointee().is_const_qualified() or not _is_str(t): continue
        a = f.extent.start.offset; h = u.src[a:f.location.offset].decode(errors="replace")
        m = re.search(r"const\s+(?:std\s*::\s*)?string\s*&|(?:std\s*::\s*)?string\s+const\s*&", h)
        if m: edits.append((a + m.start(), a + m.end(), "std::string "))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "string_forms") else len(edits)


def _letters(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, _ in _walk(u.tu.cursor):
            if not _mine(c, path) or c.extent.start.offset in skip: continue
            if c.kind == K.CXX_FOR_RANGE_STMT:
                v = next((k for k in _kids(c) if k.kind == K.VAR_DECL), None); body = _kids(c)[-1]
                m = re.match(r"for\s*\(\s*(?:char|auto)\s*&\s*(\w+)\s*:\s*(\w+(?:\.\w+)*)\s*\)", u.text(c)); b = u.text(body)
                r = next((k for k in _kids(c) if k.kind.is_expression()), None)
                if v is None or not m or r is None or not _is_str(r.type) or re.search(r"\b(?:continue|break|return)\b", b) or re.search(rf"\b{re.escape(m[2])}\b", b) or v.type.get_canonical().get_pointee().is_const_qualified(): continue
                i = fresh(u.src, "i"); b = b.strip()[1:-1] if b.strip().startswith("{") else b if b.rstrip().endswith(";") else b + ";"
                hit = [(*(_whole(u, c) if not b.strip().endswith("}") else (c.extent.start.offset, _whole(u, c)[1])), f"for (int {i} = 0; {i} < static_cast<int>({m[2]}.size()); {i}++) {{ char {m[1]} = {m[2]}[{i}]; {b.strip()} {m[2]}[{i}] = {m[1]}; }}")]; break
            if c.kind == K.CALL_EXPR and c.spelling == "reverse" and u.is_stmt(c) and len(list(c.get_arguments())) == 2 and not (c.referenced is not None and _mine(c.referenced, path)):
                r = _range(u, *c.get_arguments()); o = next((x for x, _ in _walk(list(c.get_arguments())[0]) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _is_str(x.type)), None)
                if r is None or r[1] is not None or o is None: continue
                i, j, t = fresh(u.src, "i"), fresh(u.src, "j"), fresh(u.src, "t"); s = r[0]
                hit = [(*_whole(u, c), f"int {i} = 0; int {j} = static_cast<int>({s}.size()) - 1;\n{_indent_at(u.src, c.extent.start.offset)}while ({i} < {j}) {{ char {t} = {s}[{i}]; {s}[{i}] = {s}[{j}]; {s}[{j}] = {t}; {i}++; {j}--; }}")]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "string_forms"): skip.add(c.extent.start.offset); continue
        n += 1
    return n


FIELD = """// std::getline(stream, item, d) over a string: the text of s from `at` up to the next d; false when nothing is left
static bool topstack_field(const std::string& s, int& at, std::string& item, char d) {
    int n = static_cast<int>(s.size());
    if (at > n) { return false; }
    int b = at;
    if (b < 0) { return false; }
    if (b == n) { item = ""; at = n + 1; return false; }
    int i = b;
    while (i < n) { char c = s[i]; if (c == d) { break; } i = i + 1; }
    item = s.substr(b, i - b);
    at = i + 1;
    return true;
}
"""


def _fields(path, flags):
    """V102: `std::stringstream in(s); while (std::getline(in, item, ','))`: the stream is a place in the string."""
    u = Unit(path, flags); edits, n = [], 0
    if u.errs or not re.search(rb"stringstream", u.src) or b"getline" not in u.src: return 0
    if re.search(rb"\bregex_\w+\s*\(", u.src): return 0                                 # a line that a regular expression reads stays a std::string, and the rest of its loop with it (test c84)
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or not re.search(r"basic_i?stringstream<char>", v.type.get_canonical().spelling): continue
        m = re.fullmatch(r"(?:std\s*::\s*)?i?stringstream\s+(\w+)\s*[({]\s*(.+?)\s*[)}]", u.text(v).strip(), re.S)
        if not m: continue
        name = v.spelling; ed, ok = [], True; at = f"{name}_at"
        for x, _ in _walk(u.fn(v)):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
            c = u.up(x); a = list(c.get_arguments()) if c is not None and c.kind == K.CALL_EXPR else []
            a = [z for z in a if u.text(z)]
            if c is None or c.spelling != "getline" or len(a) not in (2, 3) or not _is_str(a[1].type) or not re.fullmatch(r"\w+(?:\.\w+)*", u.text(a[1]).strip()) or len(a) == 3 and a[2].type.get_canonical().kind != TK.CHAR_S: ok = False; break
            q = u.up(c)
            while q is not None and (q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.MEMBER_REF_EXPR) or q.kind == K.CALL_EXPR and q.spelling == "operator bool"): q = u.up(q)
            if q is None or q.kind not in (K.WHILE_STMT, K.IF_STMT, K.COMPOUND_STMT, K.UNARY_OPERATOR, K.BINARY_OPERATOR, K.FOR_STMT): ok = False; break
            ed.append((c.extent.start.offset, c.extent.end.offset, f"topstack_field({name}_text, {at}, {u.text(a[1]).strip()}, {u.text(a[2]).strip() if len(a) == 3 else chr(39) + chr(92) + 'n' + chr(39)})"))
        if not ok or not ed: continue
        edits += ed + [(*_whole(u, p), f"std::string {name}_text = {m[2]};\n{_indent_at(u.src, p.extent.start.offset)}int {at} = 0;")]; n += 1
    if not n: return 0
    if b"static bool topstack_field(" not in u.src:
        ms = [m.end() for m in re.finditer(rb"^[ \t]*#[^\n]*\n", u.src, re.M)]; a0 = ms[-1] if ms else 0; edits.append((a0, a0, FIELD))
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "string_forms") else n


def _words(path, flags):
    u = Unit(path, flags); edits, n = [], 0
    if u.errs or not re.search(rb"stringstream", u.src): return 0
    for v, p in _walk(u.tu.cursor):
        if v.kind != K.VAR_DECL or not _mine(v, path) or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or not re.search(r"basic_i?stringstream<char>", v.type.get_canonical().spelling): continue
        m = re.fullmatch(r"(?:std\s*::\s*)?i?stringstream\s+(\w+)\s*[({]\s*(.+?)\s*[)}]", u.text(v).strip(), re.S)
        if not m: continue
        s = m[2]; name = v.spelling; ed, ok = [], True; f = u.fn(v); at = f"{name}_at"
        if f is None: continue
        for x, _ in _walk(f):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
            c = u.up(x)
            if c is None or c.kind != K.CALL_EXPR or c.spelling != "operator>>" or not _is_str(list(c.get_arguments())[1].type): ok = False; break
            q = u.up(c)
            if q is not None and q.kind == K.CALL_EXPR and q.spelling == "operator>>": ok = False; break
            ed.append((c.extent.start.offset, c.extent.end.offset, f"topstack_word({name}_text, {at}, {u.text(list(c.get_arguments())[1])})"))
        if not ok or not ed: continue
        edits += ed + [(*_whole(u, p), f"std::string {name}_text = {s};\n{_indent_at(u.src, p.extent.start.offset)}int {at} = 0;")]; n += 1
    if not n: return 0
    ms = [m.end() for m in re.finditer(rb"^[ \t]*#[^\n]*\n", u.src, re.M)]; a0 = ms[-1] if ms else 0
    edits.append((a0, a0, WORD)); _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "string_forms") else n


def shown_strings(path, flags):
    """`cout << s.c_str()` shows the string s."""
    u = Unit(path, flags); edits = []
    if u.errs or b"c_str" not in u.src: return 0
    if any(f.spelling == "operator<<" and any("basic_string" in p.type.get_canonical().spelling for p in f.get_arguments()) for f in u.fns): return 0       # (the program's own way to show one)
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "c_str" or not _mine(c, path): continue
        q = u.up(c); m = re.fullmatch(r"(\w+(?:(?:\.|->)\w+)*(?:\[[^\[\]]*\])?)\.c_str\(\s*\)", u.text(c).strip())
        if m and q is not None and q.kind == K.CALL_EXPR and q.spelling == "operator<<" and "basic_ostream<char>" in q.type.get_canonical().spelling: edits.append((c.extent.start.offset, c.extent.end.offset, m[1]))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "shown_strings") else len(edits)


def size_adds(path, flags):
    """`n += s.size();` with an int n is worked out in size_t and cut back to an int, which is what `n += static_cast<int>(s.size());` gives (-fwrapv)."""
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.COMPOUND_ASSIGNMENT_OPERATOR or not _mine(c, path) or u.op(c) not in ("+=", "-=", "*="): continue
        l, r = _kids(c)
        if l.type.get_canonical().kind == TK.INT and r.type.get_canonical().kind in (TK.ULONG, TK.ULONGLONG, TK.UINT, TK.LONG, TK.LONGLONG) and not re.match(r"\s*\d", u.text(r)): edits.append((r.extent.start.offset, r.extent.end.offset, f"static_cast<int>({u.text(r)})"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "size_adds") else len(edits)

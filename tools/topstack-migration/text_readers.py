"""V104: a std::istringstream or std::stringstream that a function makes from a text and only reads from is that text, a place in it, and a state (1: at its end, 2: a read failed).

    std::stringstream in(line);                      std::string in_text = line; int in_at = 0; int in_state = 0;
    while (std::getline(in, item, ',')) { .. }       while (topstack_text_line(in_text, in_at, in_state, item, ',')) { .. }
    in >> name >> n;                                 topstack_text_word(in_text, in_at, in_state, name); topstack_text_int(in_text, in_at, in_state, n);
    if (!in) ..  in.eof()  in.clear()  in.str(s)     the state, and another text

The state after each read is the one the library leaves. Anything else done with the stream keeps it as it is."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip, _indent_at
from array_rewrites import Unit, _whole, fresh, refused, no_effects, nid, FUNC
from container_forms import _str

TK = cl.TypeKind
PLACE = r"(?:this->)?\w+(?:\.\w+|\[\w+\])*"
WS = "c == ' ' || (c >= '\\t' && c <= '\\r')"
SKIP = """    int n = static_cast<int>(s.size());
    if (state != 0) { state = state >= 2 ? state : state + 2; return false; }
    while (at >= 0 && at < n) { char c = s[at]; if (!(""" + WS + """)) { break; } at = at + 1; }
    if (at >= n) { state = 3; return false; }
"""
HELPERS = {
    "line": """// std::getline of a text
static bool topstack_text_line(const std::string& s, int& at, int& state, std::string& line, char end) {
    int n = static_cast<int>(s.size());
    if (state != 0) { state = state >= 2 ? state : state + 2; return false; }
    line = "";
    if (at >= n) { state = 3; return false; }
    while (at >= 0 && at < n) {
        char c = s[at];
        at = at + 1;
        if (c == end) { return true; }
        line += c;
    }
    state = 1;
    return true;
}
""",
    "word": """// the next word of a text, as >> reads it
static bool topstack_text_word(const std::string& s, int& at, int& state, std::string& word) {
""" + SKIP + """    word = "";
    while (at >= 0 && at < n) { char c = s[at]; if (""" + WS + """) { return true; } word += c; at = at + 1; }
    state = 1;
    return true;
}
""",
    "char": """// the next character of a text, as >> reads it
static bool topstack_text_char(const std::string& s, int& at, int& state, char& x) {
""" + SKIP + """    if (at >= 0 && at < n) { char d = s[at]; x = d; at = at + 1; }
    return true;
}
""",
    "whole": """// the next whole number of a text, as >> reads it
static bool topstack_text_{N}(const std::string& s, int& at, int& state, {T}& x) {
""" + SKIP + """    bool minus = false;
    if (at >= 0 && at < n) {
        char d = s[at];
        if (d == '-') { minus = true; }
        if (d == '-' || d == '+') { at = at + 1; }
    }
    unsigned long long v = 0;
    unsigned long long most = {M}ULL;
    if (minus) { most = {L}ULL; }
    int digits = 0;
    bool large = false;
    while (at >= 0 && at < n) {
        char d = s[at];
        if (d < '0' || d > '9') { break; }
        unsigned long long k = static_cast<unsigned long long>(d - '0');
        if (v > (most - k) / 10ULL) { large = true; } else { v = v * 10ULL + k; }
        digits = digits + 1;
        at = at + 1;
    }
    if (at >= n) { state = 1; }
    if (digits == 0) { x = 0; state = state + 2; return false; }
    if (large) { x = minus ? {LOW} : {HIGH}; state = state + 2; return false; }
    if (minus) { v = 0ULL - v; }
    x = static_cast<{T}>(v);
    return true;
}
""",
    "double": """// the next number of a text, as >> reads it
static bool topstack_text_double(const std::string& s, int& at, int& state, double& x) {
""" + SKIP + """    std::string t;
    bool digit = false;
    bool point = false;
    bool power = false;
    char last = ' ';
    while (at >= 0 && at < n) {
        char d = s[at];
        bool ok = false;
        if (d >= '0' && d <= '9') { digit = true; ok = true; }
        if (d == '.' && !point && !power) { point = true; ok = true; }
        if ((d == 'e' || d == 'E') && digit && !power) { power = true; ok = true; }
        if ((d == '-' || d == '+') && (last == ' ' || last == 'e' || last == 'E')) { ok = true; }
        if (!ok) { break; }
        t += d;
        last = d;
        at = at + 1;
    }
    if (at >= n) { state = 1; }
    if (!digit || last == 'e' || last == 'E' || last == '-' || last == '+') { x = 0.0; state = state + 2; return false; }
    x = std::stod(t);
    return true;
}
"""}
NUMBERS = {TK.INT: ("int", "int", "2147483647", "2147483648", "-2147483647 - 1", "2147483647"), TK.LONG: ("long", "long", "9223372036854775807", "9223372036854775808", "-9223372036854775807L - 1L", "9223372036854775807L"),
           TK.LONGLONG: ("longlong", "long long", "9223372036854775807", "9223372036854775808", "-9223372036854775807LL - 1LL", "9223372036854775807LL")}
NUMBERS |= {TK.UINT: ("uint", "unsigned int", "4294967295", "4294967295", "4294967295u", "4294967295u"), TK.ULONG: ("ulong", "unsigned long", "18446744073709551615", "18446744073709551615", "18446744073709551615ul", "18446744073709551615ul")}


def _reader(u, v, p):
    """The edits and helpers for the stream variable v, or None."""
    src, f = u.src, u.fn(v)
    if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or f is None or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT or re.match(r"\s*static\b", u.text(p)): return None
    init = src[v.location.offset + len(v.spelling):v.extent.end.offset].decode(errors="replace").strip(); m = re.fullmatch(r"[({](.*)[)}]", init, re.S)
    if init and not m: return None
    first = m[1].strip() if m and m[1].strip() else '""'
    if re.search(r",\s*std::ios", first): return None
    n = v.spelling; T, A, S = f"{n}_text", f"{n}_at", f"{n}_state"
    if any(re.search(rf"\b{x}\b".encode(), src) for x in (T, A, S)): return None
    ed, need, reads = [(*_whole(u, p), f"std::string {T} = {first}; int {A} = 0; int {S} = 0;")], {}, 0; done = set(); call = lambda w, *a: f"topstack_text_{w}({', '.join([T, A, S, *a])})"
    for x, _ in _walk(f):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash or x.extent.start.offset in done: continue
        done.add(x.extent.start.offset); q = u.up(x)
        if q is None: return None
        if q.kind == K.MEMBER_REF_EXPR:
            c = u.up(q)
            if q.spelling in ("operator bool",): ed.append((x.extent.start.offset, x.extent.end.offset, f"({S} < 2)")); continue
            if c is None or c.kind != K.CALL_EXPR: return None
            if c.spelling == "operator bool": ed.append((x.extent.start.offset, x.extent.end.offset, f"({S} < 2)")); continue
            a = [z for z in c.get_arguments() if u.text(z)]; s, e = c.extent.start.offset, c.extent.end.offset; w = q.spelling
            if w == "eof" and not a: ed.append((s, e, f"({S} == 1 || {S} == 3)"))
            elif w in ("fail", "bad") and not a: ed.append((s, e, f"({S} >= 2)"))
            elif w == "good" and not a: ed.append((s, e, f"({S} == 0)"))
            elif w == "clear" and not a and u.is_stmt(c): ed.append((s, e, f"{S} = 0"))
            elif w == "str" and len(a) == 1 and u.is_stmt(c): ed.append((*_whole(u, c), f"{T} = {u.text(a[0])}; {A} = 0;"))
            else: return None
            continue
        if q.kind == K.CALL_EXPR and q.spelling == "operator!": ed.append((q.extent.start.offset, q.extent.end.offset, f"({S} >= 2)")); continue
        if q.kind == K.UNARY_OPERATOR and u.text(q).startswith("!"): ed.append((q.extent.start.offset, q.extent.end.offset, f"({S} >= 2)")); continue
        if q.kind == K.CALL_EXPR and q.spelling == "getline" and q.referenced is not None and not _mine(q.referenced, u.path):
            a = list(q.get_arguments())
            if len(a) not in (2, 3) or not _str(a[1].type) or not re.fullmatch(PLACE, u.text(a[1]).strip()): return None
            need["line"] = HELPERS["line"]; reads += 1; ed.append((q.extent.start.offset, q.extent.end.offset, call("line", u.text(a[1]), u.text(a[2]) if len(a) == 3 else r"'\n'"))); continue
        top, ops = q, []
        while top is not None and top.kind == K.CALL_EXPR and top.spelling == "operator>>":
            a = sorted(top.get_arguments(), key=lambda z: z.extent.start.offset); ops.append(a[-1])
            if u.is_stmt(top) or u.up(top) is None or u.up(top).kind != K.CALL_EXPR or u.up(top).spelling != "operator>>": break
            top = u.up(top)
        if not ops: return None
        parts = []
        for o in ops:
            t = u.text(o).strip(); k = o.type.get_canonical().kind
            if t in ("std::ws", "ws"): return None
            if not re.fullmatch(PLACE, t): return None
            if _str(o.type): need["word"] = HELPERS["word"]; parts.append(call("word", t))
            elif k == TK.CHAR_S: need["char"] = HELPERS["char"]; parts.append(call("char", t))
            elif k in NUMBERS:
                N, C, M, L, LOW, HIGH = NUMBERS[k]; h = HELPERS["whole"]
                for a, b in (("{N}", N), ("{T}", C), ("{M}", M), ("{LOW}", LOW), ("{HIGH}", HIGH), ("{L}", L)): h = h.replace(a, b)
                need[N] = h; parts.append(call(N, t))
            elif k == TK.DOUBLE: need["double"] = HELPERS["double"]; parts.append(call("double", t))
            else: return None
        reads += 1
        if u.is_stmt(top): ind = "\n" + _indent_at(src, top.extent.start.offset); ed.append((*_whole(u, top), ind.join(z + ";" for z in parts)))
        else: ed.append((top.extent.start.offset, top.extent.end.offset, parts[0] if len(parts) == 1 else "(" + " && ".join(parts) + ")"))
    return (ed, need) if reads else None


def text_readers(path, flags):
    from common_forms import _before_functions
    n = 0; skip = set()
    while n < 30:
        u = Unit(path, flags); hit = None
        if u.errs or b"stringstream" not in u.src: return n
        if re.search(rb"\b(?:regex|smatch)\b", u.src): return n                    # a line that a regular expression reads stays a std::string, and so does the stream it comes from
        for v, p in _walk(u.tu.cursor):
            if v.kind != K.VAR_DECL or not _mine(v, path) or v.extent.start.offset in skip or v.type.get_canonical().spelling not in ("std::basic_istringstream<char>", "std::basic_stringstream<char>"): continue
            skip.add(v.extent.start.offset); hit = _reader(u, v, p)
            if hit: break
        if hit is None: return n
        ed, need = hit; o = _before_functions(u.tu, path)
        text = "".join(t + "\n" for w, t in need.items() if f"topstack_text_{w}(const std::string&".encode() not in u.src)
        if text: ed.append((o, o, text))
        if b"#include <string>" not in u.src: ed.append((0, 0, "#include <string>\n"))
        _apply(path, u.src, sorted(set(ed)))
        if refused(path, u.src, flags, "text_readers"): continue
        n += 1; skip.clear()
    return n

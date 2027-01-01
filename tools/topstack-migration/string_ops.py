"""V78: std::string operations that topstack::Str has no form for, written with the ones it has.

    s.insert(0, "1");  s.erase(i, n);  s.assign(t);      s = std::string("1") + s;  s = topstack_erased(s, i, n);  s = t;
    std::string(s.rbegin(), s.rend())                    topstack_reversed(s)
    std::string(n, 'x')   s + c   std::to_string(big)    topstack_repeated(n, 'x')   s + topstack_letter(c)   topstack_digits(big)
    s.starts_with(t)  s.ends_with(t)                     topstack_starts(s, t)  topstack_ends(s, t)
    std::replace / std::erase / std::transform / sort    a loop over the characters
    auto it = s.begin(); while (it != s.end()) *it++     int it = 0; while (it < size) s[it++]
    while (std::getline(std::cin, s))  std::cin >> s     while (topstack_read_line(s))  topstack_read_word(s)      (std::getchar, which shares cin's input)

Every helper is a small function over std::string that string_rewrites then converts and the verifier checks like the program's own."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip
from array_rewrites import Unit, _whole, fresh, refused
from string_forms import _is_str

TK = cl.TypeKind
INPUT_OK = "static bool topstack_input_ok() { bool ok = false; ok = !std::cin.fail(); return ok; }\n"

H = {
"topstack_among": """static std::size_t topstack_among(const std::string& s, const std::string& set, bool in, bool last) {
    std::size_t found = std::string::npos;
    int i = 0;
    while (i >= 0 && i < static_cast<int>(s.size())) {
        char c = s[i];
        bool has = false;
        int j = 0;
        while (j >= 0 && j < static_cast<int>(set.size())) { char d = set[j]; if (c == d) { has = true; } j = j + 1; }
        if (has == in) { found = static_cast<std::size_t>(i); if (!last) { break; } }
        i = i + 1;
    }
    return found;
}
""",
"topstack_reversed": """static std::string topstack_reversed(const std::string& s) {
    std::string t;
    int i = static_cast<int>(s.size()) - 1;
    while (i >= 0 && i < static_cast<int>(s.size())) { char c = s[i]; t += c; i = i - 1; }
    return t;
}
""", "topstack_repeated": """static std::string topstack_repeated(int n, char c) {
    std::string t;
    for (int i = 0; i < n; i++) { t += c; }
    return t;
}
""", "topstack_letter": """static std::string topstack_letter(char c) {
    std::string t;
    t += c;
    return t;
}
""", "topstack_digits": """static std::string topstack_digits(unsigned long long n) {
    std::string r;
    while (true) { char c = static_cast<char>('0' + static_cast<int>(n % 10)); r += c; n = n / 10; if (n == 0) { break; } }
    std::string t;
    int i = static_cast<int>(r.size()) - 1;
    while (i >= 0 && i < static_cast<int>(r.size())) { char c = r[i]; t += c; i = i - 1; }
    return t;
}
""", "topstack_erased": """static std::string topstack_erased(const std::string& s, int at, int n) {
    std::string t;
    int size = static_cast<int>(s.size());
    if (at < 0 || at > size) { std::abort(); }
    int i = 0;
    while (i >= 0 && i < size) { char c = s[i]; if (i < at || i - at >= n) { t += c; } i = i + 1; }
    return t;
}
""", "topstack_inserted": """static std::string topstack_inserted(const std::string& s, int at, const std::string& x) {
    std::string t;
    int size = static_cast<int>(s.size());
    if (at < 0 || at > size) { std::abort(); }
    int i = 0;
    while (i >= 0 && i < size) { if (i == at) { t += x; } char c = s[i]; t += c; i = i + 1; }
    if (at == size) { t += x; }
    return t;
}
""", "topstack_starts": """static bool topstack_starts(const std::string& s, const std::string& x) {
    int n = static_cast<int>(x.size());
    if (n > static_cast<int>(s.size())) { return false; }
    int i = 0;
    while (i >= 0 && i < static_cast<int>(x.size()) && i < static_cast<int>(s.size())) { char c = s[i]; char d = x[i]; if (c != d) { return false; } i = i + 1; }
    return true;
}
""", "topstack_ends": """static bool topstack_ends(const std::string& s, const std::string& x) {
    int a = static_cast<int>(s.size()) - 1;
    int b = static_cast<int>(x.size()) - 1;
    if (b > a) { return false; }
    while (b >= 0 && b < static_cast<int>(x.size()) && a >= 0 && a < static_cast<int>(s.size())) { char c = s[a]; char d = x[b]; if (c != d) { return false; } a = a - 1; b = b - 1; }
    return true;
}
""", "topstack_replaced": """static std::string topstack_replaced(const std::string& s, char from, char to) {
    std::string t;
    int i = 0;
    while (i >= 0 && i < static_cast<int>(s.size())) { char c = s[i]; if (c == from) { t += to; } else { t += c; } i = i + 1; }
    return t;
}
""", "topstack_without": """static std::string topstack_without(const std::string& s, char x) {
    std::string t;
    int i = 0;
    while (i >= 0 && i < static_cast<int>(s.size())) { char c = s[i]; if (c != x) { t += c; } i = i + 1; }
    return t;
}
""", "topstack_sorted": """static std::string topstack_sorted(const std::string& s) {
    std::string t;
    int count[256] = {};
    int i = 0;
    while (i >= 0 && i < static_cast<int>(s.size())) { char c = s[i]; int k = static_cast<int>(c) + 128; count[k] = count[k] + 1; i = i + 1; }
    int v = 0;
    while (v < 256) {
        int n = count[v]; char c = static_cast<char>(v - 128);
        while (n > 0) { t += c; n = n - 1; }
        v = v + 1;
    }
    return t;
}
""", "topstack_read_line": """static bool topstack_read_line(std::string& s) {
    std::string t;
    bool any = false;
    bool ok = topstack_input_ok();
    if (!ok) { return false; }
    while (true) {
        int c = std::getchar();
        if (c < 0) { if (any) { std::cin.setstate(std::ios::eofbit); } else { std::cin.setstate(std::ios::failbit | std::ios::eofbit); } break; }
        any = true;
        if (c == 10) { break; }
        char d = static_cast<char>(c);
        t += d;
    }
    s = t;
    return any;
}
""", "topstack_read_word": """static bool topstack_read_word(std::string& s) {
    std::string t;
    bool ok = topstack_input_ok();
    if (!ok) { return false; }
    while (true) {
        int c = std::getchar();
        if (c < 0) { if (t.size() > 0) { std::cin.setstate(std::ios::eofbit); } else { std::cin.setstate(std::ios::failbit | std::ios::eofbit); } break; }
        if (c == 32 || (c >= 9 && c <= 13)) {
            if (t.size() > 0) { std::ungetc(c, stdin); break; }
        } else { char d = static_cast<char>(c); t += d; }
    }
    s = t;
    return t.size() > 0;
}
"""}


def _place(src):
    """Where a helper goes: after topstack_input_ok, which some call, or after the last #include or #define."""
    ms = [m.end() for m in re.finditer(rb"^(?:static bool topstack_input_ok\(\)|[ \t]*#[ \t]*(?:include|define)\b)[^\n]*\n", src, re.M)]
    return ms[-1] if ms else 0


def string_ops(path, flags):
    src0 = path.read_bytes()
    if not re.search(rb"\bstring\b", src0): return 0
    n = 0; skip = set(); need = set()
    while n < 200:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, p in _walk(u.tu.cursor):
            if not _mine(c, path) or c.kind not in (K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.VAR_DECL) or c.extent.start.offset in skip: continue
            got = _one(u, c, p)
            if got: hit = c; edits, names = got; break
        if hit is None: break
        text = "".join(H[k] for k in names if k not in need and f"{k}(".encode() not in u.src)
        if "topstack_input_ok(" in text and b"topstack_input_ok(" not in u.src: text = INPUT_OK + text
        if text:
            a0 = _place(u.src)
            heads = "".join(f"#include <{h}>\n" for h, w in (("cstdio", "getchar"), ("cstdlib", "abort"), ("string", "string")) if w in text and f"<{h}>".encode() not in u.src)
            edits.append((a0, a0, heads + text))
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "string_ops"): skip.add(hit.extent.start.offset); continue
        n += 1
    return n


def _one(u, c, p):
    t = u.text(c); a, b = c.extent.start.offset, c.extent.end.offset; f = u.fn(c)
    if f is not None and f.spelling.startswith("topstack_"): return None
    args = [z for z in c.get_arguments() if u.text(z)] if c.kind == K.CALL_EXPR else []; q = u.up(c); W = lambda e: u.text(e).strip()
    ch = lambda e: _strip(e).type.get_canonical().spelling.replace("const ", "") == "char"
    if c.kind == K.VAR_DECL:                                              # std::string s(n, 'x');  std::string s(t.rbegin(), t.rend());
        if not _is_str(c.type) or c.type.kind == TK.LVALUEREFERENCE or p is None or p.kind != K.DECL_STMT: return None
        r = u.src[c.location.offset + len(c.spelling):b].decode(errors="replace"); m = re.fullmatch(r"\s*([({])(.*)[)}]\s*", r, re.S)
        if not m: return None
        got = _made(m[2])
        return ([(c.location.offset + len(c.spelling), b, " = " + got[0])], got[1]) if got else None
    m = re.fullmatch(r"(?:std\s*::\s*)?string\s*[({](.*)[)}]", t, re.S)
    if m and _is_str(c.type) and c.type.kind != TK.LVALUEREFERENCE:
        got = _made(m[1])
        return ([(a, b, got[0])], got[1]) if got else None
    if c.kind != K.CALL_EXPR or c.referenced is None: return None
    ks = _kids(c); mem = _strip(ks[0]) if ks else None
    obj = _kids(mem)[0] if mem is not None and mem.kind == K.MEMBER_REF_EXPR and _kids(mem) else None
    if c.spelling == "operator+" and _is_str(c.type) and len(args) == 2:
        for z in args:
            s = _strip(z)
            while s.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(s)) == 1: s = _strip(_kids(s)[0])
            if s.type.get_canonical().spelling.replace("const ", "") == "char" and s.kind != K.CHARACTER_LITERAL: return [(z.extent.start.offset, z.extent.end.offset, f"topstack_letter({W(z)})")], ["topstack_letter"]
        return None
    if c.spelling == "to_string" and len(args) == 1 and obj is None:
        k = args[0].type.get_canonical().kind
        if k == TK.UINT: return [(args[0].extent.start.offset, args[0].extent.end.offset, f"static_cast<long long>({W(args[0])})")], []           # (append_int)
        return ([(a, b, f"topstack_digits({W(args[0])})")], ["topstack_digits"]) if k in (TK.ULONG, TK.ULONGLONG) else None
    st = u.is_stmt(c) or q is not None and (q.kind in (K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT) and _kids(q)[-1].extent.start.offset == a or q.kind == K.IF_STMT and _kids(q)[0].extent.start.offset != a)
    if c.spelling in ("getline", "operator>>") and args and re.fullmatch(r"(?:std\s*::\s*)?cin", W(args[0])) and len(args) == 2 and _is_str(args[1].type):
        if re.search(rb"sync_with_stdio|noskipws|\bcin\s*\.\s*(?:rdbuf|unsetf|exceptions|tie)\b", u.src): return None
        k = "topstack_read_line" if c.spelling == "getline" else "topstack_read_word"
        if q is not None and q.kind == K.CALL_EXPR and q.spelling == "operator>>": return None                 # (split below)
        z = q
        while z is not None and z.kind in (K.CALL_EXPR, K.MEMBER_REF_EXPR) and u.text(z).strip() == t.strip(): z = u.up(z)            # (the stream's operator bool)
        if z is not None and z.kind == K.WHILE_STMT and _kids(z)[0].extent.start.offset <= a and b <= _kids(z)[0].extent.end.offset and u.text(_kids(z)[0]).strip() == t.strip():
            d = _kids(z)[-1]; v = fresh(u.src, "more"); x = f" bool {v} = {k}({W(args[1])}); if (!{v}) {{ break; }} "; e = [(a, b, "true")]
            if d.kind == K.COMPOUND_STMT: e.append((d.extent.start.offset + 1, d.extent.start.offset + 1, x))
            else: lo, hi = d.extent.start.offset, _whole(u, d)[1]; e += [(lo, lo, "{" + x), (hi, hi, " }")]
            return e, [k]
        return [(a, b, f"{k}({W(args[1])})")], [k]
    if c.spelling == "operator>>" and st and len(args) == 2:                                              # cin >> n >> s;   one read at a time
        ops, x = [], c
        while x.kind == K.CALL_EXPR and x.spelling == "operator>>" and len(list(x.get_arguments())) == 2: y = list(x.get_arguments()); ops.append(y[1]); x = _strip(y[0])
        if len(ops) > 1 and re.fullmatch(r"(?:std\s*::\s*)?cin", W(x)) and any(_is_str(z.type) for z in ops): return [(a, b, "; ".join(f"{W(x)} >> {W(z)}" for z in reversed(ops)))], []
        return None
    if obj is not None and _is_str(obj.type):
        s = W(obj); name = c.spelling
        if name in ("find_first_of", "find_last_of", "find_first_not_of", "find_last_not_of") and len([z for z in args if obj.extent.end.offset < z.extent.start.offset < z.extent.end.offset < b]) == 1:      # (a default argument has no place of its own)
            args = args[:1] # V100
            x = f"topstack_letter({W(args[0])})" if ch(args[0]) else W(args[0])
            return [(a, b, f"topstack_among({s}, {x}, {'false' if 'not' in name else 'true'}, {'true' if 'last' in name else 'false'})")], ["topstack_among"] + (["topstack_letter"] if ch(args[0]) else [])
        if name in ("starts_with", "ends_with", "contains") and len(args) == 1:
            if ch(args[0]): x = f"topstack_letter({W(args[0])})"; more = ["topstack_letter"]
            else: x = W(args[0]); more = []
            if name == "contains": return [(a, b, f"({s}.find({W(args[0])}) != std::string::npos)")], []
            k = "topstack_starts" if name == "starts_with" else "topstack_ends"; return [(a, b, f"{k}({s}, {x})")], [k, *more]
        if not st or not re.fullmatch(r"\w+(?:(?:\.|->)\w+)*(?:\[[^\[\]]*\])?", s): return None
        if name == "assign" and len(args) == 1: return [(a, b, f"{s} = {W(args[0])}")], []
        if name == "assign" and len(args) == 2:
            got = _made(", ".join(map(W, args))); return ([(a, b, f"{s} = {got[0]}")], got[1]) if got else None
        if name == "insert" and len(args) == 2 and "begin()" in W(args[0]) and ch(args[1]):
            m = re.fullmatch(re.escape(s) + r"\.begin\(\)\s*(?:\+\s*(.+))?", W(args[0]), re.S)
            return ([(a, b, f"{s} = topstack_inserted({s}, {m[1] or 0}, topstack_letter({W(args[1])}))")], ["topstack_letter", "topstack_inserted"]) if m else None
        if name == "insert" and len(args) == 2 and _strip(args[0]).type.get_canonical().kind != TK.RECORD: return [(a, b, f"{s} = topstack_inserted({s}, static_cast<int>({W(args[0])}), {W(args[1])})")], ["topstack_inserted"]
        if name == "erase" and args:
            x = W(args[0]); e = re.escape(s)
            m = re.fullmatch(e + r"\.begin\(\)\s*(?:\+\s*(.+))?", x, re.S)
            if m and len(args) == 1: return [(a, b, f"{s} = topstack_erased({s}, static_cast<int>({m[1] or 0}), 1)")], ["topstack_erased"]
            m = re.fullmatch(rf"(?:std\s*::\s*)?remove\(\s*{e}\.begin\(\)\s*,\s*{e}\.end\(\)\s*,\s*(.+)\)", x, re.S)
            if m and len(args) == 2: return [(a, b, f"{s} = topstack_without({s}, {m[1]})")], ["topstack_without"]
            if "begin()" in x or "end()" in x: return None
            if _strip(args[0]).type.get_canonical().kind == TK.RECORD: return None
            return [(a, b, f"{s} = topstack_erased({s}, static_cast<int>({x}), {f'static_cast<int>({W(args[1])})' if len(args) > 1 else '2147483647'})")], ["topstack_erased"]
        return None
    if obj is None and st and args:
        e = r"(\w+(?:(?:\.|->)\w+)*)"
        m = re.fullmatch(e + r"\.begin\(\)", W(args[0])); s = m and m[1]
        if s and _is_str(_strip(_kids(_strip(_kids(_strip(args[0]))[0]))[0]).type if _strip(args[0]).kind == K.CALL_EXPR and _kids(_strip(args[0])) and _kids(_strip(_kids(_strip(args[0]))[0])) else c.type) and len(args) > 1 and W(args[1]) == f"{s}.end()":
            if c.spelling == "replace" and len(args) == 4: return [(a, b, f"{s} = topstack_replaced({s}, {W(args[2])}, {W(args[3])})")], ["topstack_replaced"]
            if c.spelling == "sort" and len(args) == 2: return [(a, b, f"{s} = topstack_sorted({s})")], ["topstack_sorted"]
            if c.spelling == "transform" and len(args) == 4 and W(args[2]) == f"{s}.begin()":
                g = re.fullmatch(r"(?:\(\s*int\s*\(\s*\*\s*\)\s*\(\s*int\s*\)\s*\)\s*)?(?:::|std::)?\s*(tolower|toupper)", W(args[3])) or re.fullmatch(r"\[\s*[&=]?\s*\]\s*\(\s*(?:unsigned\s+)?(?:char|int|auto)\s+(\w+)\s*\)\s*(?:->\s*\w+\s*)?\{\s*return\s+(?:static_cast<char>\()?\s*(?:::|std::)?(tolower|toupper)\s*\(\s*\1\s*\)\s*\)?\s*;\s*\}", W(args[3]))
                if g: return [(a, b, f"for (char& letter : {s}) letter = static_cast<char>({g[g.lastindex]}(static_cast<unsigned char>(letter)))")], []
        if c.spelling == "erase" and len(args) == 2 and _is_str(args[0].type) and ch(args[1]): return [(a, b, f"{W(args[0])} = topstack_without({W(args[0])}, {W(args[1])})")], ["topstack_without"]
    return None


def _made(inner):
    """What std::string(inner) makes: (text, helpers)."""
    s = inner.strip()
    m = re.fullmatch(r"(\w+(?:(?:\.|->)\w+)*)\s*\.\s*c?rbegin\(\)\s*,\s*\1\s*\.\s*c?rend\(\)", s)
    if m: return f"topstack_reversed({m[1]})", ["topstack_reversed"]
    m = re.fullmatch(r"([^,\"']+)\s*,\s*('(?:\\.|[^'\\])+'|\w+)", s)
    if m and not re.search(r"\.c?r?(?:begin|end)\(\)", s): return f"topstack_repeated(static_cast<int>({m[1].strip()}), {m[2]})", ["topstack_repeated"]
    return None


def string_iterators(path, flags):
    """`auto it = s.begin(); it != s.end(); ++it` over a string is an index."""
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\bstring\b", u.src): return n
        for v, p in _walk(u.tu.cursor):
            if v.kind != K.VAR_DECL or not _mine(v, path) or v.extent.start.offset in skip or p is None or p.kind != K.DECL_STMT or "__normal_iterator" not in v.type.get_canonical().spelling and "reverse_iterator" not in v.type.get_canonical().spelling or "char" not in v.type.get_canonical().spelling: continue
            init = u.src[v.location.offset + len(v.spelling):v.extent.end.offset].decode(errors="replace"); m = re.fullmatch(r"\s*=\s*(\w+(?:(?:\.|->)\w+)*)\s*\.\s*(c?)(r?)begin\(\)\s*", init)
            hit = v; edits = None
            if m and not (m[3] and "reverse" not in v.type.get_canonical().spelling): edits = _index(u, v, p, m[1], bool(m[3]))
            break
        if hit is None: return n
        if not edits: skip.add(hit.extent.start.offset); continue
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "string_iterators"): skip.add(hit.extent.start.offset); continue
        n += 1
    return n


def _index(u, v, p, s, back):
    f = u.fn(v); it = v.spelling; edits = []; size = f"static_cast<int>({s}.size())"
    if f is None: return None
    ends = {e.hash: e for e, q in _walk(f) if e.kind == K.VAR_DECL and re.search(rf"=\s*{re.escape(s)}\s*\.\s*c?r?end\(\)\s*$", u.text(e))}
    others = [k for k in _kids(p) if k.hash != v.hash]
    if any(k.hash not in ends for k in others): return None
    if others: edits.append((p.extent.start.offset, p.extent.end.offset, f"int {it} = 0" + (";" if u.text(p).rstrip().endswith(";") else "") + ""))
    else: edits.append((v.extent.start.offset if u.up(p) is None or True else 0, v.extent.end.offset, f"int {it} = 0"))
    at = f"{s}[{size} - 1 - {it}]" if back else f"{s}[{it}]"
    for x, _ in _walk(f):
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash != v.hash: continue
        q = u.up(x)
        if q is None: return None
        t = u.text(q).strip()
        if q.kind in (K.CALL_EXPR, K.UNARY_OPERATOR, K.BINARY_OPERATOR) and re.fullmatch(rf"\*\s*{it}", t): edits.append((q.extent.start.offset, q.extent.end.offset, at)); continue
        if re.fullmatch(rf"(?:\+\+\s*{it}|{it}\s*\+\+|--\s*{it}|{it}\s*--)", t):
            w = u.up(q)
            if w is not None and re.fullmatch(rf"\*\s*{it}\s*\+\+", u.text(w).strip()): edits.append((w.extent.start.offset, w.extent.end.offset, f"{s}[{it}++]" if not back else None)); 
            if edits[-1][2] is None: return None
            continue
        m = re.fullmatch(rf"{it}\s*(!=|==|<)\s*(.+)", t, re.S)
        if m and (re.fullmatch(re.escape(s) + r"\s*\.\s*c?r?end\(\)", m[2].strip()) or m[2].strip() in [e.spelling for e in ends.values()]):
            edits.append((q.extent.start.offset, q.extent.end.offset, f"{it} {'<' if m[1] != '==' else '>='} {size}")); continue
        return None
    for h, e in ends.items():
        if e.hash in [k.hash for k in others]: continue
        if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == h and it not in u.text(u.up(x)) for x, _ in _walk(f)): return None
        q = u.up(e)
        if q is None or q.kind != K.DECL_STMT or len(_kids(q)) != 1: return None
        edits.append((q.extent.start.offset, q.extent.end.offset, ";"))
    return edits


NEXT_CHAR = """static char topstack_next_char(char was) {
    char r = was;
    bool ok = topstack_input_ok();
    if (ok) {
        while (true) {
            int c = std::getchar();
            if (c < 0) { std::cin.setstate(std::ios::failbit | std::ios::eofbit); break; }
            if (!(c == 32 || (c >= 9 && c <= 13))) { r = static_cast<char>(c); break; }
        }
    }
    return r;
}
"""


def read_chars(path, flags):
    """`std::cin >> ch;` for a char: the next character that is not white space, through getchar, which shares std::cin's input."""
    n = 0
    while n < 100:
        u = Unit(path, flags); hit = None
        if u.errs or re.search(rb"sync_with_stdio|noskipws|\bcin\s*\.\s*tie|\bcin\s*\.\s*rdbuf", u.src): return n
        for c, p in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "operator>>" or not _mine(c, path): continue
            q = u.up(c); at = c.extent.start.offset
            if not (u.is_stmt(c) or q is not None and (q.kind in (K.FOR_STMT, K.WHILE_STMT) and _kids(q)[-1].extent.start.offset == at
                    or q.kind == K.IF_STMT and _kids(q)[0].extent.start.offset != at)): continue
            a = list(c.get_arguments())
            if len(a) != 2 or not re.fullmatch(r"(?:std\s*::\s*)?cin", u.text(a[0]).strip()): continue
            e = _strip(a[1])
            if e.kind != K.DECL_REF_EXPR or e.type.get_canonical().kind != TK.CHAR_S: continue
            hit = c; x = u.text(e).strip(); break
        if hit is None: return n
        ed = [(hit.extent.start.offset, hit.extent.end.offset, f"{x} = topstack_next_char({x})")]
        if b"topstack_next_char(" not in u.src:
            a0 = _place(u.src)
            ed.append((a0, a0, ("#include <cstdio>\n" if b"<cstdio>" not in u.src else "") + (INPUT_OK if b"topstack_input_ok(" not in u.src else "") + NEXT_CHAR))
        _apply(path, u.src, ed)
        if refused(path, u.src, flags, "read_chars"): return n
        n += 1
    return n


def returned_texts(path, flags):
    """`return topstack::Str("...");` names its string first."""
    src = path.read_bytes(); n = 0
    def one(m):
        nonlocal n
        n += 1; v = f"topstack_text{n}"
        t = f"topstack::Str {v}{' = ' + m[1].decode() if m[1] else ''}; return {v};"
        return (t if re.search(rb"[{;}]\s*$", src[:m.start()]) else "{ " + t + " }").encode()
    new = re.sub(rb'\breturn\s+topstack::Str\(("(?:\\.|[^"\\\n])*")?\)\s*;', one, src)
    if not n: return 0
    path.write_bytes(new)
    return 0 if refused(path, src, flags, "returned_texts") else n

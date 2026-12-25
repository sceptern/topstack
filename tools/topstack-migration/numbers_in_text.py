"""V78: numbers read out of strings, and a choice between two strings.

    int n = std::stoi(s);                            int n = topstack_stoi(s);       (a small loop; text that is not a number, or one out of range, stops the
                                                                                      program, as the exception nobody catches does)
    std::cout << (ok ? "PASS " + m : "FAIL " + m);   std::string t; if (ok) { t = "PASS " + m; } else { t = "FAIL " + m; } std::cout << t;"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine, _strip
from array_rewrites import Unit, fresh, refused

TK = cl.TypeKind
BODY = """// {std}(s): the number that s starts with, after spaces
static {T} {name}(const std::string& s) {{
    int n = static_cast<int>(s.size());
    int i = 0;
    while (i >= 0 && i < n) {{ char c = s[i]; if (!(c == ' ' || (c >= '\\t' && c <= '\\r'))) {{ break; }} i = i + 1; }}
    bool minus = false;
    if (i >= 0 && i < n) {{ char c = s[i]; if (c == '-') {{ minus = true; }} if (c == '-' || c == '+') {{ i = i + 1; }} }}
    {U} v = 0;
    {U} most = {max};
    if (minus) {{ most = most + 1; }}
    int digits = 0;
    while (i >= 0 && i < n) {{
        char c = s[i];
        if (c < '0' || c > '9') {{ break; }}
        {U} d = static_cast<{U}>(c - '0');
        {U} room = most - d;
        if (v > room / 10) {{ {over} }}
        v = v * 10 + d;
        digits = digits + 1;
        i = i + 1;
    }}
    if (digits == 0) {{ {none} }}
    if (minus) {{ v = 0 - v; }}
    return static_cast<{T}>(v);
}}
"""
KINDS = {"stoi": ("int", "unsigned", "2147483647u"), "stol": ("long", "unsigned long", "9223372036854775807ul"), "stoll": ("long long", "unsigned long long", "9223372036854775807ull"),
         "atoi": ("int", "unsigned", "2147483647u")}


def _is_str(t):
    t = t.get_canonical()
    if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
    return re.sub(r"^const ", "", t.spelling).startswith("std::basic_string<char>")


def text_numbers(path, flags):
    src = path.read_bytes()
    if not re.search(rb"\b(?:sto(?:i|l|ll)|atoi)\s*\(", src): return 0
    u = Unit(path, flags); edits, need = [], set()
    if u.errs or re.search(rb"\bcatch\s*\(", src): return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in KINDS or not _mine(c, path) or c.referenced is None or _mine(c.referenced, path): continue
        a = [z for z in c.get_arguments() if u.text(z)]
        if len(a) != 1: continue
        t = u.text(a[0]).strip()
        if c.spelling == "atoi":
            m = re.fullmatch(r"(.+)\.c_str\(\s*\)", t, re.S)
            if not m: continue
            t = m[1]
        elif not _is_str(_strip(a[0]).type): continue
        need.add(c.spelling); edits.append((c.extent.start.offset, c.extent.end.offset, f"topstack_{c.spelling}({t})"))
    if not edits: return 0
    ms = [m.end() for m in re.finditer(rb"^[ \t]*#[ \t]*include[^\n]*\n", src, re.M)]; a0 = ms[-1] if ms else 0
    text = "" if b"<cstdlib>" in src else "#include <cstdlib>\n"
    for k in sorted(need):
        T, U, m = KINDS[k]; stop = "std::abort();"
        text += BODY.format(std="std::" + k if k != "atoi" else k, T=T, U=U, max=m, name=f"topstack_{k}", over=stop, none="return 0;" if k == "atoi" else stop)
    _apply(path, src, sorted(edits + [(a0, a0, text)]))
    return 0 if refused(path, src, flags, "text_numbers") else len(edits)


def string_choices(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or b"?" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CONDITIONAL_OPERATOR or not _mine(c, path) or c.extent.start.offset in skip or not _is_str(c.type): continue
            st = u.stmt(c); ks = _kids(c)
            if st is None or u.maybe(c, st) or st.kind == K.RETURN_STMT and False: skip.add(c.extent.start.offset); continue
            t = fresh(u.src, "text"); ind = _indent_at(u.src, st.extent.start.offset); a = st.extent.start.offset
            hit = [(a, a, f"std::string {t};\n{ind}if ({u.text(ks[0])}) {{ {t} = {u.text(ks[1])}; }} else {{ {t} = {u.text(ks[2])}; }}\n{ind}"), (c.extent.start.offset, c.extent.end.offset, t)]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "string_choices"): skip.add(c.extent.start.offset); continue
        n += 1
    return n

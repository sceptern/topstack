"""V78: C strings in char arrays. `char b[100]` whose uses are items, strlen, strcpy, strcat, strcmp, printing and being handed to functions that
use them the same way becomes a std::vector<char> (which the other rules turn into a GrowBuf), and the library calls become small loops over it that
the checker can follow, each ending at the array's end as well as at the string's:

    char b[100]; strcpy(b, a); printf("%s\\n", b);        std::vector<char> b(100, '\\0'); topstack_cs_copy(b, a); std::string t = topstack_cs_text(b); printf("%s\\n", t.c_str());

A literal handed to such a function is put in an array of its own first. An array with any other use (scanf, a pointer into it, sizeof) stays,
and so do those it is handed to or takes its text from."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine, _strip
from array_rewrites import Unit, _whole, fresh, refused

TK = cl.TypeKind
LIB = {"strlen": (1, "topstack_cs_len"), "strcpy": (2, "topstack_cs_copy"), "strcat": (2, "topstack_cs_add"), "strcmp": (2, "topstack_cs_cmp")}
TEXT = {
"topstack_cs_len": """static int topstack_cs_len(const std::vector<char>& s) {
    int i = 0;
    while (i < static_cast<int>(s.size())) { char c = s[i]; if (c == 0) { break; } i = i + 1; }
    return i;
}
""", "topstack_cs_copy": """static void topstack_cs_copy(std::vector<char>& to, const std::vector<char>& s) {
    int n = topstack_cs_len(s);
    if (n >= static_cast<int>(to.size()) || n >= static_cast<int>(s.size())) { std::abort(); }
    for (int i = 0; i <= n; i++) { char c = s[i]; to[i] = c; }
}
""", "topstack_cs_add": """static void topstack_cs_add(std::vector<char>& to, const std::vector<char>& s) {
    int n = topstack_cs_len(s);
    int m = topstack_cs_len(to);
    if (n >= static_cast<int>(s.size()) || m >= static_cast<int>(to.size()) - n) { std::abort(); }
    for (int i = 0; i <= n; i++) { int k = m + i; char c = s[i]; if (k < static_cast<int>(to.size())) { to[k] = c; } }
}
""", "topstack_cs_cmp": """static int topstack_cs_cmp(const std::vector<char>& a, const std::vector<char>& b) {
    int i = 0;
    while (i < static_cast<int>(a.size()) && i < static_cast<int>(b.size())) {
        char c = a[i]; char d = b[i];
        int x = static_cast<int>(static_cast<unsigned char>(c)); int y = static_cast<int>(static_cast<unsigned char>(d));
        if (x != y) { return x < y ? -1 : 1; }
        if (x == 0) { return 0; }
        i = i + 1;
    }
    return 0;
}
""", "topstack_cs_text": """static std::string topstack_cs_text(const std::vector<char>& s) {
    std::string t;
    int i = 0;
    while (i < static_cast<int>(s.size())) { char c = s[i]; if (c == 0) { break; } t += c; i = i + 1; }
    return t;
}
"""}


def _chars(t):
    """char[N], or a `char s[]` / `char* s` / `const char* s` parameter's type."""
    if t.kind == TK.CONSTANTARRAY: return t.element_type.kind == TK.CHAR_S
    return t.kind in (TK.INCOMPLETEARRAY, TK.POINTER) and (t.get_pointee() if t.kind == TK.POINTER else t.element_type).get_canonical().kind == TK.CHAR_S


def _lit(s):
    """The characters of a C string literal, each as a character constant."""
    parts = re.findall(r'"((?:\\.|[^"\\])*)"', s)
    return [f"'{z}'" if z != "'" else "'\\''" for z in re.findall(r"\\(?:x[0-9a-fA-F]+|[0-7]{1,3}|.)|[^\\]", "".join(parts))]


def c_strings(path, flags):
    src0 = path.read_bytes()
    if not re.search(rb"\bchar\b", src0) or not re.search(rb"\bchar\s*\w+\s*\[|\bstr(?:len|cpy|cat|cmp)\s*\(", src0): return 0
    u = Unit(path, flags); src = u.src
    if u.errs: return 0
    cand, info = {}, {}
    for v, p in _walk(u.tu.cursor):
        if not _mine(v, path) or v.kind not in (K.VAR_DECL, K.PARM_DECL) or u.fn(v) is None: continue
        t = v.type.get_canonical() if v.kind == K.VAR_DECL else v.type
        while t.kind in (TK.ELABORATED, TK.TYPEDEF): t = t.get_canonical()
        if v.kind == K.VAR_DECL and (t.kind != TK.CONSTANTARRAY or p.kind != K.DECL_STMT or not _chars(t) or t.is_const_qualified() or v.storage_class == cl.StorageClass.STATIC): continue
        if v.kind == K.PARM_DECL and (not (_chars(t) or t.kind.name == "DECAYED" and _chars(t.get_canonical())) or u.fn(v).spelling == "main"): continue
        cand[v.hash] = v; info[v.hash] = []
    if not cand: return 0
    # what each is used for; `to` is what it is handed to
    to, bad, lits, read = {h: set() for h in cand}, set(), [], set()
    par = {}
    for h, v in cand.items():
        if v.kind == K.PARM_DECL:
            f = u.fn(v); par.setdefault(f.canonical.hash, {})[next(i for i, q in enumerate(f.get_arguments()) if q.hash == v.hash)] = h
    def who(e):
        e = _strip(e)
        return cand[e.referenced.hash].hash if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in cand else None
    for x, _ in _walk(u.tu.cursor):
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in par:
            a = list(x.get_arguments())
            for i, h in par[x.referenced.canonical.hash].items():
                w = who(a[i]) if i < len(a) else None
                if w is not None: to[w].add(h); to[h].add(w)
                elif i < len(a) and _strip(a[i]).kind == K.STRING_LITERAL and u.stmt(x) is not None: lits.append((h, x, a[i]))
                else: bad.add(h)
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.hash not in cand or not _mine(x, path): continue
        h = x.referenced.hash; q = u.up(x)
        if q is None: bad.add(h); continue
        if q.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(q)[0]).hash == x.hash:
            z = u.up(q); read.add(h)
            if z is not None and z.kind == K.UNARY_OPERATOR and u.text(z).startswith("&"): bad.add(h)
            continue
        if q.kind == K.CALL_EXPR and q.referenced is not None:
            if q.referenced.canonical.hash in par: continue
            if q.spelling in LIB:
                if q.spelling in ("strcpy", "strcat") and not u.is_stmt(q): bad.add(h)
                for a in q.get_arguments():
                    w = who(a)
                    if w is None and not (_strip(a).kind == K.STRING_LITERAL and u.stmt(q) is not None and not u.maybe(q, u.stmt(q))): bad.add(h)
                    elif w is not None and w != h: to[h].add(w); to[w].add(h)
                continue
            if q.spelling in ("printf", "puts") and u.is_stmt(q) or q.spelling == "operator<<" and re.search(r"basic_ostream<char>", q.type.get_canonical().spelling) and u.stmt(q) is not None: continue
        bad.add(h)
    for h, v in cand.items():
        if v.kind != K.VAR_DECL: continue
        m = re.fullmatch(r"char\s+(\w+)\s*\[([^\]]*)\]\s*(?:=\s*(.*))?", u.text(v).strip(), re.S); st = u.up(v)
        if not m or m[3] and not re.fullmatch(r'(?:"(?:\\.|[^"\\])*"\s*)+|\{\s*(?:0|\'\\0\')?\s*\}', m[3].strip(), re.S) or v.type.get_canonical().element_count > 100000 or st is None or st.kind != K.DECL_STMT or len(_kids(st)) != 1: bad.add(h)
    # a printf that shows one must be one that can be taken apart
    grew = True
    while grew:
        grew = False
        for h in cand:
            if h in bad:
                for o in to[h]:
                    if o not in bad: bad.add(o); grew = True
    good = {h: v for h, v in cand.items() if h not in bad}
    # (a function that is only handed literals is worth it when it reads their characters)
    if not any(v.kind == K.VAR_DECL for v in good.values()) and not any(h in good and h in read for h, _, _ in lits): return 0
    edits, need, front = [], set(), {}
    def pre(st, text): front[st.extent.start.offset] = front.get(st.extent.start.offset, "") + text
    def of_literal(e, st):
        cs = _lit(u.text(e)); t = fresh(src, f"cs{len(front)}_{e.extent.start.offset}")
        pre(st, f"std::vector<char> {t}({len(cs) + 1}, '\\0'); " + " ".join(f"{t}[{i}] = {c};" for i, c in enumerate(cs)) + "\n" + _indent_at(src, st.extent.start.offset)); return t
    for h, v in good.items():
        if v.kind == K.PARM_DECL:
            a, b = v.extent.start.offset, v.extent.end.offset; edits.append((a, b, f"{'const ' if v.type.get_canonical().kind == TK.POINTER and v.type.get_canonical().get_pointee().is_const_qualified() else ''}std::vector<char>& {v.spelling}")); continue
        m = re.fullmatch(r"char\s+(\w+)\s*\[([^\]]*)\]\s*(?:=\s*(.*))?", u.text(v).strip(), re.S); n = v.type.get_canonical().element_count
        t = f"std::vector<char> {m[1]}({n}, '\\0');"
        if m[3] and '"' in m[3]: t += " " + " ".join(f"{m[1]}[{i}] = {c};" for i, c in enumerate(_lit(m[3])))
        edits.append((*_whole(u, u.up(v)), t))
    for f, _ in _walk(u.tu.cursor):                                            # declarations without a body
        if f.kind == K.FUNCTION_DECL and _mine(f, path) and f.canonical.hash in par and not f.is_definition():
            for i, q in enumerate(f.get_arguments()):
                if par[f.canonical.hash].get(i) in good: edits.append((q.extent.start.offset, q.extent.end.offset, f"{'const ' if q.type.get_canonical().kind == TK.POINTER and q.type.get_canonical().get_pointee().is_const_qualified() else ''}std::vector<char>& {q.spelling}"))
    for h, x, a in lits:
        if h in good: edits.append((a.extent.start.offset, a.extent.end.offset, of_literal(a, u.stmt(x))))
    for x, _ in _walk(u.tu.cursor):
        if x.kind != K.CALL_EXPR or not _mine(x, path): continue
        a = list(x.get_arguments())
        if x.spelling in LIB and x.referenced is not None and any(who(z) in good for z in a):
            c0 = _kids(x)[0]; edits.append((c0.extent.start.offset, c0.extent.end.offset, LIB[x.spelling][1])); need.add(LIB[x.spelling][1])
            for z in a:
                if _strip(z).kind == K.STRING_LITERAL: edits.append((z.extent.start.offset, z.extent.end.offset, of_literal(z, u.stmt(x))))
        elif x.spelling in ("printf", "puts", "operator<<"):
            for z in a:
                if who(z) in good:
                    t = fresh(src, f"cs{len(front)}_{z.extent.start.offset}"); st = u.stmt(x); need.add("topstack_cs_text")
                    pre(st, f"std::string {t} = topstack_cs_text({u.text(z)});\n{_indent_at(src, st.extent.start.offset)}")
                    if x.spelling == "puts": edits.append((x.extent.start.offset, x.extent.end.offset, f'printf("%s\\n", {t}.c_str())')); continue
                    edits.append((z.extent.start.offset, z.extent.end.offset, t + ("" if x.spelling == "operator<<" else ".c_str()")))
    for x, _ in _walk(u.tu.cursor):                                            # `s[i] != 0` as a loop's test, s not written in it: up to the string's length
        if x.kind not in (K.FOR_STMT, K.WHILE_STMT) or not _mine(x, path): continue
        for c in _kids(x)[:-1]:
            m = re.fullmatch(r"(\w+)\s*\[\s*(\w+)\s*\](?:\s*!=\s*(?:'\\0'|0|NULL))?", u.text(c).strip()); r = next((z for z, _ in _walk(c) if z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash in good), None)
            if not m or r is None or r.spelling != m[1]: continue
            h = r.referenced.hash; st = x if u.is_stmt(x) else None
            if st is None or any(y.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and u.op(y).endswith("=") and u.op(y) not in ("==", "!=", "<=", ">=") and re.match(rf"{m[1]}\s*\[", u.text(_kids(y)[0]).strip())
                                 or y.kind == K.CALL_EXPR and any(who(z) == h for z in y.get_arguments()) for y, _ in _walk(x)): continue
            t = fresh(src, f"n{len(front)}_{c.extent.start.offset}"); need.add("topstack_cs_len"); pre(st, f"int {t} = topstack_cs_len({m[1]});\n{_indent_at(src, st.extent.start.offset)}")
            edits.append((c.extent.start.offset, c.extent.end.offset, f"{m[2]} < {t}")); break
    if "topstack_cs_copy" in need or "topstack_cs_add" in need: need.add("topstack_cs_len")
    ms = [m.end() for m in re.finditer(rb"^[ \t]*#[ \t]*include[^\n]*\n", src, re.M)]; a0 = ms[-1] if ms else 0
    heads = "".join(f"#include <{h}>\n" for h in ("vector", "string", "cstdlib") if f"<{h}>".encode() not in src)
    edits.append((a0, a0, heads + "".join(TEXT[k] for k in TEXT if k in need))); edits += [(o, o, t) for o, t in front.items()]
    # an insertion at the start of a statement that is itself replaced goes in front of its new text
    seen = {}
    for s, e, t in edits: seen.setdefault((s, e), []).append(t)
    out = []
    for (s, e), ts in seen.items():
        if s != e and (s, s) in seen: ts = [*seen[(s, s)], ts[0]]
        elif s == e and any(a == s and b > s for a, b in seen): continue
        else: ts = ts if s == e else ts[:1]
        out.append((s, e, "".join(ts)))
    _apply(path, src, sorted(out))
    return 0 if refused(path, src, flags, "c_strings") else len(good)


def letter_math(path, flags):
    """`'l' - 'a'` is 11: an index worked out from two characters is a number."""
    src = path.read_bytes(); val = lambda b: b[0]
    new, n = re.subn(rb"(?<![\w)\]'])\(?'([A-Za-z0-9])'\s*-\s*'([A-Za-z0-9])'(?!\s*[*/%])\)?", lambda m: str(val(m[1]) - val(m[2])).encode() if m[0].startswith(b"(") == m[0].endswith(b")") and val(m[1]) >= val(m[2]) else m[0], src)
    if new == src: return 0
    path.write_bytes(new)
    return 0 if refused(path, src, flags, "letter_math") else n

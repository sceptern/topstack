"""V101: spellings that mean the same and that the checked code writes another way.

  word_operators    `a and not b` is `a && !b`
  bool_numbers      `(sum == 3) == s[1]` compares a bool with a number: `static_cast<int>(sum == 3) == s[1]`
  idle_statements   `a[0], a[1];` works out two numbers and does nothing with them
  brace_numbers     `constexpr int size{9};` is `constexpr int size = 9;`
  plain_makes       `Stats st{};` is `Stats st;` when every field has a value of its own
  runtime_functions `constexpr int f(int x)` that nothing uses while compiling is `static int f(int x)`
"""
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _strip, _apply, _semi_end, _mine
from array_rewrites import Unit, refused, _plain, _RANK

TK = cl.TypeKind
WORDS = {b"and": "&&", b"or": "||", b"not": "!", b"not_eq": "!=", b"bitand": "&", b"bitor": "|", b"xor": "^", b"compl": "~", b"and_eq": "&=", b"or_eq": "|=", b"xor_eq": "^="}


def word_operators(path, flags):
    u = Unit(path, flags)
    if u.errs or not re.search(rb"\b(and|or|not|not_eq|bitand|bitor|xor|compl|and_eq|or_eq|xor_eq)\b", u.src): return 0
    edits = []
    for t in u.tu.get_tokens(extent=u.tu.cursor.extent):
        a, b = t.extent.start.offset, t.extent.end.offset
        if t.kind in (cl.TokenKind.LITERAL, cl.TokenKind.COMMENT) or u.src[a:b] not in WORDS: continue
        if b"\n" in u.src[:a] and u.src[u.src.rfind(b"\n", 0, a) + 1:a].lstrip().startswith(b"#"): continue
        edits.append((a, b, WORDS[u.src[a:b]]))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "word_operators") else len(edits)


def bool_numbers(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.BINARY_OPERATOR or not _mine(c, path) or u.fn(c) is None or u.op(c) not in ("==", "!=", "<", ">", "<=", ">="): continue
        ks = _kids(c); a, b = (_plain(_strip(k).type) for k in ks)
        for k, x, y in ((ks[0], a, b), (ks[1], b, a)):
            if x == "bool" and y in _RANK and y != "bool" and u.src[k.extent.start.offset:k.extent.end.offset]:
                t = u.text(k).strip()
                edits += [(k.extent.start.offset, k.extent.start.offset, "static_cast<int>("), (k.extent.end.offset, k.extent.end.offset, ")")] if t else []
    if not edits: return 0
    # one inside another: the outer one is seen the next time
    spans = [(edits[i], edits[i + 1]) for i in range(0, len(edits), 2)]
    keep = [s for s in spans if not any(o is not s and o[0][0] <= s[0][0] and s[1][0] <= o[1][0] for o in spans)]
    _apply(path, u.src, [e for s in keep for e in s])
    return 0 if refused(path, u.src, flags, "bool_numbers") else len(keep)


def idle_statements(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, p in _walk(u.tu.cursor):
        if c.kind != K.BINARY_OPERATOR or not _mine(c, path) or len(_kids(c)) != 2 or u.src[_kids(c)[0].extent.end.offset:_kids(c)[1].extent.start.offset].strip() != b"," or p is None or p.kind != K.COMPOUND_STMT or any(x.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR, K.CXX_NEW_EXPR, K.CXX_DELETE_EXPR, K.LAMBDA_EXPR)
                or x.kind == K.CALL_EXPR and x.spelling != "operator[]" or x.kind == K.BINARY_OPERATOR and u.op(x) == "=" for x, _ in _walk(c)): continue
        # an index or a division may still fail: only names, numbers, and elements that a statement just before it used
        if any(x.kind == K.BINARY_OPERATOR and u.op(x) in ("/", "%") or x.kind == K.MEMBER_REF_EXPR and x.spelling != "operator[]" for x, _ in _walk(c)): continue
        ks = _kids(p); i = next((i for i, k in enumerate(ks) if k.hash == c.hash), 0)
        before = "".join(u.text(k) for k in ks[max(0, i - 3):i])
        if any(x.kind in (K.CALL_EXPR, K.ARRAY_SUBSCRIPT_EXPR) and u.text(x) not in before for x, _ in _walk(c)): continue
        edits.append((c.extent.start.offset, _semi_end(u.src, c.extent.end.offset), ""))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "idle_statements") else len(edits)


def brace_numbers(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for d, p in _walk(u.tu.cursor):
        if d.kind != K.VAR_DECL or not _mine(d, path) or _plain(d.type) not in _RANK and _plain(d.type) not in ("float", "double") or d.type.kind == TK.LVALUEREFERENCE: continue
        if p is None or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE, K.DECL_STMT): continue
        a = d.location.offset + len(d.spelling.encode()); e = d.extent.end.offset
        m = re.fullmatch(rb"\s*(?:=\s*)?\{\s*([^{},;]*?)\s*\}", u.src[a:e])
        if m and b"auto" not in u.src[d.extent.start.offset:a]: edits.append((a, e, f" = {m[1].decode() or ('false' if _plain(d.type) == 'bool' else '0')}"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "brace_numbers") else len(edits)


def plain_makes(path, flags):
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for d, p in _walk(u.tu.cursor):
        if d.kind != K.VAR_DECL or not _mine(d, path) or p is None or p.kind != K.DECL_STMT or d.type.get_canonical().kind != TK.RECORD: continue
        r = d.type.get_canonical().get_declaration(); a = d.location.offset + len(d.spelling.encode()); e = d.extent.end.offset
        if not _mine(r, path) or not re.fullmatch(rb"\s*\{\s*\}", u.src[a:e]) or any(k.kind in (K.CONSTRUCTOR, K.CXX_BASE_SPECIFIER) for k in r.get_children()): continue
        fs = [k for k in r.get_children() if k.kind == K.FIELD_DECL]
        if fs and all("=" in u.text(f) or "{" in u.text(f) for f in fs): edits.append((a, e, ""))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "plain_makes") else len(edits)


def runtime_functions(path, flags):
    n = 0
    for _ in range(20):
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f in u.fns:
            if f.kind != K.FUNCTION_DECL or (f.canonical.hash != f.hash): continue
            a = f.extent.start.offset; m = re.match(rb"(?:(?:static|inline)\s+)*constexpr\s+(?:(?:static|inline)\s+)*", u.src[a:a + 80])
            if m and f.spelling not in _TRIED.setdefault(str(path), set()): hit = (f.spelling, a, a + len(m[0])); break
        if not hit: _TRIED.pop(str(path), None); return n
        _TRIED[str(path)].add(hit[0]); _apply(path, u.src, [(hit[1], hit[2], "static ")])
        if not refused(path, u.src, flags, "runtime_functions"): n += 1; _TRIED[str(path)].clear()
    return n


_TRIED = {}

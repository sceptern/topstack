"""V105: the bit functions of <bit>, as functions of the program.

  std::rotl(x, s), std::rotr(x, s)                 of an unsigned int or unsigned long: two shifts by `s & 31` (or 63), which is what they are for every s
  std::popcount(x), __builtin_popcount(x), ..ll    the bits that are set, counted
  std::has_single_bit(x)                           exactly one of them

The verifier has the shifts, but no form for a call into the library."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip
from array_rewrites import Unit, refused, _line_start

TK = cl.TypeKind
SIZE = {TK.UINT: ("unsigned int", 32, "32"), TK.ULONG: ("unsigned long", 64, "64"), TK.ULONGLONG: ("unsigned long long", 64, "64ll")}
TURN = """static {T} topstack_{n}{k}({T} x, int s) {{
    return (x {a} (s & {m})) | (x {b} (({w} - s) & {m}));
}}

"""
COUNT = """static int topstack_bits{k}({T} x) {{
    int n = 0;
    while (x != 0) {{
        x = x & (x - 1);
        n = n + 1;
    }}
    return n;
}}

"""


def bit_calls(path, flags):
    u = Unit(path, flags); edits, made = [], {}
    if u.errs or not re.search(rb"\b(?:rotl|rotr|popcount|has_single_bit|__builtin_popcount(?:l|ll)?)\s*\(", u.src): return 0
    first = None
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if first is None and c.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.STRUCT_DECL, K.CLASS_DECL, K.NAMESPACE, K.VAR_DECL, K.FUNCTION_TEMPLATE, K.CLASS_TEMPLATE): first = c
        if c.kind != K.CALL_EXPR or c.referenced is None or _mine(c.referenced, path): continue
        a = list(c.get_arguments()); m = re.fullmatch(r"(?:rotl|rotr|popcount|has_single_bit|__builtin_popcount(?:l|ll)?)", c.spelling or "")
        head = re.match(r"(?:::)?(?:std::)?(\w+)\s*\(", u.text(c))
        if m is None or head is None or head[1] != c.spelling or not a or a[0].type.get_canonical().kind not in SIZE: continue
        T, w, k = SIZE[a[0].type.get_canonical().kind]; at = c.extent.start.offset
        if c.spelling in ("rotl", "rotr"):
            n = c.spelling; l, r = ("<<", ">>") if n == "rotl" else (">>", "<<"); made[n, k] = TURN.format(T=T, n=n, k=k, a=l, b=r, w=w, m=w - 1); new = f"topstack_{n}{k}("
        else: made["bits", k] = COUNT.format(T=T, k=k); new = f"topstack_bits{k}("
        edits.append((at, at + len(head[0].encode()), ("(" if c.spelling == "has_single_bit" else "") + new))
        if len(a) == 2 and _strip(a[1]).type.get_canonical().spelling.replace("const ", "") != "int":
            edits += [(a[1].extent.start.offset, a[1].extent.start.offset, "static_cast<int>("), (a[1].extent.end.offset, a[1].extent.end.offset, ")")]
        if c.spelling == "has_single_bit": edits.append((c.extent.end.offset, c.extent.end.offset, " == 1)"))
    if not edits or first is None: return 0
    at = _line_start(u.src, first.extent.start.offset)
    edits.append((at, at, "".join(t for _, t in sorted(made.items()) if re.search(r"topstack_\w+", t)[0].encode() + b"(" not in u.src)))
    _apply(path, u.src, sorted(edits))
    return 0 if refused(path, u.src, flags, "bit_calls") else len(edits) - 1

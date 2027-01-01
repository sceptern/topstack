"""V105: `std::array` of numbers that is returned, copied, given by value or has a name of its own (`typedef std::array<int, 4> Row;`) is a `std::vector` with
N elements in the whole file: it then goes the way vectors go. `std::array<int, 4> a = {1, 2};` gets its zeros, `a.fill(x)` is `a.assign(4, x)`.

Left as it is: an array in a struct, another container or a template's arguments, a constexpr one, and a file that asks for data(), std::get or sizeof."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine
from array_rewrites import Unit, refused, _whole, nid, FUNC

TK = cl.TypeKind
NUMBERS = {TK.INT: "0", TK.UINT: "0", TK.LONG: "0", TK.ULONG: "0", TK.LONGLONG: "0", TK.ULONGLONG: "0", TK.SHORT: "0", TK.USHORT: "0", TK.UCHAR: "0", TK.SCHAR: "0", TK.CHAR_S: "'\\0'", TK.DOUBLE: "0.0", TK.FLOAT: "0.0f", TK.BOOL: "false"}
WRITTEN = re.compile(rb"\b(?:std\s*::\s*)?array\s*<\s*([\w: ]+?)\s*,\s*[^<>;{}()]+>")
TEXT = re.compile(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', re.S)


def _array(t):
    """(element type, N) of a std::array of numbers, also behind a reference."""
    t = (t.get_pointee() if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t).get_canonical(); m = re.fullmatch(r"(?:const )?std::array<[\w ]+, (\d+)>", t.spelling)
    return (t.get_template_argument_type(0).get_canonical(), int(m[1])) if m and t.get_template_argument_type(0).get_canonical().kind in NUMBERS else None


def value_arrays(path, flags):
    u = Unit(path, flags); src = u.src
    if u.errs or not re.search(rb"\barray\s*<", src): return 0
    bare = TEXT.sub(lambda m: b" " * len(m[0]), src); wants = False; edits = []; names = []
    if re.search(rb"\bsizeof\b|\bstd::move\b|\bstd::get\b|\.\s*data\s*\(|\btuple_size|\bto_array\b", bare) or any(_mine(t.canonical, path) and "array<" in u.text(t) for t in u.templates): return 0
    def padded(i, E, n):
        """The elements of a brace list, with the ones it leaves out."""
        while len(_kids(i)) == 1 and _kids(i)[0].kind == K.INIT_LIST_EXPR: i = _kids(i)[0]
        vals = [u.text(v) for v in _kids(i) if v.extent.start.offset < v.extent.end.offset and i.extent.start.offset <= v.extent.start.offset]
        if any(v.startswith("{") for v in vals) or len(vals) > n or len(vals) < n and n > 64: return None
        return "{" + ", ".join(vals + [NUMBERS[E.kind]] * (n - len(vals))) + "}"
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) and _array(c.underlying_typedef_type): wants = True; continue
        if c.kind in FUNC and c.kind not in (K.CONSTRUCTOR, K.DESTRUCTOR) and _array(c.result_type): wants = True
        if c.kind == K.FIELD_DECL and "std::array<" in c.type.get_canonical().spelling: return 0
        if c.kind == K.VAR_DECL and "std::array<" in c.type.get_canonical().spelling:
            a = _array(c.type)
            if a is None or a[1] > 4096 or a[1] == 0 or "constexpr" in u.text(c) or c.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) and "auto" not in u.text(c) and not WRITTEN.search(src, c.extent.start.offset, c.extent.end.offset): return 0
            if c.type.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): continue
            z = c.location.offset + len(c.spelling); rest = src[z:c.extent.end.offset].decode(errors="replace").strip(); E, n = a
            if not rest or re.fullmatch(r"(?:=\\s*)?\{\s*\}", rest): edits.append((z, c.extent.end.offset, f"({n})")); continue
            i = next((x for x, _ in _walk(c) if x.kind == K.INIT_LIST_EXPR), None)
            if i is not None and re.match(r"=?\s*\{", rest):
                t = padded(i, E, n)
                if t is None: return 0
                edits.append((z, c.extent.end.offset, f" = {t}"))
            else: names.append(c)
        if c.kind == K.PARM_DECL and "std::array<" in c.type.get_canonical().spelling:
            if _array(c.type) is None: return 0
            wants |= c.type.kind not in (TK.LVALUEREFERENCE, TK.POINTER)
        if c.kind == K.RETURN_STMT and u.fn(c) is not None and (a := _array(u.fn(c).result_type)) and _kids(c):
            i = next((x for x, _ in _walk(c) if x.kind == K.INIT_LIST_EXPR), None)
            if i is not None:
                t = padded(i, *a)
                if t is None: return 0
                edits.append((_kids(c)[0].extent.start.offset, _kids(c)[0].extent.end.offset, t))
        if c.kind == K.CALL_EXPR and c.spelling == "fill" and len(list(c.get_arguments())) == 1 and _kids(c) and _kids(_kids(c)[0]) and (a := _array(_kids(_kids(c)[0])[0].type)):
            m = _kids(c)[0]; x = list(c.get_arguments())[0]; e = m.extent.end.offset
            edits += [(e - 4, e, "assign"), (x.extent.start.offset, x.extent.start.offset, f"{a[1]}, ")]
    if not wants: return 0
    found = [m for m in WRITTEN.finditer(bare)]
    if len(found) != len(re.findall(rb"\barray\s*<", bare)): return 0
    edits += [(m.start(), m.end(), f"std::vector<{m[1].decode()}>") for m in found]
    k = next((x for x in (src.find(b"#include <array>"),) if x >= 0), None)
    edits.append((k, k, "#include <vector>\n") if k is not None else (0, 0, "#include <vector>\n"))
    _apply(path, src, sorted(edits))
    return 0 if refused(path, src, flags, "value_arrays") else len(found)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    i = sys.argv.index("--"); print(value_arrays(Path(sys.argv[1]), sys.argv[i + 1:]))

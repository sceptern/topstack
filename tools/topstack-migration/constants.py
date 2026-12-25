"""V78: constants of the file.

    const double PI = acos(-1);          its value is written where it is used, and the declaration goes
    const int N = 10 * SIZE;             const int N = 200;
    const int data[] = {3, 1, 2};        int data[3] = {3, 1, 2};      which global_arrays then takes
    1'000'000                            1000000

The values come from the compiler: a program of these declarations alone is built and run, and only declarations made of numbers, other constants of
the file, `sizeof` and <cmath> functions are in it."""
import re
import subprocess
import tempfile
from pathlib import Path
import clang.cindex as cl
from certify_rewrites import K, _parse, _walk, _kids, _txt, _apply, _semi_end, _mine

TK = cl.TypeKind
INTS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT, TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.BOOL)
MATH = set("acos asin atan atan2 cos sin tan exp log log2 log10 sqrt pow fabs abs floor ceil cbrt M_PI M_E std sizeof static_cast double float int long unsigned char short bool true false size".split())


def digit_marks(path, flags):
    b = path.read_bytes()
    n = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|(?<![\w])\'(?:\\.|[^\'\\\n])+\'|(?<![\w.])\d[\w.]*(?:\'[\w.]+)+', lambda m: m[0].replace(b"'", b"") if m[0][:1].isdigit() else m[0], b, flags=re.S)
    if n == b: return 0
    path.write_bytes(n)
    if _parse(path, flags)[1]: path.write_bytes(b); return 0
    return 1


def const_globals(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); G, arrays = {}, []; code = re.sub(rb"//[^\n]*|/\*.*?\*/", b" ", src, flags=re.S)
    if b"const" not in code: return 0
    for c, p in _walk(tu.cursor):
        if c.kind != K.VAR_DECL or not _mine(c, path) or c.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE) or c.storage_class == cl.StorageClass.EXTERN: continue
        t = c.type.get_canonical(); init = [k for k in _kids(c) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
        if not init: continue
        line = src[c.extent.start.offset:_semi_end(src, c.extent.end.offset)].decode(errors="replace")
        if t.kind in (TK.CONSTANTARRAY,) and t.spelling.startswith("const ") and t.element_type.get_canonical().kind in (*INTS, TK.DOUBLE, TK.FLOAT) and init[-1].kind == K.INIT_LIST_EXPR: arrays.append((c, line, t.element_count))
        elif t.is_const_qualified() and t.kind in (*INTS, TK.DOUBLE, TK.FLOAT) and line.endswith(";") and "," not in re.sub(r"\([^()]*\)", "", line): G[c.spelling] = (c, line, t.kind, _txt(src, init[-1]))
    known = set(G) | {a[0].spelling for a in arrays}
    G = {n: v for n, v in G.items() if {w for w in re.findall(r"(?<![\w.])[A-Za-z_]\w*", v[3])} <= known | MATH}
    want = [n for n, (c, line, k, e) in G.items() if k in (TK.DOUBLE, TK.FLOAT) or not re.fullmatch(r"-?\d+[uUlL]*|'(?:\\.|[^'\\])'|true|false", e.strip())]
    val = _values(path, src, flags, [(c.extent.start.offset, line) for c, line, _ in arrays] + [(v[0].extent.start.offset, v[1]) for v in G.values()], {n: G[n][2] for n in want}) if want else {}
    edits, gone, n = [], {}, 0
    for name in want:
        if name not in val: continue
        c, line, k, e = G[name]
        if k in (TK.DOUBLE, TK.FLOAT): gone[c.canonical.hash] = val[name]; edits.append((c.extent.start.offset, _semi_end(src, c.extent.end.offset), "")); n += 1
        else:
            i = _kids(c)[-1]
            if "=" in src[c.location.offset:i.extent.start.offset].decode(errors="replace"): edits.append((i.extent.start.offset, i.extent.end.offset, val[name])); n += 1
    if gone:
        cut = [(a, b) for a, b, _ in edits]
        for x, p in _walk(tu.cursor):
            if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.canonical.hash not in gone or not _mine(x, path): continue
            a, b = x.extent.start.offset, x.extent.end.offset
            if any(s <= a < e for s, e in cut): continue
            if src[a:b].decode(errors="replace").split("::")[-1] != x.spelling: return 0                       # from a macro
            v = gone[x.referenced.canonical.hash]; edits.append((a, b, f"({v})" if v.startswith("-") else v))
    for c, line, N in arrays:
        m = re.match(r"((?:static\s+|inline\s+)*)(?:constexpr\s+const|const|constexpr)\s+(.*?)\b" + re.escape(c.spelling) + r"\s*\[([^\]]*)\]\s*(?==|\{)", line, re.S) or \
            re.match(r"((?:static\s+|inline\s+)*)(\w[\w\s]*?)\s+const\s+" + re.escape(c.spelling) + r"\s*\[([^\]]*)\]\s*(?==|\{)", line, re.S)
        if not m or not re.fullmatch(r"[\w:\s]+", m[2]): continue
        a = c.extent.start.offset; edits.append((a, a + len(line[:m.end()].encode()), f"{m[2].strip()} {c.spelling}[{N}] ")); n += 1
    if not n: return 0
    _apply(path, src, sorted(set(edits)))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return n


def _values(path, src, flags, decls, want):
    inc = [f"#include {x}" for x in ("<cstdio>", "<cmath>", "<cstdint>", "<cstddef>")]
    body = [re.sub(r"\b(?:static|inline)\s+", "", l) for _, l in sorted(decls)]
    fmt = {TK.DOUBLE: ("%.17g", "double"), TK.FLOAT: ("%.9g", "double")}
    pr = [f'printf("{n}={fmt[k][0] if k in fmt else "%lld"}\\n", ({fmt[k][1] if k in fmt else "long long"}){n});' for n, k in want.items()]
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "c.cpp"; f.write_text("\n".join([*inc, "using namespace std;", *body, "int main() {", *pr, "}"]))
        std = [x for x in flags if x.startswith("-std=")]
        try:
            if subprocess.run(["c++", *std, "-w", str(f), "-o", d + "/c"], capture_output=True, timeout=60).returncode: return {}
            out = subprocess.run([d + "/c"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.TimeoutExpired): return {}
    r = {}
    for l in out.splitlines():
        n, _, v = l.partition("=")
        if n not in want or not re.fullmatch(r"-?[\d.]+(?:e[-+]?\d+)?", v): continue
        k = want[n]
        if k in fmt:
            if not re.search(r"[.e]", v): v += ".0"
            v = re.sub(r"^(-?\d+)e", r"\1.0e", v) + ("f" if k == TK.FLOAT else "")
        elif k == TK.BOOL: v = "true" if v != "0" else "false"
        elif k in (TK.LONGLONG, TK.LONG, TK.ULONG, TK.ULONGLONG, TK.UINT): v += {TK.LONG: "L", TK.LONGLONG: "LL", TK.ULONG: "UL", TK.ULONGLONG: "ULL", TK.UINT: "u"}[k]
        if k in (TK.ULONG, TK.ULONGLONG) and v.startswith("-"): continue
        r[n] = v
    return r

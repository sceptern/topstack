"""V104: words and lines from a file or a stream of text (std::cin has its own rule, string_ops.read_chars): one character after the other, so that no std::string is needed.

    while (std::getline(in, line)) { .. }     while (true) { bool got = false; (in.get() up to the end of the line) if (!got) { break; } .. }
    if (in >> word >> n) ..                   the same before the `if`, which asks `got`

The stream ends up in the state that std::getline and >> leave: a line without an end sets eofbit, nothing to read sets failbit too."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip, _indent_at
from array_rewrites import Unit, _whole, fresh, refused, no_effects, nid
from container_forms import _str

TK = cl.TypeKind
STREAM = re.compile(r"std::basic_(?:ifstream|fstream|istringstream|stringstream|istream)<char")
PLACE = r"\w+(?:\.\w+|\[\w+\])*"


def _stream(u, e):
    e = _strip(e)
    while e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1: e = _strip(_kids(e)[0])
    t = u.text(e).strip()
    return t if e.kind == K.DECL_REF_EXPR and re.fullmatch(r"\w+", t) and t != "cin" and STREAM.match(e.type.get_canonical().spelling) else None


def _reads(u, c):
    """(stream, [what is read into, as nodes], the character a line ends with or None for words) of the call c."""
    if c.kind != K.CALL_EXPR: return None
    if c.spelling == "getline" and c.referenced is not None and not _mine(c.referenced, u.path):
        a = list(c.get_arguments())
        if len(a) not in (2, 3) or not _str(a[1].type) or len(a) == 3 and not no_effects(a[2]): return None
        s = _stream(u, a[0]); return (s, [a[1]], u.text(a[2]) if len(a) == 3 else r"'\n'") if s else None
    into = []
    while c.kind == K.CALL_EXPR and c.spelling == "operator>>":
        a = sorted(c.get_arguments(), key=lambda x: x.extent.start.offset)
        if len(a) != 2: return None
        into.insert(0, a[1]); c = _strip(a[0])
        while c.kind == K.UNEXPOSED_EXPR and len(_kids(c)) == 1: c = _strip(_kids(c)[0])
    s = _stream(u, c)
    return (s, into, None) if s and into else None


def _code(u, r, got, nl):
    s, into, end = r; out = [f"bool {got} = false;"]; N = lambda b: fresh(u.src, b)
    for x in into:
        t = u.text(x).strip()
        if not re.fullmatch(PLACE, t): return None
        if not _str(x.type):
            if x.type.get_canonical().kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.DOUBLE, TK.FLOAT, TK.CHAR_S): return None
            g, v, w, k = N("good"), N("next"), N("none"), N("ok"); T = re.sub(r"^const ", "", x.type.get_canonical().spelling)
            out += [f"int {g} = {s}.good() ? 1 : 0;", f"std::istream_iterator<{T}> {v}({s});", f"std::istream_iterator<{T}> {w};", f"int {k} = {v} != {w} ? 1 : 0;", f"{got} = {k} == 1;", f"if ({k} == 1) {{ {t} = *{v}; }}"]
            if T != "char": out += [f"int {k}e = {s}.eof() ? 1 : 0;", f"if ({k} == 0 && {g} == 1 && {k}e == 0) {{ {t} = 0; }}"]      # (what is there is no number: >> sets 0; nothing is there: it leaves the variable)
            continue
        k, c = N("good"), N("c"); out.append(f"int {k} = {s}.good() ? 1 : 0;")
        if len(into) > 1 and out[0] != out[-2]: out.append(f"{got} = false;")
        if end is not None:
            out.append(f"if ({k} == 1) {{{nl}    {t} = \"\";{nl}    while (true) {{{nl}        int {c} = {s}.get();{nl}        if ({c} < 0) {{ break; }}{nl}        {got} = true;{nl}"
                       f"        if (static_cast<char>({c}) == {end}) {{ break; }}{nl}        {t} += static_cast<char>({c});{nl}    }}{nl}}}")
            out.append(f"if ({k} == 0) {{ {s}.setstate(std::ios::failbit); }}")
        else:
            out.append(f"if ({k} == 1) {{{nl}    {s} >> std::ws;{nl}    while (true) {{{nl}        int {c} = {s}.peek();{nl}        if ({c} < 0 || {c} == 32 || ({c} >= 9 && {c} <= 13)) {{ break; }}{nl}"
                       f"        {s}.ignore(1);{nl}        if (!{got}) {{ {t} = \"\"; }}{nl}        {got} = true;{nl}        {t} += static_cast<char>({c});{nl}    }}{nl}}}")
            out.append(f"if (!{got}) {{ {s}.setstate(std::ios::failbit); }}")
    return nl.join(out)


def file_reads(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\bgetline\s*\(|>>", u.src) or not re.search(rb"stream", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling not in ("getline", "operator>>") or not _mine(c, path) or c.extent.start.offset in skip or u.fn(c) is None: continue
            p = u.up(c)
            if p is not None and p.kind == K.CALL_EXPR and p.spelling == "operator>>": continue            # (its whole chain is read at once)
            r = _reads(u, c)
            if r is None: continue
            skip.add(c.extent.start.offset); got = fresh(u.src, "got"); a, b = c.extent.start.offset, c.extent.end.offset
            if u.is_stmt(c):
                nl = "\n" + _indent_at(u.src, a); t = _code(u, r, got, nl)
                if t is None: continue
                hit = [(*_whole(u, c), t)]; break
            # as a condition: `in >> w`, `!(in >> w)`, `(in >> w) && more` first in it
            top, neg = c, False
            while True:
                q = u.parent.get(nid(top))
                if q is None: break
                if q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) or q.kind == K.CALL_EXPR and q.spelling in ("operator bool", "operator!") : top = q; continue
                if q.kind == K.MEMBER_REF_EXPR and q.spelling == "operator bool": top = q; continue
                break
            t0, t1 = top.extent.start.offset, top.extent.end.offset; w = u.src[t0:t1].decode(errors="replace"); neg = re.match(r"\(*\s*!", w) is not None
            q = u.parent.get(nid(top)); val = f"(!{got})" if neg else f"({got})" if w.startswith("(") else got
            loop = q; first = True
            while loop is not None and loop.kind == K.BINARY_OPERATOR and u.op(loop) == "&&" and _kids(loop)[0].extent.start.offset <= a < _kids(loop)[0].extent.end.offset: loop = u.up(loop)
            if loop is not None and loop.kind == K.WHILE_STMT and _kids(loop)[0].extent.start.offset <= a < _kids(loop)[0].extent.end.offset and _kids(loop)[-1].kind == K.COMPOUND_STMT:
                cond, body = _kids(loop)[0], _kids(loop)[-1]; nl = "\n" + _indent_at(u.src, loop.extent.start.offset) + "    "; t = _code(u, r, got, nl)
                if t is None: continue
                e = u.src[cond.extent.start.offset:t0].decode() + val + u.src[t1:cond.extent.end.offset].decode()
                hit = [(cond.extent.start.offset, cond.extent.end.offset, "true"), (body.extent.start.offset + 1, body.extent.start.offset + 1, f"{nl}{t}{nl}if (!({e})) {{ break; }}")]; break
            st = u.stmt(c)
            if st is None or u.maybe(c, st): continue
            o = st.extent.start.offset; nl = "\n" + _indent_at(u.src, o); t = _code(u, r, got, nl)
            if t is None: continue
            hit = [(o, o, t + nl), (t0, t1, val)]; break
        if hit is None: return n
        if b"istream_iterator" in "".join(x[2] for x in hit).encode() and not re.search(rb"#\s*include\s*<iterator>", u.src): hit = [(0, 0, "#include <iterator>\n"), *hit]
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "file_reads"): continue
        n += 1; skip.clear()
    return n

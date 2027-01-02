"""V75: a vector of vectors whose rows are only ever added whole (or grown at the last one).

`std::vector<std::vector<T>> r` becomes a struct of two vectors: every element, one row after another, and where each row
ends. `r[i][j]` is `r.all[start of i + j]`. A GrowBuf of GrowBufs is not a form the checker takes, and could hold 62 rows.
Rows that grow in turns (`adj[u].push_back(v)`) or are replaced keep the vector as it was.
"""
from text_type import is_text
import re, sys
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _strip, _apply, _semi_end, _indent_at, _body, _mine, _scalar
from array_rewrites import Unit, in_order, refused, fresh, nid, _whole, DEBUG, _is_ts_str, LOOPS

from flow import held

TK = cl.TypeKind


class Refuse(Exception): pass


def _inner(t):
    """T of a std::vector<std::vector<T>> (or a reference to one), T a number or a string, else None."""
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    c = t.get_canonical()
    if held(t): return None
    if not re.match(r"(const )?std::vector<std::vector<", c.spelling): return None
    e = c.get_template_argument_type(0).get_canonical().get_template_argument_type(0).get_canonical()
    if _scalar(e): return e.spelling
    if _is_ts_str(e): return "topstack::Str"
    if is_text(e.spelling): return "std::string"
    return None


_ROWS = """// rows of any length: their elements one after another, and where each row ends
struct topstack_rows_{N} {{
    std::vector<{T}> all;
    std::vector<int> ends;
}};
"""
_FNS = {
    "start": """static int topstack_row_start_{N}(topstack_rows_{N}& r, int i) {{
    if (i == 0) return 0;
    return r.ends[i - 1];
}}
""",
    "size": """static int topstack_row_size_{N}(topstack_rows_{N}& r, int i) {{
    int from = topstack_row_start_{N}(r, i);
    return r.ends[i] - from;
}}
""",
    "add": """static void topstack_add_row_{N}(topstack_rows_{N}& r, const std::vector<{T}>& row) {{
    for ({T} x : row) {{ r.all.push_back(x); }}
    r.ends.push_back(static_cast<int>(r.all.size()));
}}
""",
    "last": """static void topstack_grow_last_{N}(topstack_rows_{N}& r, {T} x) {{
    r.all.push_back(x);
    int i = static_cast<int>(r.ends.size()) - 1;
    r.ends[i] = static_cast<int>(r.all.size());
}}
""",
    "get": """static void topstack_get_row_{N}(topstack_rows_{N}& r, int i, std::vector<{T}>& row) {{
    int j = topstack_row_start_{N}(r, i);
    int to = r.ends[i];
    while (j < to) {{
        row.push_back(r.all[j]);
        j = j + 1;
    }}
}}
""",
}
_NEEDS = {"size": ("start",), "get": ("start",), "start": (), "add": (), "last": ()}


def row_vectors(path, flags):
    done = 0
    for _ in range(4):
        u = Unit(path, flags)
        if u.errs: return done
        ts = sorted({_inner(c.type) for c, _ in _walk(u.tu.cursor) if c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and _mine(c, path) and _inner(c.type)})
        for T in ts:
            try: edits = _one(u, path, T)
            except Refuse as e:
                if DEBUG: print(f"    [row_vectors] of {T}: {e}", file=sys.stderr)
                continue
            was = u.src; _apply(path, was, in_order(edits))
            if refused(path, was, flags, "row_vectors"): continue
            done += 1; break
        else: return done
    return done


def _one(u, path, T):
    src, N, edits, used = u.src, re.sub(r"\W+", "_", T.replace("topstack::", "").replace("std::", "")), [], set()
    R = f"topstack_rows_{N}"
    if R.encode() in src: raise Refuse("done already")
    mine = lambda t: _inner(t) == T
    is_ref = lambda e: _strip(e).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR)
    def typed(d, lo):
        """The span of the written type in a declaration."""
        t = src[lo:d.location.offset if d.spelling else d.extent.end.offset].decode(errors="replace")
        m = re.fullmatch(r"((?:static\s+)?(?:const\s+)?)((?:std::)?vector\s*<.*>)(\s*(?:const\s*)?&?\s*)", t, re.S)
        if not m: raise Refuse(f"the type of `{d.spelling}`")
        return lo + len(m[1]), lo + len(m[1]) + len(m[2])
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL, K.FUNCTION_DECL, K.CXX_METHOD, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL):
            t = c.result_type if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) else c.underlying_typedef_type if c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) else c.type
            if not mine(t):
                if re.search(r"std::vector<std::vector<" + re.escape(T) + r"\b", t.get_canonical().spelling): raise Refuse("inside another type")
                continue
            if c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) and not any(x.kind == K.TYPE_REF and x.referenced is not None and x.referenced.canonical.hash == c.canonical.hash and _mine(x, path) for x, _ in _walk(u.tu.cursor)): continue      # V102: a name nothing uses any more
            if c.kind not in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL): raise Refuse("a result or a name for the type")
            if c.kind == K.VAR_DECL and (p.kind not in (K.DECL_STMT,) or len(_kids(p)) != 1): raise Refuse("declared with others, or at file scope")
            a, b = typed(c, c.extent.start.offset); edits.append((a, b, R))
            if c.kind == K.PARM_DECL:
                if c.type.kind != TK.LVALUEREFERENCE: raise Refuse("passed by value")
                o = c.extent.start.offset; pre = src[o:a].decode()
                if re.search(r"\bconst\b", pre): edits.append((o, a, re.sub(r"\bconst\s+", "", pre)))      # (it was only read, and still is)
                continue
            a0 = c.location.offset + len(c.spelling); init = src[a0:c.extent.end.offset].decode().strip()
            if init in ("", "{}", "()", "{ }", "= {}"):
                if init: edits.append((a0, c.extent.end.offset, ""))
                continue
            m = re.fullmatch(r"=?\s*\{(.*)\}", init, re.S)
            if not m or c.kind != K.VAR_DECL: raise Refuse("its first value")
            vals, ends = [], []
            for row in cr._split_top(m[1]):
                q = re.fullmatch(r"\s*(?:std::vector\s*<[^{}]*>\s*)?\{(.*)\}\s*", row, re.S)
                if not q:
                    if not row.strip(): continue
                    raise Refuse("its first rows")
                vals += [x.strip() for x in cr._split_top(q[1]) if x.strip()]; ends.append(str(len(vals)))
            if len(vals) > 256: raise Refuse("many first elements")
            if c.type.is_const_qualified(): edits.append((c.extent.start.offset, a, re.sub(r"\bconst\s+", "", src[c.extent.start.offset:a].decode())))
            ind = _indent_at(src, p.extent.start.offset); s1 = _semi_end(src, p.extent.end.offset); edits.append((a0, c.extent.end.offset, ""))
            if vals: edits.append((s1, s1, f"\n{ind}{c.spelling}.all = {{{', '.join(vals)}}};\n{ind}{c.spelling}.ends = {{{', '.join(ends)}}};"))
            elif ends: raise Refuse("its first rows")
            continue
        # an expression that is one
        if c.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or not mine(c.type) or c.referenced is None or c.referenced.kind not in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL): continue
        q = u.up(c); r = u.text(c)
        if q is None: raise Refuse("a use")
        if q.kind == K.CXX_FOR_RANGE_STMT:
            m = re.match(r"for\s*\(\s*(const\s+)?((?:std::)?vector\s*<[^()]*?>|auto)\s*(const\s*)?(&{0,2})\s*(\w+)\s*:\s*([\w.>-]+)\s*\)", u.text(q)); b = _kids(q)[-1]
            v = next((z for z in _kids(q) if z.kind == K.VAR_DECL), None)
            if not m or b.kind != K.COMPOUND_STMT or v is None: raise Refuse("this range for")
            if m[4] and not (m[1] or m[3]) and re.search(rf"\b{m[5]}\s*(\[[^\]]*\]\s*([-+*/%&|^]|<<|>>)?=[^=]|\.\s*(push|pop|erase|insert|clear|emplace|resize|assign)|=[^=])", u.text(b)): raise Refuse("a row changed in a range for")
            if u.up(q) is None or u.up(q).kind != K.COMPOUND_STMT: raise Refuse("a range for in place")
            i, cnt = fresh(src, "i"), fresh(src, "n"); o = q.extent.start.offset; ind = _indent_at(src, o); used.add("get")
            edits += [(o, o + len(m[0].encode()), f"int {cnt} = static_cast<int>({m[6]}.ends.size());\n{ind}for (int {i} = 0; {i} < {cnt}; ++{i})"), (b.extent.start.offset + 1, b.extent.start.offset + 1, f"\n{ind}    std::vector<{T}> {m[5]};\n{ind}    topstack_get_row_{N}({m[6]}, {i}, {m[5]});")]
            continue
        if q.kind == K.MEMBER_REF_EXPR:
            call = u.up(q); m = q.spelling
            if call is None or call.kind != K.CALL_EXPR: raise Refuse(f"`{m}`")
            a = [x for x in call.get_arguments() if u.text(x)]; s0, s1 = call.extent.start.offset, call.extent.end.offset
            if m == "size": edits.append((s0, s1, f"{r}.ends.size()")); continue
            if m == "empty": edits.append((s0, s1, f"{r}.ends.empty()")); continue
            if m == "clear" and u.is_stmt(call): edits.append((s0, s1, f"{r}.all.clear(); {r}.ends.clear()")); continue
            if m == "reserve" and u.is_stmt(call): edits.append((*_whole(u, call), "")); continue
            if m in ("push_back", "emplace_back") and u.is_stmt(call) and len(a) <= 1:
                t = re.sub(r"^std::move\s*\((.*)\)$", r"\1", u.text(a[0]).strip()) if a else ""
                if not a or re.fullmatch(r"(?:std::)?vector\s*<.*>\s*(\(\s*\)|\{\s*\})|\{\s*\}", t, re.S): edits.append((s0, s1, f"{r}.ends.push_back(static_cast<int>({r}.all.size()))")); continue
                used.add("add")
                if re.fullmatch(r"[\w.>-]+", t): edits.append((s0, s1, f"topstack_add_row_{N}({r}, {t})")); continue
                z = re.fullmatch(r"(?:(?:std::)?vector\s*<[^{}]*>\s*)?(\{.*\})", t, re.S)
                if not z: raise Refuse("a row made on the spot")
                x = fresh(src, "l"); edits.append((s0, s1, f"std::vector<{T}> {x} = {z[1]};\n{_indent_at(src, s0)}topstack_add_row_{N}({r}, {x})")); continue
            if m == "back":
                w = u.up(call); wc = u.up(w) if w is not None and w.kind == K.MEMBER_REF_EXPR else None
                if wc is not None and w.spelling in ("push_back", "emplace_back") and u.is_stmt(wc) and len([x for x in wc.get_arguments()]) == 1:
                    used.add("last"); x = list(wc.get_arguments())[0]; edits.append((wc.extent.start.offset, x.extent.start.offset, f"topstack_grow_last_{N}({r}, ")); continue
            raise Refuse(f"`{m}`")
        if q.kind == K.CALL_EXPR and q.spelling == "operator[]" and _strip(list(q.get_arguments())[0]).hash == c.hash:
            i = list(q.get_arguments())[1]; it = u.text(i); w = u.up(q); lo, hi = q.extent.start.offset, q.extent.end.offset
            idx = it if _strip(i).type.get_canonical().kind == TK.INT or re.fullmatch(r"\d+", it) else f"static_cast<int>({it})"
            if w is not None and w.kind == K.CALL_EXPR and w.spelling == "operator[]":
                used.add("start"); j = list(w.get_arguments())[1]
                edits += [(c.extent.end.offset, i.extent.start.offset, f".all[topstack_row_start_{N}({r}, "), (i.extent.start.offset, i.extent.end.offset, idx), (i.extent.end.offset, j.extent.start.offset, ") + ("), (j.extent.end.offset, w.extent.end.offset, ")]")]; continue
            if w is not None and w.kind == K.MEMBER_REF_EXPR and w.spelling in ("size", "empty"):
                used.add("size"); wc = u.up(w); edits.append((wc.extent.start.offset, wc.extent.end.offset, f"static_cast<std::size_t>(topstack_row_size_{N}({r}, {idx}))" if w.spelling == "size" else f"(topstack_row_size_{N}({r}, {idx}) == 0)")); continue
            if w is not None and w.kind == K.CXX_FOR_RANGE_STMT:
                m = re.match(r"for\s*\(\s*(const\s+)?((?:\w+::)*\w+(?: \w+)*)\s*(&{0,2})\s*(\w+)\s*:", u.text(w)); b = _kids(w)[-1]
                if not m or b.kind != K.COMPOUND_STMT or m[3] and not m[1] or re.search(rf"\b{re.escape(r)}\s*\.", u.text(b)): raise Refuse("a range for over a row")
                k, e, y = fresh(src, "j"), fresh(src, "e"), fresh(src, "i"); o = w.extent.start.offset; ind = _indent_at(src, o); used.add("start"); z = q.extent.end.offset; z = src.index(b")", z) + 1
                if u.up(w) is None or u.up(w).kind != K.COMPOUND_STMT: raise Refuse("a range for in place")
                edits += [(o, z, f"int {y} = {idx};\n{ind}int {k} = topstack_row_start_{N}({r}, {y});\n{ind}int {e} = {r}.ends[{y}];\n{ind}for (; {k} < {e}; ++{k})"),
                          (b.extent.start.offset + 1, b.extent.start.offset + 1, f" {T if m[2] == 'auto' else m[2]} {m[4]} = {r}.all[{k}];")]; continue
            # the whole row, to be read: a copy
            st = u.stmt(q); used.add("get")
            if w is not None and w.kind == K.VAR_DECL and u.parent.get(nid(w)) is not None and u.parent[nid(w)].kind == K.DECL_STMT and len(_kids(u.parent[nid(w)])) == 1:
                if w.type.kind == TK.LVALUEREFERENCE and not w.type.get_pointee().is_const_qualified(): raise Refuse("a row under another name")
                d = u.parent[nid(w)]; edits.append((*_whole(u, d), f"std::vector<{T}> {w.spelling};\n{_indent_at(src, d.extent.start.offset)}topstack_get_row_{N}({r}, {idx}, {w.spelling});")); continue
            g = w.referenced if w is not None and w.kind == K.CALL_EXPR else None
            if g is not None and _mine(g, path) and st is not None and not u.maybe(q, st):
                k = next((k for k, x in enumerate(w.get_arguments()) if x.extent.start.offset <= lo < x.extent.end.offset), None); ps = list(g.get_arguments())
                if k is None or k >= len(ps) or ps[k].type.kind == TK.LVALUEREFERENCE and not ps[k].type.get_pointee().is_const_qualified(): raise Refuse("a row handed on to be changed")
                x = fresh(src, "l"); o = st.extent.start.offset; ind = _indent_at(src, o)
                edits += [(o, o, f"std::vector<{T}> {x};\n{ind}topstack_get_row_{N}({r}, {idx}, {x});\n{ind}"), (lo, hi, x)]; continue
            raise Refuse(f"`{u.text(w)[:40] if w is not None else r}`")
        if q.kind == K.CALL_EXPR and q.referenced is not None and _mine(q.referenced, path) and any(_strip(x).hash == c.hash for x in q.get_arguments()): continue
        raise Refuse(f"`{u.text(q)[:40]}`")
    need = set(used)
    for h in used: need |= set(_NEEDS[h])
    at = max((m.end() for m in re.finditer(rb"^[ \t]*#[ \t]*include[^\n]*\n", src, re.M)), default=0)
    edits.append((at, at, _ROWS.format(N=N, T=T) + "".join(_FNS[h].format(N=N, T=T) for h in ("start", "size", "add", "last", "get") if h in need)))
    return edits

"""V78: small everyday forms.

    using Node = struct Node { ... };         struct Node { ... };
    using std::cout; ... cout << x            std::cout << x        (the checked file has no using-declaration that could change what a call means)
    vector<int>* b = new vector<int>[n];      vector<vector<int>> b(n);         (and list<int>, when it is used as a vector would be)
    *(a + i)                                  a[i]"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip, _body, _indent_at
from array_rewrites import Unit, _whole, fresh, refused

TK = cl.TypeKind


def tagged_aliases(path, flags):
    src = path.read_bytes()
    new, n = re.subn(rb"\b(?:using\s+(\w+)\s*=\s*|)(struct|class)\s+(\w+)\s*(?=\{)", lambda m: b"%s %s " % (m[2], m[3]) if m[1] and m[1] == m[3] else m[0], src)
    if new == src: return 0
    path.write_bytes(new)
    return 0 if refused(path, src, flags, "tagged_aliases") else 1


def using_names(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    ds = [m for m in re.finditer(rb"^[ \t]*using\s+std\s*::\s*(\w+)\s*;[ \t]*\n?", u.src, re.M)]
    if not ds: return 0
    names = {m[1].decode() for m in ds}; edits = [(m.start(), m.end(), "") for m in ds]
    for c, _ in _walk(u.tu.cursor):
        if not _mine(c, path) or c.kind not in (K.DECL_REF_EXPR, K.TEMPLATE_REF, K.TYPE_REF, K.OVERLOADED_DECL_REF): continue
        r = c.referenced
        if r is not None and r.kind != K.OVERLOADED_DECL_REF and _mine(r, path): continue
        a = c.location.offset; m = re.match(rb"\w+", u.src[a:])
        if not m or m[0].decode() not in names or any(s <= a < e for s, e, _ in edits if s != e): continue
        if re.search(rb"(?:::|\.|->)\s*$", u.src[max(0, a - 8):a]): continue
        edits.append((a, a, "std::"))
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "using_names") else len(ds)


def new_vectors(path, flags):
    n = 0; skip = set()
    while n < 10:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for v, p in _walk(u.tu.cursor):
            if v.kind not in (K.VAR_DECL, K.FIELD_DECL) or not _mine(v, path) or v.spelling in skip: continue
            t = v.type.get_canonical()
            e = t.get_pointee().get_canonical() if t.kind == TK.POINTER else None; ptrs = e is not None and v.kind == K.FIELD_DECL and e.kind == TK.POINTER and e.get_pointee().get_canonical().kind == TK.RECORD      # Node** table;
            if e is None or not ptrs and not re.match(r"std::(?:vector|list)<", e.spelling): continue
            el = re.sub(r"\s*\*\s*$", "", re.sub(rf"\s*\*\s*{v.spelling}\b.*", "", u.src[v.extent.start.offset:v.extent.end.offset].decode(errors="replace"), flags=re.S)); edits, ok, made = [], True, 0
            if "*" in el and not ptrs or v.kind == K.VAR_DECL and (p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1): continue
            NEW = r"new\s+(?:std\s*::\s*)?(?:vector|list)\s*<.*>\s*\[(.*)\]\s*(?:\(\s*\))?"
            if ptrs:
                el = re.sub(rf"\s*\*\s*{v.spelling}\b.*", "", u.src[v.extent.start.offset:v.extent.end.offset].decode(errors="replace"), flags=re.S)
                if el.count("*") != 1: continue
                NEW = r"new\s+(?:struct\s+)?\w+\s*\*\s*\[(.*)\]\s*(?:\(\s*\)|\{\s*\})?"
            if v.kind == K.VAR_DECL:
                m = re.fullmatch(rf".*?\*\s*{v.spelling}\s*=\s*{NEW}", u.src[v.extent.start.offset:v.extent.end.offset].decode(errors="replace").strip(), re.S)
                if not m: continue
                edits.append((v.extent.start.offset, v.extent.end.offset, f"std::vector<{el}> {v.spelling}({m[1]})")); made = 1
            else: edits.append((v.extent.start.offset, v.extent.end.offset, f"std::vector<{el}> {v.spelling}"))
            for x, q in _walk(u.tu.cursor):
                if x.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or x.referenced is None or x.referenced.canonical.hash != v.canonical.hash: continue
                w = u.up(x)
                if w is None: ok = False; break
                if w.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(w)[0]).hash == x.hash: continue
                if w.kind == K.CXX_DELETE_EXPR and u.is_stmt(w): edits.append((*_whole(u, w), "")); continue
                if w.kind == K.BINARY_OPERATOR and u.op(w) == "=" and _kids(w)[0].extent.start.offset == x.extent.start.offset and v.kind == K.FIELD_DECL:
                    m = re.fullmatch(NEW, u.text(_kids(w)[1]).strip(), re.S)
                    if m: edits.append((w.extent.start.offset, w.extent.end.offset, f"{u.text(x)}.resize({m[1]})" if not ptrs else f"for (int topstack_n{v.spelling} = 0; topstack_n{v.spelling} < static_cast<int>({m[1]}); topstack_n{v.spelling}++) {{ {u.text(x)}.push_back(nullptr); }}")); made += 1; continue
                ok = False; break
            if not ok or made != 1: continue
            hit = v.spelling; break
        if hit is None: return n
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "new_vectors"): skip.add(hit); continue
        n += 1
    return n


def list_vectors(path, flags):
    """std::list of values, nested in a vector or not, whose uses a vector has too (push_back, size, empty, front, back, clear, a range-for), and
    remove(x), which becomes the erase-remove a vector takes."""
    src = path.read_bytes()
    if not re.search(rb"\blist\s*<", src): return 0
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if c.kind == K.CALL_EXPR and _kids(c) and _kids(c)[0].kind == K.MEMBER_REF_EXPR and _kids(_kids(c)[0]):
            o = _kids(_kids(c)[0])[0]
            if not re.match(r"(?:const )?std::list<", o.type.get_canonical().spelling): continue
            if c.spelling == "remove" and u.is_stmt(c):
                t = u.text(o); a = u.text(list(c.get_arguments())[0]); edits.append((c.extent.start.offset, c.extent.end.offset, f"{t}.erase(std::remove({t}.begin(), {t}.end(), {a}), {t}.end())")); continue
            if c.spelling not in ("push_back", "size", "empty", "front", "back", "clear", "emplace_back", "pop_back", "resize"): return 0
        if c.kind == K.VAR_DECL and re.search(r"_List_(?:const_)?iterator", c.type.get_canonical().spelling) and not c.spelling.startswith("__"): return 0
        if c.kind in (K.CALL_EXPR,) and c.spelling in ("splice", "merge", "sort"): return 0
    for m in re.finditer(rb"(?:\bstd\s*::\s*)?\blist\s*<", src): edits.append((m.start(), m.end(), "std::vector<"))
    _apply(path, src, sorted(edits)); t = path.read_bytes()
    add = b"".join(b"#include <%s>\n" % h for h in (b"vector", b"algorithm") if b"<%s>" % h not in t); path.write_bytes(add + t)
    return 0 if refused(path, src, flags, "list_vectors") else 1


def plain_parens(path, flags):
    """`(p->next)->prev` and `(h->a)[i]` lose the parentheses round a name; `scanf("%d", a + i)` says `&a[i]`; `*h->a` says `h->a[0]`."""
    done = 0
    for _ in range(4):
        u = Unit(path, flags); edits = []; end = -1
        if u.errs: return done
        num = lambda t: t.kind == TK.POINTER and t.get_pointee().get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.FLOAT, TK.DOUBLE, TK.SHORT, TK.LONGLONG, TK.ULONGLONG)
        for c, p in _walk(u.tu.cursor):
            a, b = c.extent.start.offset, c.extent.end.offset
            if not _mine(c, path) or a < end: continue
            if c.kind == K.PAREN_EXPR and len(_kids(c)) == 1 and _kids(c)[0].kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and u.src[a:a + 1] == b"(" and u.src[b - 1:b] == b")":
                if p is not None and p.kind == K.CXX_UNARY_EXPR: continue                      # sizeof (x)
                edits += [(a, a + 1, " " if re.match(rb"\w", u.src[a - 1:a]) else ""), (b - 1, b, "")]; end = b; continue
            if c.kind == K.BINARY_OPERATOR and u.op(c) == "+" and num(c.type.get_canonical()) and p is not None and u.up(c) is not None and u.up(c).kind == K.CALL_EXPR and u.up(c).spelling == "scanf":
                l, r = _kids(c)
                if _strip(l).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): edits.append((a, b, f"&{u.text(l)}[{u.text(r)}]")); end = b; continue
            if c.kind == K.UNARY_OPERATOR and re.match(r"\*\s*\w", u.text(c)) and _strip(_kids(c)[0]).kind == K.MEMBER_REF_EXPR and num(_strip(_kids(c)[0]).type.get_canonical()): edits.append((a, b, f"{u.text(_kids(c)[0])}[0]")); end = b
        if not edits: return done
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "plain_parens"): return done
        done += len(edits)
    return done


def star_index(path, flags):
    n = 0
    while n < 60:
        u = Unit(path, flags); edits = []; end = -1
        if u.errs: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.UNARY_OPERATOR or not _mine(c, path) or not u.text(c).startswith("*") or c.extent.start.offset < end: continue
            b = _strip(_kids(c)[0])
            if b.kind != K.BINARY_OPERATOR or u.op(b) != "+": continue
            l, r = _kids(b)
            if _strip(l).type.get_canonical().kind not in (TK.POINTER, TK.CONSTANTARRAY, TK.INCOMPLETEARRAY) or _strip(l).kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): continue
            edits.append((c.extent.start.offset, c.extent.end.offset, f"{u.text(l)}[{u.text(r)}]")); end = c.extent.end.offset
        if not edits: return n
        _apply(path, u.src, edits)
        if refused(path, u.src, flags, "star_index"): return n
        n += len(edits)
    return n


def inner_using(path, flags):
    """`using namespace std;` inside a function goes to the top of the file, where qualify_std writes out what it brought in."""
    src = path.read_bytes(); m = list(re.finditer(rb"(?<=[;{}])\s*using\s+namespace\s+std\s*;", src))
    m = [x for x in m if src[:x.start()].count(b"{") > src[:x.start()].count(b"}")]
    if not m: return 0
    new = re.sub(rb"(?<=[;{}])\s*using\s+namespace\s+std\s*;", lambda x: b"" if any(x.start() == y.start() for y in m) else x[0], src)
    if not re.search(rb"^\s*using\s+namespace\s+std\s*;", new, re.M):
        ms = [x.end() for x in re.finditer(rb"^[ \t]*#[ \t]*include[^\n]*\n", new, re.M)]; a = ms[-1] if ms else 0
        new = new[:a] + b"using namespace std;\n" + new[a:]
    path.write_bytes(new)
    return 0 if refused(path, src, flags, "inner_using") else 1


def assign_ifs(path, flags):
    """`if (c = e) ...` and `if ((p = e) != 0) ...`: `{ c = e; if (c) ... }`."""
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.IF_STMT or not _mine(c, path) or c.extent.start.offset in skip: continue
            h = _strip(_kids(c)[0]); a = h
            if h.kind == K.BINARY_OPERATOR and u.op(h) in ("==", "!=", "<", ">", "<=", ">="): a = _strip(_kids(h)[0])
            if a.kind != K.BINARY_OPERATOR or u.op(a) != "=" or _strip(_kids(a)[0]).kind != K.DECL_REF_EXPR: continue
            if a.hash != h.hash and any(x.kind in (K.CALL_EXPR, K.UNARY_OPERATOR) for x, _ in _walk(_kids(h)[1])): continue
            x = _kids(h)[0] if a.hash != h.hash else _kids(c)[0]; e = _whole(u, c)[1]
            hit = [(c.extent.start.offset, c.extent.start.offset, f"{{ {u.text(a)}; "), (x.extent.start.offset, x.extent.end.offset, u.text(_kids(a)[0])), (e, e, " }")]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "assign_ifs"): skip.add(c.extent.start.offset); continue
        n += 1
    return n


def shown_choices(path, flags):
    """`printf("%s\\n", c ? "yes" : "no");`: `if (c) { printf("yes\\n"); } else { printf("no\\n"); }`."""
    from everyday import _SPEC
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, p in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling not in ("printf", "puts") or not _mine(c, path) or c.extent.start.offset in skip: continue
            st = u.up(c)
            if st is None or st.kind not in (K.COMPOUND_STMT, K.IF_STMT, K.FOR_STMT, K.WHILE_STMT): continue
            a = list(c.get_arguments()); f = u.text(a[0]).strip() if a else ""
            if c.spelling == "puts": f = '"%s\\n"'
            args = a[1:] if c.spelling == "printf" else a
            i = next((i for i, x in enumerate(args) if _strip(x).kind == K.CONDITIONAL_OPERATOR and all(re.fullmatch(r'"(?:\\.|[^"\\])*"', u.text(z).strip()) for z in _kids(_strip(x))[1:])), None)
            specs = [m for m in _SPEC.finditer(f) if m[0] != "%%"]
            if i is None or not re.fullmatch(r'"(?:\\.|[^"\\])*"', f) or len(specs) != len(args) or specs[i][0] != "%s": continue
            k, x, y = _kids(_strip(args[i])); rest = [u.text(z) for j, z in enumerate(args) if j != i]
            show = lambda t: f"printf({f[:specs[i].start()]}{u.text(t).strip()[1:-1].replace('%', '%%')}{f[specs[i].end():]}{''.join(', ' + r for r in rest)});"
            lo, hi = _whole(u, c); hit = [(lo, hi, f"if ({u.text(k)}) {{ {show(x)} }} else {{ {show(y)} }}")]
            if st.kind != K.COMPOUND_STMT: hit = [(lo, hi, "{ " + hit[0][2] + " }")]
            break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "shown_choices"): skip.add(c.extent.start.offset); continue
        n += 1
    return n


def uncaught(path, flags):
    """`throw e;` in a program that catches nothing ends it, as std::abort() does."""
    src = path.read_bytes()
    if re.search(rb"\b(?:catch|try|noexcept|set_terminate|exception_ptr)\b", re.sub(rb"//[^\n]*|/\*.*?\*/", b"", src, flags=re.S)) or not re.search(rb"\bthrow\b", src): return 0
    u = Unit(path, flags); edits = []
    if u.errs: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind == K.CXX_THROW_EXPR and _mine(c, path) and u.up(c) is not None and u.up(c).kind in (K.COMPOUND_STMT, K.IF_STMT, K.FOR_STMT, K.WHILE_STMT, K.CASE_STMT, K.DEFAULT_STMT):
            if any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) and x.referenced.kind == K.FUNCTION_DECL for x, _ in _walk(c)): continue        # (it might print)
            edits.append((c.extent.start.offset, c.extent.end.offset, "std::abort()"))
    if not edits: return 0
    if b"<cstdlib>" not in src: edits.append((0, 0, "#include <cstdlib>\n"))
    _apply(path, src, sorted(edits))
    return 0 if refused(path, src, flags, "uncaught") else len(edits)


def shown_ranges(path, flags):
    """`std::copy(v.begin(), v.end(), std::ostream_iterator<int>(std::cout, " "));`, and the std::ranges form, print with a loop."""
    u = Unit(path, flags); edits = []
    if u.errs or b"ostream_iterator" not in u.src: return 0
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.CALL_EXPR, K.UNEXPOSED_EXPR) or not _mine(c, path): continue
        t = u.text(c).strip()
        m = re.fullmatch(r"(?:std\s*::\s*)?(?:ranges\s*::\s*)?copy\s*\(\s*(?:(?P<v>[\w.]+?(?:\[[^\[\]]*\])*)\.c?begin\(\)\s*,\s*(?P=v)\.c?end\(\)|(?:std\s*::\s*)?begin\(\s*(?P<w>[\w.]+(?:\[[^\[\]]*\])*)\s*\)\s*,\s*(?:std\s*::\s*)?end\(\s*(?P=w)\s*\)|(?P<r>[\w.]+(?:\[[^\[\]]*\])*))\s*,\s*(?:std\s*::\s*)?ostream_iterator\s*<\s*[\w:\s]+\s*>\s*[({]\s*((?:std\s*::\s*)?cout)\s*(?:,\s*(\"(?:\\.|[^\"\\])*\"))?\s*[)}]\s*\)", t)
        if not m or (c.extent.start.offset, c.extent.end.offset) in [(a, b) for a, b, _ in edits]: continue
        q = u.up(c)
        if q is None or q.kind not in (K.COMPOUND_STMT, K.IF_STMT, K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT): continue
        v = m["v"] or m["w"] or m["r"]; edits.append((c.extent.start.offset, c.extent.end.offset, f"for (const auto& shown_x : {v}) {m[4]} << shown_x" + (f" << {m[5]}" if m[5] else "")))
    if not edits: return 0
    _apply(path, u.src, sorted(set(edits)))
    return 0 if refused(path, u.src, flags, "shown_ranges") else len(edits)


def brace_strings(path, flags):
    """`std::string s { a + b };` is `std::string s = a + b;`."""
    src = path.read_bytes(); t = src.decode(errors="surrogateescape")
    new = re.sub(r"\b(std::string\s+\w+)\s*\{\s*([^{};,]+?)\s*\}\s*;", lambda m: m[0] if re.fullmatch(r"'.*'|\d+", m[2]) else f"{m[1]} = {m[2]};", t)
    new = re.sub(r'\b(std::string\s+\w+)\s*\(\s*("(?:\\.|[^"\\])*"|\w+\s*\+[^(){};]+?)\s*\)\s*;', r"\1 = \2;", new)
    if new == t: return 0
    path.write_bytes(new.encode(errors="surrogateescape"))
    return 0 if refused(path, src, flags, "brace_strings") else 1


def field_deletes(path, flags):
    """`heap_delete(p->left);` frees a pointer that has been read into a variable."""
    n = 0
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs or b"heap_delete" not in u.src: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "heap_delete" or not _mine(c, path) or not u.is_stmt(c): continue
            a = _strip(list(c.get_arguments())[0])
            if a.kind != K.MEMBER_REF_EXPR or a.type.get_canonical().kind != TK.POINTER: continue
            T = a.type.get_canonical().get_pointee().spelling.replace("(anonymous namespace)::", ""); t = fresh(u.src, "gone"); s = c.extent.start.offset
            hit = [(s, s, f"{T}* {t} = {u.text(a)};\n{_indent_at(u.src, s)}"), (a.extent.start.offset, a.extent.end.offset, t)]; break
        if hit is None: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "field_deletes"): return n
        n += 1
    return n


def remade_params(path, flags):
    """`Heap* create(Heap* h) { h = malloc(...); ... return h; }`: a parameter whose value is never read is a variable of the function's own."""
    n = 0; skip = set()
    while n < 10:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for f in u.fns:
            if f.kind != K.FUNCTION_DECL or f.spelling == "main": continue
            ks = _kids(_body(f)) if _body(f) is not None else []
            if not ks: continue
            s = _strip(ks[0]); q = None
            if s.kind == K.BINARY_OPERATOR and u.op(s) == "=" and _strip(_kids(s)[0]).kind == K.DECL_REF_EXPR: q = next(((i, p) for i, p in enumerate(f.get_arguments()) if _strip(_kids(s)[0]).referenced is not None and p.hash == _strip(_kids(s)[0]).referenced.hash), None)
            if q is None or (f.spelling, q[0]) in skip or q[1].type.kind == TK.LVALUEREFERENCE or any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == q[1].hash for x, _ in _walk(_kids(s)[1])): continue
            i, p = q; edits = []; ok = True
            def drop(xs, after):                                      # the i-th of a list, with a comma
                x = xs[i]; a, b = x.extent.start.offset, x.extent.end.offset
                if i + 1 < len(xs): return a, xs[i + 1].extent.start.offset, ""
                return (xs[i - 1].extent.end.offset if i else a), b, ""
            for d, _ in _walk(u.tu.cursor):
                if d.kind == K.FUNCTION_DECL and _mine(d, path) and d.canonical.hash == f.canonical.hash: edits.append(drop(list(d.get_arguments()), None))
                if d.kind == K.CALL_EXPR and d.referenced is not None and d.referenced.canonical.hash == f.canonical.hash:
                    xs = list(d.get_arguments())
                    if i >= len(xs) or any(z.kind in (K.CALL_EXPR, K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and not re.match(r"[-&*!]", u.text(z)) for z, _ in _walk(xs[i])): ok = False; break
                    edits.append(drop(xs, None))
            if not ok: skip.add((f.spelling, i)); continue
            a = ks[0].extent.start.offset; edits.append((a, a, f"{p.type.spelling} ")); hit = (f.spelling, i); break
        if hit is None: return n
        _apply(path, u.src, sorted(set(edits)))
        if refused(path, u.src, flags, "remade_params"): skip.add(hit); continue
        n += 1
    return n

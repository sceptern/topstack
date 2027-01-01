"""V78: std::sort and std::stable_sort of a vector of structs, strings or numbers, with or without a comparison of its own.

    std::sort(v.begin(), v.end(), [](const P& a, const P& b) { return a.age < b.age; });      topstack_sort_1(v, static_cast<int>(v.size()));

The functions are written into the program as ordinary code over std::vector, and the other rules convert them like the rest of it.
Items that compare equal have to come out in the order std::sort leaves them in, which depends on how it works: so this is libstdc++'s
own algorithm, step for step (quicksort by the median of three down to 16 items, then one insertion sort), with the loops' ends tested. Only the
heap sort it falls back on after 2 log2(n) bad splits differs, and only in that order. stable_sort is a merge sort."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _mine, _body
from array_rewrites import Unit, _whole, refused, _range

TK = cl.TypeKind

SORT = """static bool topstack_less_@(const {T}& {a}, const {T}& {b}) {{ {body} }}
static void topstack_insert_@(std::vector<{T}>& v, int at) {{
    {T} x = v[at];
    int i = at;
    while (i > 0) {{
        {T} y = v[i - 1];
        bool c = topstack_less_@(x, y);
        if (!c) {{ break; }}
        v[i] = y;
        i = i - 1;
    }}
    v[i] = x;
}}
"""
QUICK = """static void topstack_swap_@(std::vector<{T}>& v, int i, int j) {{ {T} x = v[i]; {T} y = v[j]; v[i] = y; v[j] = x; }}
static int topstack_split_@(std::vector<{T}>& v, int lo, int hi) {{
    int m = lo + (hi - lo) / 2;
    {T} p = v[lo + 1];
    {T} q = v[m];
    {T} r = v[hi - 1];
    bool pq = topstack_less_@(p, q);
    bool pr = topstack_less_@(p, r);
    bool qr = topstack_less_@(q, r);
    int best = m;
    if (pq) {{ if (!qr) {{ if (pr) {{ best = hi - 1; }} else {{ best = lo + 1; }} }} }}
    else {{ if (pr) {{ best = lo + 1; }} else {{ if (qr) {{ best = hi - 1; }} }} }}
    topstack_swap_@(v, lo, best);
    {T} pivot = v[lo];
    int f = lo + 1;
    int l = hi;
    while (true) {{
        while (f < hi) {{ {T} x = v[f]; bool c = topstack_less_@(x, pivot); if (!c) {{ break; }} f = f + 1; }}
        l = l - 1;
        while (l > lo) {{ {T} x = v[l]; bool c = topstack_less_@(pivot, x); if (!c) {{ break; }} l = l - 1; }}
        if (!(f < l)) {{ break; }}
        topstack_swap_@(v, f, l);
        f = f + 1;
    }}
    return f;
}}
static void topstack_sift_@(std::vector<{T}>& v, int lo, int at, int n) {{
    int r = at;
    while (r < n / 2) {{
        int c = r * 2 + 1;
        if (c + 1 < n) {{ {T} x = v[lo + c]; {T} y = v[lo + c + 1]; bool k = topstack_less_@(x, y); if (k) {{ c = c + 1; }} }}
        {T} x = v[lo + r]; {T} y = v[lo + c];
        bool k = topstack_less_@(x, y);
        if (!k) {{ return; }}
        topstack_swap_@(v, lo + r, lo + c);
        r = c;
    }}
}}
static void topstack_part_@(std::vector<{T}>& v, int from, int to, int depth) {{
    int lo = from; int hi = to; int d = depth;
    while (hi - lo > 16) {{
        if (d <= 0) {{
            int n = hi - lo;
            int i = n / 2 - 1;
            while (i >= 0) {{ topstack_sift_@(v, lo, i, n); i = i - 1; }}
            int e = n - 1;
            while (e > 0) {{ topstack_swap_@(v, lo, lo + e); topstack_sift_@(v, lo, 0, e); e = e - 1; }}
            return;
        }}
        d = d - 1;
        int cut = topstack_split_@(v, lo, hi);
        topstack_part_@(v, cut, hi, d);
        hi = cut;
    }}
}}
static void topstack_sort_@(std::vector<{T}>& v, int n) {{
    int d = 0; int k = n;
    while (k > 1) {{ k = k / 2; d = d + 2; }}
    topstack_part_@(v, 0, n, d);
    int i = 1;
    while (i < n) {{ topstack_insert_@(v, i); i = i + 1; }}
}}
"""
STABLE = """static void topstack_sort_@(std::vector<{T}>& v, int n) {{
    std::vector<{T}> w;
    int w1 = 1;
    while (w1 < n) {{
        w.clear();
        int lo = 0;
        while (lo < n) {{
            int m = n; if (w1 < n - lo) {{ m = lo + w1; }}
            int hi = n; if (w1 < n - m) {{ hi = m + w1; }}
            int i = lo; int j = m;
            while (true) {{
                if (i < m) {{
                    {T} y = v[i];
                    bool right = false;
                    if (j < hi) {{ {T} x = v[j]; right = topstack_less_@(x, y); if (right) {{ w.push_back(x); j = j + 1; }} }}
                    if (!right) {{ w.push_back(y); i = i + 1; }}
                }} else {{
                    if (j >= hi) {{ break; }}
                    {T} z = v[j]; w.push_back(z); j = j + 1;
                }}
            }}
            lo = hi;
        }}
        int k = 0;
        while (k < n && k < static_cast<int>(w.size())) {{ v[k] = w[k]; k = k + 1; }}
        if (w1 > n / 2) {{ break; }}
        w1 = w1 * 2;
    }}
}}
"""
_N = [0]


def _elem(t):
    t = t.get_canonical()
    if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
    if not re.sub(r"^const ", "", t.spelling).startswith("std::vector<"): return None
    return t.get_template_argument_type(0)


def sorts(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags)
        if u.errs or b"sort" not in u.src: return n
        hit = None
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling not in ("sort", "stable_sort") or not _mine(c, path) or c.extent.start.offset in skip or not u.is_stmt(c) or c.referenced is None or _mine(c.referenced, path): continue
            hit = _one(u, c, path)
            if hit: break
            skip.add(c.extent.start.offset)
        if not hit: return n + (_spare_less(path, flags) if n else 0)
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "sorts"): skip.add(c.extent.start.offset); continue
        n += 1
    return n


def _spare_less(path, flags):
    """An `operator<` that only the sort used goes: the struct is then one of plain fields."""
    u = Unit(path, flags); n = 0
    if u.errs: return 0
    for k in [k for k in u.fns if k.spelling == "operator<" and k.kind in (K.CXX_METHOD, K.FUNCTION_DECL)][::-1]:
        now = path.read_bytes(); a, b = k.extent.start.offset, k.extent.end.offset
        path.write_bytes(now[:a] + now[b:])
        if Unit(path, flags).errs: path.write_bytes(now)
        else: n += 1
    return n


def _one(u, c, path):
    a = list(c.get_arguments())
    if len(a) not in (2, 3): return None
    r = _range(u, a[0], a[1])
    if r is None: return None
    o = next((x for x, _ in _walk(a[0]) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _elem(x.type) is not None), None)
    if o is None: return None
    e = _elem(o.type); T = e.spelling; ec = e.get_canonical(); num = ec.kind not in (TK.RECORD, TK.POINTER)
    if ec.kind == TK.POINTER or re.search(r"[<(]", T.replace("std::basic_string<char>", "")) and not T.startswith("std::basic_string"): return None
    if T.startswith("std::basic_string") or ec.spelling.startswith("std::basic_string<char>"): T = "std::string"
    x, y, body = "a", "b", None; caught = []
    if len(a) == 2:
        if num: return None                                                  # vectors_to_bufs has the short form
        body = "return a < b;"
        if ec.kind == TK.RECORD and T != "std::string":
            d = ec.get_declaration(); op = next((k for k, _ in _walk(u.tu.cursor) if k.kind in (K.CXX_METHOD, K.FUNCTION_DECL) and k.spelling == "operator<" and k.is_definition() and _mine(k, path)), None)
            if op is None: return None
            b, ps = u.text(_body(op)).strip()[1:-1].strip(), [p.spelling for p in op.get_arguments()]
            if op.kind == K.CXX_METHOD:
                if len(ps) != 1: return None
                fs = [k.spelling for k in _kids(d) if k.kind == K.FIELD_DECL]
                b = re.sub(rf"(?<![\w.>])({'|'.join(map(re.escape, fs))})\b", r"topstack_self.\1", b.replace("this->", "")); x, y = "topstack_self", ps[0]
            elif len(ps) == 2: x, y = ps
            else: return None
            body = b
    else:
        t = u.text(a[2]).strip()
        g = re.fullmatch(r"std::(greater|less)\s*<[^()]*>\s*(?:\(\)|\{\})", t)
        if g:
            if num: return None
            body = "return b < a;" if g[1] == "greater" else "return a < b;"
        else:
            f = next((k for k, _ in _walk(a[2]) if k.kind == K.LAMBDA_EXPR), None)
            if f is not None:
                caught = _caught(u, f, o)
                if caught is None: return None
                m = re.match(r"\[[^\]]*\]\s*\(\s*([^()]*?)\s*\)\s*(?:->\s*bool\s*)?\{(.*)\}\s*$", u.text(f), re.S)
                if not m: return None
                ps = [p.strip() for p in m[1].split(",")]
                if len(ps) != 2: return None
                x, y = (re.search(r"(\w+)$", p)[1] for p in ps); body = m[2].strip()
            else:
                q = _strip(a[2])
                while q.kind in (K.UNEXPOSED_EXPR, K.UNARY_OPERATOR) and _kids(q): q = _strip(_kids(q)[0])
                if q.kind != K.DECL_REF_EXPR or q.referenced is None or q.referenced.kind != K.FUNCTION_DECL or not _mine(q.referenced, path): return None
                body = f"return {q.spelling}(a, b);"
        if x == y or "return" not in body: return None
        from container_forms import _quiet                                 # V100: one that asks or prints would be called for other pairs
        z = next((k for k, _ in _walk(a[2]) if k.kind == K.LAMBDA_EXPR), None)
        if z is not None: z = next((k for k in _kids(z) if k.kind == K.COMPOUND_STMT), None)
        elif not g: z = _body(u.defs[q.referenced.canonical.hash]) if q.referenced.canonical.hash in u.defs else None
        if not g and (z is None or not _quiet(u, z, 3)): return None
    v, n = r; n = f"static_cast<int>({v}.size())" if n is None else f"static_cast<int>({n})"
    _N[0] += 1; k = str(_N[0]); fill = lambda z: z.format(T=T, a=x, b=y, body=" ".join(body.split())).replace("@", k)
    text = fill(SORT.split("static void topstack_insert_@")[0] + STABLE) if c.spelling == "stable_sort" else fill(SORT + QUICK)
    if caught: text = _with_caught(text, k, caught)
    f = u.fn(c)
    while f is not None and f.semantic_parent is not None and f.semantic_parent.kind in (K.CLASS_DECL, K.STRUCT_DECL): f = f.semantic_parent      # a method: before its class
    if f is None: return None
    at = f.extent.start.offset
    while at > 0 and u.src[at - 1:at] != b"\n": at -= 1
    s0, s1 = _whole(u, c)
    if at > s0: return None
    return sorted([(at, at, text + "\n"), (s0, s1, f"topstack_sort_{k}({v}, {n}{''.join(', ' + z for _, z in caught)});")])


def _caught(u, f, o):
    """V102: [(its type as a parameter, its name)] of the locals around it that the lambda f reads; None when one has no form as a parameter,
    or is the vector o that is being sorted."""
    head = re.match(r"\[([^\]]*)\]", u.text(f))
    if head is None or re.search(r"\bthis\b|=.*=|\w\s*=", head[1]): return None
    a, b = f.extent.start.offset, f.extent.end.offset; got = {}
    for x, _ in _walk(f):
        if x.kind == K.CXX_THIS_EXPR or x.kind == K.MEMBER_REF_EXPR and not _kids(x): return None                      # a field of the object around it
        if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.kind not in (K.VAR_DECL, K.PARM_DECL): continue
        d = x.referenced
        if a <= d.location.offset < b or u.fn(d) is None or d.spelling in got: continue
        if o.referenced is not None and d.canonical.hash == o.referenced.canonical.hash: return None
        t = d.type.get_canonical()
        if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
        s = re.sub(r"^const ", "", t.spelling)
        if t.kind not in (TK.RECORD, TK.POINTER, TK.CONSTANTARRAY, TK.UNEXPOSED, TK.INCOMPLETEARRAY, TK.VARIABLEARRAY): got[d.spelling] = s
        elif s.startswith("std::basic_string<char>"): got[d.spelling] = "const std::string&"
        elif s.startswith("std::vector<"):
            e = t.get_template_argument_type(0).get_canonical().spelling
            if e.startswith("std::basic_string<char>"): e = "std::string"
            elif re.search(r"[<(*]", e): return None
            got[d.spelling] = f"const std::vector<{e}>&"
        else: return None
    return [(t, n) for n, t in got.items()]


def _with_caught(text, k, caught):
    """The functions of a sort hand what the comparison reads on to it."""
    from certify_rewrites import _match_paren
    out, at = "", 0
    for m in re.finditer(rf"topstack_(less|insert|split|sift|part|sort)_{k}\(", text):
        e = _match_paren(text, m.end() - 1) - 1; line = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
        made = re.fullmatch(r"static (?:bool|void|int) ", line) is not None
        out += text[at:e] + "".join(f", {t} {'' if m[1] == 'less' else 'topstack_'}{n}" if made else f", topstack_{n}" for t, n in caught); at = e
    return out + text[at:]

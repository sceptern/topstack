"""V75: std::map and std::set as sorted vectors.

`std::map<K, V> m` becomes a std::vector of `struct { K key; V val; }` kept in key order, `std::set<K>` a vector of
keys, with a binary search and an insert written out beside them. Going through one visits the same elements in the
same order as before. An insert in the middle moves what is behind it, so a large map that keeps getting new
keys is slower than it was; a lookup is not. std::unordered_map and std::unordered_set go the same way when the program
never goes through them (their order would show) and map_bufs has no form for them.

The later passes turn the vectors into GrowBufs and the helpers are checked like the program's own code.
"""
import re, sys
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _strip, _apply, _semi_end, _indent_at, _body, _mine, _scalar
from array_rewrites import Unit, in_order, refused, fresh, nid, _whole, DEBUG, _plain_struct

from flow import held
from moving_tables import Moves

TK = cl.TypeKind
KIND = re.compile(r"^(?:const )?std::(map|set|unordered_map|unordered_set)<")


class Refuse(Exception): pass


def _kind(t):
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    if held(t): return None
    m = KIND.match(t.get_canonical().spelling)
    return m[1] if m else None


def _value_struct(d, path):
    """V102: numbers and texts (and structs of them), made without arguments: with texts in it too, one is a value like any other."""
    if _plain_struct(d.type): return True
    if any(k.kind in (K.CXX_BASE_SPECIFIER, K.DESTRUCTOR) or k.kind == K.CXX_METHOD and k.is_virtual_method() for k in _kids(d)): return False
    news = [k for k in _kids(d) if k.kind == K.CONSTRUCTOR]
    if news and not any(not list(k.get_arguments()) for k in news): return False
    for k in _kids(d):
        if k.kind != K.FIELD_DECL: continue
        t = k.type.get_canonical(); e = t.get_declaration()
        if _scalar(t) or t.spelling.startswith("std::basic_string<char") or t.kind == TK.ENUM: continue
        if t.kind != TK.RECORD or e is None or not _mine(e, path) or not _value_struct(e, path): return False
    return True


_AT = """// where k is, or would go, in the order of the keys
static int topstack_at_{N}(const std::vector<{E}>& m, {P} k) {{
    int lo = 0;
    int hi = static_cast<int>(m.size());
    while (lo < hi) {{
        int mid = lo + (hi - lo) / 2;
        if (m[mid]{key} < k) {{ lo = mid + 1; }} else {{ hi = mid; }}
    }}
    return lo;
}}
"""
_HAS = """static bool topstack_has_{N}(const std::vector<{E}>& m, {P} k) {{
    int i = topstack_at_{N}(m, k);
    if (i < static_cast<int>(m.size())) {{ return !(k < m[i]{key}); }}
    return false;
}}
"""
_FIND = """static int topstack_find_{N}(const std::vector<{E}>& m, {P} k) {{
    int i = topstack_at_{N}(m, k);
    int n = static_cast<int>(m.size());
    if (i < n) {{
        if (k < m[i]{key}) return n;
    }}
    return i;
}}
"""
_SLOT = """// the place of k, made if there is none
static int topstack_slot_{N}(std::vector<{E}>& m, {P} k) {{
    int i = topstack_at_{N}(m, k);
    int n = static_cast<int>(m.size());
    if (i < n) {{
        if (!(k < m[i]{key})) return i;
    }}
    m.push_back({new});
    int j = n;
    while (j > i) {{
        {move_up}
        j = j - 1;
    }}
    {set}
    return i;
}}
"""
_READ = """// what m[k] holds, as a copy (k is made if there is none)
static {V1} topstack_read_{N}(std::vector<{E}>& m, {P} k) {{
    int i = topstack_slot_{N}(m, k);
    return m[i].val;
}}
"""
_PUT = """static void topstack_put_{N}(std::vector<{E}>& m, {P} k, {Q} v) {{
    int i = topstack_slot_{N}(m, k);
    m[i].val = v;
}}
"""
_ADD = """static void topstack_add_{N}(std::vector<{E}>& m, {P} k{V}) {{
    bool there = topstack_has_{N}(m, k);
    if (!there) {{ {do} }}
}}
"""
_GET = """// m.at(k): stops the program where there is no k, as an exception nobody catches does
static {V1} topstack_get_{N}(const std::vector<{E}>& m, {P} k) {{
    int i = topstack_find_{N}(m, k);
    if (i >= static_cast<int>(m.size())) std::abort();
    return m[i].val;
}}
"""
_REMOVE = """static void topstack_remove_{N}(std::vector<{E}>& m, {P} k) {{
    int i = topstack_find_{N}(m, k);
    int n = static_cast<int>(m.size());
    if (i >= n) return;
    int j = i + 1;
    while (j < n) {{
        {move_down}
        j = j + 1;
    }}
    m.pop_back();
}}
"""


def ordered(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    ks = sorted({_kind(c.type) for c, _ in _walk(u.tu.cursor) if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(c, path) and _kind(c.type)})
    done = 0
    for k in ks:
        try: edits = _convert(u, path, k)
        except Refuse as e:
            if DEBUG: print(f"    [ordered] std::{k}: {e}", file=sys.stderr)
            continue
        if not edits: continue
        was = u.src; _apply(path, was, in_order(edits))
        if refused(path, was, flags, "ordered"): continue
        if not done: print("  note: a map or set became a vector kept in order. A large one filled in random order gets much slower (from about 20,000 keys)")
        done += 1; u = Unit(path, flags)
    return done


def _alone(u, c):
    """c is a whole statement, in a block or as the body of an if or a loop."""
    q = u.up(c)
    return u.is_stmt(c) or q is not None and q.kind in (K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT, K.IF_STMT, K.CASE_STMT, K.DEFAULT_STMT) and u.src[_semi_end(u.src, c.extent.end.offset) - 1:_semi_end(u.src, c.extent.end.offset)] == b";" and \
        any(k.extent.start.offset == c.extent.start.offset and k.extent.end.offset == c.extent.end.offset for k in _kids(q)[1:])


def _convert(u, path, kd):
    src, ismap = u.src, "map" in kd
    text = src.decode("latin-1")
    code = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|#[^\n]*', lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)
    for t in u.templates:
        if re.search(rf"(?<!\w){kd}\s*<", u.text(t)): raise Refuse("in a template")
    # the types, as the program writes them
    types, edits, kinds = {}, [], {}
    for m in re.finditer(rf"(?<![\w:])(?:std::)?{kd}\s*<", code):
        d, j = 1, m.end()
        while d and j < len(code): d += {"<": 1, ">": -1}.get(code[j], 0); j += 1
        a = [re.sub(r"\bstd::", "", re.sub(r"\s+", " ", x)).strip() for x in cr._split_top(code[m.end():j - 1])]
        if len(a) != (2 if ismap else 1): raise Refuse("an order or allocator of its own")
        if re.match(r"\s*::", code[j:]): 
            if not re.match(r"\s*::\s*(const_)?iterator\b", code[j:]): raise Refuse("a type inside it")
        types.setdefault(tuple(a), []).append((m.start(), j))
    if not types: raise Refuse("no type written")
    scal = r"(?:unsigned |signed |long |short )*(?:int|char|long|short|unsigned|double|float|bool|size_t|u?int\d+_t)"
    info = {}
    for a in types:
        T = []
        for x in a:
            if re.fullmatch(scal, x): T.append((x, x, {"double": "0.0", "float": "0.0f", "bool": "false", "char": "'\\0'"}.get(x, "0")))
            elif x == "string": T.append(("std::string", "const std::string&", '""'))
            else:
                d = next((c for c, _ in _walk(u.tu.cursor) if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and c.spelling == x and _mine(c, path)), None)
                if d is None or a.index(x) == 0 or not _value_struct(d, path) or not ismap: raise Refuse(f"of `{x}`")
                T.append((x, f"const {x}&", x + "{}"))
        N = "_".join(re.sub(r"\W+", "_", x) for x in a)
        info[a] = (N, T)
    def of(t):
        """The converted type behind a clang type."""
        t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t; c = t.get_canonical()
        want = [c.get_template_argument_type(i).get_canonical().spelling for i in range(2 if ismap else 1)]
        want = ["std::string" if w.startswith("std::basic_string<char") else w for w in want]
        for a, (N, T) in info.items():
            can = [{"size_t": "unsigned long", "int64_t": "long", "uint64_t": "unsigned long", "int32_t": "int", "uint32_t": "unsigned int", "unsigned": "unsigned int", "uint8_t": "unsigned char", "int8_t": "signed char", "uint16_t": "unsigned short", "int16_t": "short", "long int": "long"}.get(re.sub(r"^std::", "", x[0]), x[0]) for x in T]
            if can == want: return N, T
        raise Refuse(f"of {want}")
    used, walked = {}, False
    def use(N, *h): used.setdefault(N, set()).update(h)
    # what its iterators point at (V97: a container that by_group hides has iterators too)
    parts = set()
    for c, _ in _walk(u.tu.cursor):
        if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(c, path) and _kind(c.type) == kd:
            t = (c.type.get_pointee() if c.type.kind == TK.LVALUEREFERENCE else c.type).get_canonical(); x = [t.get_template_argument_type(i).get_canonical().spelling for i in range(2 if ismap else 1)]
            parts.add(f"<const {x[0]}, {x[1]}>" if ismap else f"<{x[0]}")
    def is_it(t):
        n = t.get_canonical().spelling
        return ("_Rb_tree_" in n or "_Node_iterator" in n or "_Node_const_iterator" in n) and (not parts or any(x in n for x in parts))
    pair = lambda t: (t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t).get_canonical().spelling.replace("const ", "").startswith("std::pair<")
    entry = lambda N, T: f"topstack_kv_{N}" if ismap else T[0][0]
    for a, spans in types.items():
        N, T = info[a]
        for s, e in spans: edits.append((s, e, f"std::vector<{entry(N, T)}>"))
    mv = Moves(u, path, lambda t: _kind(t) == kd, is_it)      # V101: what the program keeps while an entry is added or taken out
    why = mv.kept()
    if why: raise Refuse(why)
    beside, why = mv.reads_beside_a_change()
    if why: raise Refuse(why)
    members = []                                          # `.first` and `.second` of an entry
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL, K.FUNCTION_DECL, K.CXX_METHOD, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL):
            t = c.result_type if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) else c.underlying_typedef_type if c.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) else c.type
            if _kind(t) == kd:
                if t.get_canonical().kind == TK.POINTER: raise Refuse("a pointer to one")
                N, T = of(t)
                if c.kind in (K.VAR_DECL, K.FIELD_DECL) and c.type.kind != TK.LVALUEREFERENCE:
                    init = src[c.location.offset + len(c.spelling):c.extent.end.offset].decode().strip()
                    if init and init not in ("{}", "()", "= {}"):
                        m = re.fullmatch(r"=?\s*\{(.*)\}", init, re.S)
                        call = [x for x, _ in _walk(c) if x.kind == K.CALL_EXPR and _kind(x.type) == kd and x.spelling not in ("map", "set", "unordered_map", "unordered_set")]
                        if init.startswith("=") and not m:
                            if not call and not re.fullmatch(r"=\s*[\w.>-]+", init): raise Refuse("its first value")
                        elif m and p is not None and p.kind == K.DECL_STMT and len(_kids(p)) == 1 and "static" not in u.text(p).split():
                            xs = [x.strip() for x in cr._split_top(m[1])]; ind = _indent_at(src, p.extent.start.offset); out = []
                            for x in xs:
                                if ismap:
                                    q = re.fullmatch(r"\{(.*)\}", x, re.S); q = cr._split_top(q[1]) if q else []
                                    if len(q) != 2: raise Refuse("its first elements")
                                    out.append(f"topstack_add_{N}({c.spelling}, {q[0].strip()}, {q[1].strip()});")
                                else: out.append(f"topstack_add_{N}({c.spelling}, {x});")
                            use(N, "add"); s0, s1 = p.extent.start.offset, _semi_end(src, p.extent.end.offset)
                            edits.append((c.location.offset + len(c.spelling), c.extent.end.offset, "")); edits.append((s1, s1, "".join(f"\n{ind}{x}" for x in out)))
                            if src[s0:s0 + 6] == b"const ": edits.append((s0, s0 + 6, ""))                    # V104: it is filled after it is made
                        elif not ismap and (m2 := re.fullmatch(r"\(\s*(\w+)\.begin\(\)\s*,\s*(\w+)\.end\(\)\s*\)", init)) and m2[1] == m2[2] and p is not None and p.kind == K.DECL_STMT and len(_kids(p)) == 1:
                            x = fresh(src, "x"); use(N, "add"); s1 = _semi_end(src, p.extent.end.offset); ind = _indent_at(src, p.extent.start.offset)
                            edits.append((c.location.offset + len(c.spelling), c.extent.end.offset, "")); edits.append((s1, s1, f"\n{ind}for ({T[0][1]} {x} : {m2[1]}) {{ topstack_add_{N}({c.spelling}, {x}); }}"))
                        else: raise Refuse("its first value")
            elif re.search(rf"std::{kd}<", t.get_canonical().spelling) and not is_it(t) and not held(t): raise Refuse("inside another type")
        if c.kind == K.CXX_FOR_RANGE_STMT:
            r = next((x for x in _kids(c) if _kind(x.type) == kd), None)
            if r is not None:
                walked = True; N, T = of(r.type)
                if ismap:
                    h = re.match(r"for\s*\(\s*((?:const\s+)?)auto\s*(&{0,2})\s*\[\s*(\w+)\s*,\s*(\w+)\s*\]\s*:", u.text(c))
                    h2 = re.match(r"for\s*\(\s*((?:const\s+)?)((?:std::)?pair\s*<[^:]*>|(?:std::)?map\s*<[^()]*>::value_type)\s*(const\s*)?(&{0,2})\s*(\w+)\s*:", u.text(c).replace("std::", "").replace("::value_type", ""))
                    b = _kids(c)[-1]
                    if h:
                        y = fresh(src, "e"); o = c.extent.start.offset; edits.append((o, o + len(h[0].encode()), f"for ({h[1]}auto{'&' if h[2] else ''} {y} :"))
                        toks = list(b.get_tokens())
                        for i, t in enumerate(toks):
                            if t.kind == cl.TokenKind.IDENTIFIER and t.spelling in (h[3], h[4]) and (i == 0 or toks[i - 1].spelling not in (".", "->", "::")): edits.append((t.extent.start.offset, t.extent.end.offset, f"{y}.{'key' if t.spelling == h[3] else 'val'}"))
                    elif not re.match(r"for\s*\(\s*(?:const\s+)?auto\s*(?:const\s*)?&{0,2}\s*\w+\s*:", u.text(c)):
                        v = next((x for x in _kids(c) if x.kind == K.VAR_DECL), None)
                        if v is None or not pair(v.type): raise Refuse("this range for")
                        lo = u.src.index(b"(", c.extent.start.offset) + 1; edits.append((lo, v.location.offset, f"{'const ' if 'const' in src[lo:v.location.offset].decode().split('<')[0] else ''}topstack_kv_{N}{'&' if v.type.kind == TK.LVALUEREFERENCE else ''} "))
        if c.kind == K.MEMBER_REF_EXPR and c.spelling in ("first", "second") and _kids(c):
            b = _strip(_kids(c)[0]); q = b
            while q.kind == K.UNEXPOSED_EXPR and _kids(q): q = _strip(_kids(q)[0])
            hit = q.kind == K.CALL_EXPR and q.spelling in ("operator->", "operator*") and is_it(list(q.get_arguments())[0].type)
            if not hit and q.kind == K.DECL_REF_EXPR and q.referenced is not None and q.referenced.kind == K.VAR_DECL:
                f = u.parent.get(nid(q.referenced))
                while f is not None and f.kind == K.DECL_STMT: f = u.parent.get(nid(f))
                hit = f is not None and f.kind == K.CXX_FOR_RANGE_STMT and any(_kind(x.type) == kd for x in _kids(f)[:-1]) or \
                    any(x.kind == K.CALL_EXPR and x.spelling == "operator*" and is_it(list(x.get_arguments())[0].type) for x, _ in _walk(q.referenced) if list(x.get_arguments()))
            if hit and ismap: edits.append((c.extent.end.offset - len(c.spelling), c.extent.end.offset, "key" if c.spelling == "first" else "val"))
        if c.kind == K.CALL_EXPR and c.spelling == "operator[]" and _kind(list(c.get_arguments())[0].type) == kd:
            m, k = c.get_arguments(); N, T = of(m.type); q = u.up(c); mt, kt = u.text(m), u.text(k)
            asg = q is not None and (q.kind == K.BINARY_OPERATOR and u.op(q) == "=" and _alone(u, q) and _strip(_kids(q)[0]).hash == c.hash or q.kind == K.CALL_EXPR and q.spelling == "operator=" and _alone(u, q) and _strip(list(q.get_arguments())[0]).hash == c.hash)
            i = src.index(b"[", m.extent.end.offset)
            if asg:
                r = _kids(q)[1] if q.kind == K.BINARY_OPERATOR else list(q.get_arguments())[1]
                use(N, "put"); edits += [(c.extent.start.offset, m.extent.start.offset, ""), (m.extent.start.offset, m.extent.start.offset, f"topstack_put_{N}("), (m.extent.end.offset, k.extent.start.offset, ", "),
                                         (k.extent.end.offset, r.extent.start.offset, ", "), (r.extent.end.offset, r.extent.end.offset, ")")]
            else:
                if re.search(r"[\[(]", mt): raise Refuse(f"`{mt}`")
                if nid(c) in beside:
                    use(N, "read"); edits += [(c.extent.start.offset, m.extent.start.offset, ""), (m.extent.start.offset, m.extent.start.offset, f"topstack_read_{N}("), (m.extent.end.offset, k.extent.start.offset, ", "), (k.extent.end.offset, c.extent.end.offset, ")")]
                    continue
                use(N, "slot"); edits += [(k.extent.start.offset, k.extent.start.offset, f"topstack_slot_{N}({mt}, "), (k.extent.end.offset, k.extent.end.offset, ")"), (c.extent.end.offset, c.extent.end.offset, ".val")]
            continue
        if c.kind == K.MEMBER_REF_EXPR and _kids(c) and _kind(_kids(c)[0].type) == kd:
            b = _kids(c)[0]; N, T = of(b.type); call = u.up(c); m = c.spelling; bt = u.text(b)
            if call is None or call.kind != K.CALL_EXPR: raise Refuse(f"`{m}`")
            a = [x for x in call.get_arguments() if u.text(x)]; s0, s1 = call.extent.start.offset, call.extent.end.offset
            if m in ("size", "empty", "clear"): continue
            if m in ("begin", "end", "cbegin", "cend"):
                q = u.up(call)
                if not (q is not None and q.spelling in ("operator!=", "operator==") and any(x.kind == K.CALL_EXPR and x.spelling == "find" for x, _ in _walk(q))): walked = walked or m.endswith("begin")
                continue
            if m == "count" and len(a) == 1:
                use(N, "has"); q = u.up(call); no = ""     # 0 or 1: compared with a number, it is a yes or no
                if q is not None and q.kind == K.BINARY_OPERATOR and u.op(q) in ("==", "!=", ">", "<", ">=") and _strip(_kids(q)[0]).extent.start.offset == s0:
                    z = u.op(q) + re.sub(r"[uUlL]+$", "", u.text(_kids(q)[1]).strip())
                    if z in ("==0", "<1"): no = "!"
                    elif z not in ("!=0", ">0", ">=1", "==1"): raise Refuse("a count compared")
                    edits.append((s1, q.extent.end.offset, ""))
                edits += [(s0, a[0].extent.start.offset, f"{no}topstack_has_{N}({bt}, ")]; continue
            if m == "at" and len(a) == 1 and ismap and b"catch" not in src and not (u.up(call) is not None and (u.up(call).kind == K.UNARY_OPERATOR or u.up(call).kind == K.COMPOUND_ASSIGNMENT_OPERATOR and u.up(call).extent.start.offset == s0 or u.up(call).kind == K.BINARY_OPERATOR and u.op(u.up(call)) == "=" and u.up(call).extent.start.offset == s0 or u.up(call).spelling in ("operator=", "operator+="))):
                use(N, "get"); edits += [(s0, a[0].extent.start.offset, f"topstack_get_{N}({bt}, ")]; continue                      # V85
            if m == "contains" and len(a) == 1: use(N, "has"); edits += [(s0, a[0].extent.start.offset, f"topstack_has_{N}({bt}, ")]; continue
            if m == "find" and len(a) == 1:
                q = u.up(call)
                if q is not None and q.kind == K.CALL_EXPR and q.spelling in ("operator!=", "operator==") and len(list(q.get_arguments())) == 2:
                    o = [x for x in q.get_arguments() if not (x.extent.start.offset <= s0 < x.extent.end.offset)]
                    if len(o) == 1 and re.sub(r"\s", "", u.text(o[0])) in (f"{bt}.end()", f"{bt}.cend()"):
                        use(N, "has"); no = "" if cr._cmp_op(src, q) == "operator!=" else "!"; first = q.extent.start.offset == s0
                        if not first: raise Refuse("end() on the left")
                        edits += [(s0, a[0].extent.start.offset, f"{no}topstack_has_{N}({bt}, "), (s1, q.extent.end.offset, "")]; continue
                use(N, "find"); edits += [(s0, a[0].extent.start.offset, f"({bt}.begin() + topstack_find_{N}({bt}, "), (s1, s1, ")")]; continue
            if m in ("insert", "emplace") and _alone(u, call):
                use(N, "add")
                if not ismap and len(a) == 1: edits.append((s0, a[0].extent.start.offset, f"topstack_add_{N}({bt}, ")); continue
                if ismap and m == "emplace" and len(a) == 2: edits.append((s0, a[0].extent.start.offset, f"topstack_add_{N}({bt}, ")); continue
                if ismap and m == "insert" and len(a) == 1:
                    t = u.text(a[0]).strip(); q = re.fullmatch(r"(?:(?:std::)?make_pair\s*\(|(?:std::)?pair\s*<.*?>\s*[({]|\{)(.*)[)}]", t, re.S); q = cr._split_top(q[1]) if q else []
                    if len(q) == 2 and all(not re.search(rf"\b{re.escape(bt)}\s*\[", x) for x in q): edits.append((s0, s1, f"topstack_add_{N}({bt}, {q[0].strip()}, {q[1].strip()})")); continue
            if m == "erase" and len(a) == 1 and not is_it(a[0].type) and _alone(u, call): use(N, "remove"); edits.append((s0, a[0].extent.start.offset, f"topstack_remove_{N}({bt}, ")); continue
            raise Refuse(f"`{m}`")
        if c.kind == K.CALL_EXPR and c.spelling in ("operator==", "operator!=") and len(list(c.get_arguments())) == 2 and _kind(list(c.get_arguments())[0].type) == kd: raise Refuse("two compared")
        if c.kind == K.CALL_EXPR and c.referenced is not None and not _mine(c.referenced, path) and c.referenced.kind != K.CONSTRUCTOR and not c.spelling.startswith("operator") and any(_kind(x.type) == kd or is_it(x.type) for x in c.get_arguments()): raise Refuse(f"handed to {c.spelling}")
    if "unordered" in kd and walked: raise Refuse("the program goes through it, and its order would show")
    if kd in ("map", "unordered_map") and not walked and not any(c.kind == K.FIELD_DECL and _kind(c.type) == kd for c, _ in _walk(u.tu.cursor)) and all(all(t[0] != "std::string" and "{" not in t[2] for t in T) for N, T in info.values()) and not any({"get", "add", "find"} & set(used.get(N, ())) for N, T in info.values()): raise Refuse("a HashMap does")
    # the helpers, each before what uses it
    out, ahead = [], {"put": ("slot",), "read": ("slot",), "add": ("has", "slot"), "remove": ("find",), "get": ("find",), "has": (), "find": (), "slot": ()}
    first = min([f.extent.start.offset for f in u.fns] + [c.extent.start.offset for c in u.tu.cursor.get_children() if _mine(c, path) and c.kind in (K.CLASS_DECL, K.STRUCT_DECL, K.VAR_DECL, K.NAMESPACE)] or [0])
    structs = []
    for a, (N, T) in info.items():
        need = set(used.get(N, ()))
        for h in list(need): need |= set(ahead[h])
        E = entry(N, T)
        if ismap: structs.append(f"struct {E} {{ {T[0][0]} key{'' if T[0][0] == 'std::string' else ' = ' + T[0][2]}; {T[1][0]} val{'' if T[1][0] == 'std::string' or '{' in T[1][2] else ' = ' + T[1][2]}; }};\n")
        f = dict(V1=T[1][0] if ismap else "", N=N, E=E, P=T[0][1], Q=T[1][1] if ismap else "", key=".key" if ismap else "", V=f", {T[1][1]} v" if ismap else "",
                 new=f"{E}{{k, {T[1][2]}}}" if ismap else "k", set=f"m[i].key = k;\n    m[i].val = {T[1][2]};" if ismap else "m[i] = k;",
                 move_up="m[j].key = m[j - 1].key;\n        m[j].val = m[j - 1].val;" if ismap else "m[j] = m[j - 1];", move_down="m[j - 1].key = m[j].key;\n        m[j - 1].val = m[j].val;" if ismap else "m[j - 1] = m[j];",
                 do=f"int i = topstack_slot_{N}(m, k); m[i].val = v;" if ismap else f"topstack_slot_{N}(m, k);")
        if need: out.append(_AT.format(**f))
        out += [t.format(**f) for h, t in (("has", _HAS), ("find", _FIND), ("slot", _SLOT), ("read", _READ), ("put", _PUT), ("add", _ADD), ("remove", _REMOVE), ("get", _GET)) if h in need]
    vs = [T[1][0] for _, T in info.values() if ismap and "{" in T[1][2]]
    if vs:                                                # after the structs they hold
        first = max(first, max(_semi_end(src, c.extent.end.offset) for c, _ in _walk(u.tu.cursor) if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and c.spelling in vs and _mine(c, path)))
    ls = src.rfind(b"\n", 0, first) + 1 if not vs else first
    edits.append((ls, ls, ("\n" if vs else "") + "".join(structs) + "".join(out) + "\n"))
    if b"#include <vector>" not in src: edits.append((0, 0, "#include <vector>\n"))
    return edits


def put_runs(path, flags):
    """Three or more `m[k] = v;` in a row put a list of entries in, one loop for all of them."""
    u = Unit(path, flags)
    if u.errs or b"topstack_put_" not in u.src and b"topstack_add_" not in u.src: return 0
    src, edits, n = u.src, [], 0
    for b, _ in _walk(u.tu.cursor):
        if b.kind != K.COMPOUND_STMT or not _mine(b, path) or u.fn(b) is None or u.fn(b).spelling.startswith("topstack_") and u.fn(b).spelling != "topstack_main": continue
        run = []
        def close():
            nonlocal n
            if len(run) >= 3:
                c0 = run[0]; f = c0.spelling; N = f.split("_", 2)[2]; m = u.text(list(c0.get_arguments())[0]); ismap = len(list(c0.get_arguments())) == 3
                E = f"topstack_kv_{N}" if ismap else re.sub(r"^const |&$", "", list(c0.referenced.get_arguments())[1].type.spelling).strip()
                if E.startswith("std::basic_string") or E == "std::string": E = "std::string"
                l, x = fresh(src, "l"), fresh(src, "x"); lo, hi = run[0].extent.start.offset, _semi_end(src, run[-1].extent.end.offset); ind = _indent_at(src, lo)
                item = lambda c: (lambda a: f"{E}{{{u.text(a[1])}, {u.text(a[2])}}}" if ismap else u.text(a[1]))(list(c.get_arguments()))
                i = fresh(src, "i"); at = f"{l}[{i}]"
                edits.append((lo, hi, f"std::vector<{E}> {l} = {{{', '.join(item(c) for c in run)}}};\n{ind}for (int {i} = 0; {i} < static_cast<int>({l}.size()); ++{i}) {{ {f}({m}, " + (f"{at}.key, {at}.val" if ismap else at) + "); }")); n += 1
            run.clear()
        for s in _kids(b):
            c = _strip(s)
            ok = c.kind == K.CALL_EXPR and re.match(r"topstack_(put|add)_", c.spelling or "") and c.referenced is not None
            if ok:
                a = list(c.get_arguments()); m = u.text(a[0])
                plain = all(not re.search(rf"\b{re.escape(m)}\b", u.text(x)) and not re.search(r"\+\+|--|[^=!<>]=[^=]", u.text(x)) and not any(y.kind == K.CALL_EXPR and y.referenced is not None and y.referenced.canonical.hash in u.defs for y, _ in _walk(x)) for x in a[1:])
                if run and (run[0].spelling != c.spelling or u.text(list(run[0].get_arguments())[0]) != m): close()
                if plain: run.append(c); continue
            close()
        close()
    if not edits: return 0
    _apply(path, src, edits)
    return 0 if refused(path, src, flags, "put_runs") else n

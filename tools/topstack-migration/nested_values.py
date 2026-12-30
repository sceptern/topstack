"""V102: a struct inside a struct that a vector holds is written out, field by field. A buffer's items are flat structs of numbers and texts to the checked code.

    struct Date { int y, m, d; };  struct Emp { std::string name; Date hired; };      struct Emp { std::string name; int hired_y; int hired_m; int hired_d; };
    e.hired.y                                                                          e.hired_y
    e.hired = d;                                                                       Date t = d; e.hired_y = t.y; e.hired_m = t.m; e.hired_d = t.d;
    f(e.hired);                                                                        f(Date{e.hired_y, e.hired_m, e.hired_d});
    Emp{"ann", {2020, 1, 2}}                                                           Emp{"ann", 2020, 1, 2}

The value entries of a map (`struct { K key; V val; }`, ordered.py) go the same way. A field that a reference or a pointer is taken of, or that a method of its own changes, stays."""
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, _walk, _kids, _strip, _apply, _mine, _indent_at, _semi_end, _scalar
from array_rewrites import Unit, refused, fresh, nid, _whole, _zero

TK = cl.TypeKind
CLASS = (K.STRUCT_DECL, K.CLASS_DECL)


class Stay(Exception): pass


def _values(c, path):
    """The fields of a struct made of numbers and texts only (an aggregate), else None."""
    fs = []
    for k in _kids(c):
        if k.kind in (K.CXX_BASE_SPECIFIER, K.CONSTRUCTOR, K.DESTRUCTOR) or k.kind == K.CXX_METHOD and k.is_virtual_method(): return None
        if k.kind == K.CXX_ACCESS_SPEC_DECL and k.access_specifier != cl.AccessSpecifier.PUBLIC: return None
        if k.kind == K.FIELD_DECL:
            t = k.type.get_canonical()
            if t.is_const_qualified() or not (_scalar(t) or t.kind == TK.ENUM or t.spelling.startswith("std::basic_string<char")): return None
            fs.append(k)
    return fs or None


def flat_fields(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags)
        if u.errs or u.templates or b"vector" not in u.src: return n
        held = set()
        for c, _ in _walk(u.tu.cursor):
            if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(c, path):
                for w in re.findall(r"std::vector<([^<>]*)>", c.type.get_canonical().spelling): held |= set(re.findall(r"[A-Za-z_]\w*", w))
        structs = {c.spelling: c for c, p in _walk(u.tu.cursor) if c.kind in CLASS and c.is_definition() and _mine(c, path) and c.spelling and p is not None and p.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)}
        while True:                                                                 # what a held struct holds is held too
            more = {k.type.get_canonical().get_declaration().spelling for s in held if s in structs for k in _kids(structs[s]) if k.kind == K.FIELD_DECL and k.type.get_canonical().kind == TK.RECORD} & set(structs) - held
            if not more: break
            held |= more
        hit = None
        for name in structs:
            if name not in held: continue
            for f in _kids(structs[name]):
                if f.kind != K.FIELD_DECL or f.type.get_canonical().kind != TK.RECORD or (name, f.spelling) in skip: continue
                V = structs.get(f.type.get_canonical().get_declaration().spelling); vs = _values(V, path) if V is not None and V.hash != structs[name].hash else None
                if not vs: continue
                try: hit = _flat(u, path, structs[name], f, V, vs)
                except Stay as e: skip.add((name, f.spelling)); hit = None; continue
                break
            if hit: break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "flat_fields"): skip.add((name, f.spelling)); continue
        n += 1
    return n


def _flat(u, path, E, f, V, vs):
    src = u.src; F = f.spelling; edits = []; names = [f"{F}_{g.spelling}" for g in vs]
    if any(k.kind == K.FIELD_DECL and k.spelling in names for k in _kids(E)): raise Stay()
    tail = {g.spelling: src[g.location.offset + len(g.spelling):g.extent.end.offset].decode().strip() for g in vs}
    T = lambda g: "std::string" if g.type.get_canonical().spelling.startswith("std::basic_string") else g.type.spelling
    first = lambda g: re.sub(r"^=\s*", "", tail[g.spelling]).strip("{} ") or ("std::string()" if T(g) == "std::string" else _zero(T(g)))
    # the field itself (and others written in the same declaration)
    own = src[f.location.offset + len(F):f.extent.end.offset].decode().strip()
    if own and not re.fullmatch(r"\{\s*\}|=\s*\{\s*\}|=\s*" + re.escape(V.spelling) + r"\s*(?:\{\s*\}|\(\s*\))", own): raise Stay()
    group = [k for k in _kids(E) if k.kind == K.FIELD_DECL and k.extent.start.offset == f.extent.start.offset]
    out = []
    for k in group:
        if k.spelling == F: out += [f"{T(g)} {F}_{g.spelling}{' ' + tail[g.spelling] if tail[g.spelling] else ''};" for g in vs]
        else: out.append(f"{f.type.spelling} {k.spelling}{src[k.location.offset + len(k.spelling):k.extent.end.offset].decode()};")
    edits.append((f.extent.start.offset, _semi_end(src, max(k.extent.end.offset for k in group)), " ".join(out)))
    fields = [k for k in _kids(E) if k.kind == K.FIELD_DECL]; at = [k.hash for k in fields].index(f.hash)
    simple = lambda t: re.fullmatch(r"[\w.\s>()*-]*(?:\[[^\[\]=]*\][\w.\s>-]*)*", t) and not re.search(r"\+\+|--|\w\s*\((?!\*)", t)

    def parts(e):
        """The values of V that the expression e stands for, one text for each field."""
        e = _core(e); t = u.text(e).strip()
        if e.kind == K.INIT_LIST_EXPR:
            m = re.fullmatch(r"(?:\w+::)*\w*\s*\{(.*)\}", t, re.S)
            if not m: raise Stay()
            a = [x.strip() for x in cr._split_top(m[1]) if x.strip()]
            if len(a) > len(vs) or any(re.search(rf"\b{F}\b", x) for x in a): raise Stay()
            return [a[i] if i < len(a) else first(g) for i, g in enumerate(vs)]
        if re.fullmatch(re.escape(V.spelling) + r"\s*(?:\{\s*\}|\(\s*\))", t): return [first(g) for g in vs]
        if e.kind == K.MEMBER_REF_EXPR and e.referenced.hash == f.hash:
            b = src[e.extent.start.offset:e.location.offset].decode()
            if not simple(b): raise Stay()
            return [f"{b}{F}_{g.spelling}" for g in vs]
        if e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and simple(t): return [f"{t}.{g.spelling}" for g in vs]
        raise Stay()

    done = set()                                                                     # uses that an edit around them has taken care of
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if c.kind == K.INIT_LIST_EXPR and c.type.get_canonical().kind == TK.RECORD and c.type.get_canonical().get_declaration().hash == E.hash:
            ks = _kids(c); m = u.text(c).strip()
            if len(ks) <= at or ks[at].extent.start.offset >= ks[at].extent.end.offset or not (c.extent.start.offset <= ks[at].extent.start.offset < c.extent.end.offset): continue
            if not m.endswith("}"): raise Stay()
            k = ks[at]
            if _core(k).kind == K.INIT_LIST_EXPR and not u.text(_core(k)).strip().endswith("}"):                    # `{1, 2, 3}` without the inner braces
                if len(_kids(_core(k))) != len(vs): raise Stay()
                continue
            edits.append((k.extent.start.offset, k.extent.end.offset, ", ".join(parts(k)))); done |= {x.extent.start.offset for x, _ in _walk(k)} | {k.extent.start.offset}
        if c.kind == K.CONSTRUCTOR and c.semantic_parent.hash == E.hash:
            ks = _kids(c)
            for i, k in enumerate(ks):
                if k.kind == K.MEMBER_REF and k.referenced is not None and k.referenced.hash == f.hash:
                    if i + 1 >= len(ks): raise Stay()
                    e = _core(ks[i + 1])
                    if e.kind == K.CALL_EXPR and len(_kids(e)) == 1: e = _core(_kids(e)[0])
                    q = parts(e); o = k.location.offset; b = src.find(b"(", o) if src[o + len(F):o + len(F) + 2].strip().startswith(b"(") else src.find(b"{", o); z = _close(src, b)
                    edits.append((o, z + 1, ", ".join(f"{x}({y})" for x, y in zip(names, q)))); done |= {x.extent.start.offset for x, _ in _walk(e)} | {e.extent.start.offset}
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.MEMBER_REF_EXPR or c.referenced is None or c.referenced.hash != f.hash or not _mine(c, path) or c.extent.start.offset in done and any(a <= c.extent.start.offset < b for a, b, _ in edits): continue
        p = u.up(c)
        while p is not None and p.kind == K.PAREN_EXPR: p = u.up(p)
        if p is not None and p.kind == K.MEMBER_REF_EXPR:
            if p.referenced is not None and p.referenced.kind == K.FIELD_DECL: edits.append((c.location.offset, p.extent.end.offset, f"{F}_{p.referenced.spelling}")); continue
            if p.referenced is None or p.referenced.kind != K.CXX_METHOD or not p.referenced.is_const_method(): raise Stay()
        q = p
        while q is not None and (q.kind == K.UNEXPOSED_EXPR or q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.kind == K.CONSTRUCTOR and len(_kids(q)) == 1): q = u.up(q)
        if q is None or q.kind == K.UNARY_OPERATOR or q.kind == K.VAR_DECL and q.type.kind == TK.LVALUEREFERENCE or q.kind in (K.CXX_FOR_RANGE_STMT, K.LAMBDA_EXPR, K.RETURN_STMT) and False: raise Stay()
        if q.kind == K.CALL_EXPR and q.spelling == "operator=" and _core(list(q.get_arguments())[0]).hash == c.hash:
            if not u.is_stmt(q): raise Stay()
            b = src[c.extent.start.offset:c.location.offset].decode()
            if not simple(b): raise Stay()
            r = list(q.get_arguments())[1]; t = fresh(src, "part"); ind = _indent_at(src, q.extent.start.offset); k = q.extent.start.offset
            e = _core(r); text = u.text(r).strip()
            if e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and simple(text):              # another object's, or the same one's: field by field is enough
                edits.append((*_whole(u, q), " ".join(f"{b}{x} = {y};" for x, y in zip(names, parts(r))))); done |= {x.extent.start.offset for x, _ in _walk(q)}; continue
            if re.fullmatch(re.escape(V.spelling) + r"\s*(?:\{\s*\}|\(\s*\))|\{\s*\}", text): new = f"{V.spelling} {t}"
            elif e.kind == K.INIT_LIST_EXPR or not any(x.kind == K.MEMBER_REF_EXPR and x.referenced is not None and x.referenced.hash == f.hash for x, _ in _walk(q) if x.hash != c.hash): new = f"{V.spelling} {t}{text}" if text.startswith("{") else f"{V.spelling} {t} = {text}"
            else: new = f"{V.spelling} {t}{{{', '.join(parts(r))}}}"
            edits.append((*_whole(u, q), f"{new};\n{ind}" + " ".join(f"{b}{x} = {t}.{g.spelling};" for x, g in zip(names, vs)))); done |= {x.extent.start.offset for x, _ in _walk(q)}
            continue
        if q.kind == K.CALL_EXPR and q.referenced is not None:                      # handed to a function: not by a reference that isn't const
            for a, b in zip(list(q.get_arguments()), list(q.referenced.get_arguments())):
                if a.extent.start.offset <= c.extent.start.offset < a.extent.end.offset and b.type.get_canonical().kind == TK.LVALUEREFERENCE and not b.type.get_canonical().get_pointee().get_canonical().is_const_qualified(): raise Stay()
        b = src[c.extent.start.offset:c.location.offset].decode()
        if not simple(b): raise Stay()
        if any(x[0] <= c.extent.start.offset and c.extent.end.offset <= x[1] for x in edits): continue
        edits.append((c.extent.start.offset, c.extent.end.offset, f"{V.spelling}{{{', '.join(b + x for x in names)}}}"))
    return sorted(set(edits))


def _core(e):
    e = _strip(e)
    while True:
        k = _kids(e)
        if e.kind == K.UNEXPOSED_EXPR and len(k) == 1: e = _strip(k[0]); continue
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(k) == 1: e = _strip(k[0]); continue
        if e.kind == K.CXX_FUNCTIONAL_CAST_EXPR and any(x.kind == K.INIT_LIST_EXPR for x in k): e = next(x for x in k if x.kind == K.INIT_LIST_EXPR); continue
        return e


def _close(src, i):
    d = 0
    while i < len(src):
        if src[i:i + 1] in (b"(", b"{", b"["): d += 1
        elif src[i:i + 1] in (b")", b"}", b"]"):
            d -= 1
            if d == 0: return i
        i += 1
    return -1


def tuples(path, flags):
    """A std::tuple of numbers and texts is a struct with the fields v0, v1, ...: `std::get<1>(t)` is `t.v1`, `std::tie(a, b) = f();` copies the fields. Not where tuples are compared."""
    u = Unit(path, flags)
    if u.errs or u.templates or not re.search(rb"\btuple\b", u.src): return 0
    src = u.src; text = src.decode("latin-1"); code = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|#[^\n]*', lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)
    kinds = {}
    def of(t):
        """The struct's name for a tuple type, or None."""
        t = t.get_canonical(); t = t.get_pointee().get_canonical() if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t
        if not re.match(r"(?:const )?std::tuple<", t.spelling): return None
        es = []
        for i in range(t.get_num_template_arguments()):
            e = t.get_template_argument_type(i).get_canonical(); w = "std::string" if e.spelling.startswith("std::basic_string<char") else e.spelling
            if not (w == "std::string" or _scalar(e)): return None
            es.append(w)
        n = "topstack_tuple_" + "_".join(re.sub(r"\W+", "_", x.replace("std::", "")) for x in es); kinds[n] = es
        return n
    edits = []; seen = set()
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, path): continue
        if c.kind == K.CALL_EXPR and re.match(r"operator(?:<|>|<=|>=|==|!=|<=>)$", c.spelling) and any(re.match(r"(?:const )?std::tuple<", x.type.get_canonical().spelling) for x in c.get_arguments()): return 0
        if c.kind in (K.VAR_DECL, K.FIELD_DECL) and re.search(r"(?:set|map|priority_queue)<.*std::tuple<", c.type.get_canonical().spelling) or c.kind == K.CALL_EXPR and c.spelling in ("sort", "stable_sort", "max_element", "min_element") and any("std::tuple<" in x.type.get_canonical().spelling for x in c.get_arguments()): return 0
        ts = [c.type] if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) else [c.result_type] if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) else []
        if ts and re.match(r"(?:static\s+|const\s+)*auto\b", u.text(c)): ts = []
        for t in ts:                                                            # the types this declaration writes
            s = t.get_canonical().spelling
            if "std::tuple<" in s and not re.match(r"(?:const )?std::tuple<", s.replace("&", "").strip()):
                e = t.get_canonical(); e = e.get_pointee().get_canonical() if e.kind == TK.LVALUEREFERENCE else e
                if not re.match(r"(?:const )?std::vector<std::tuple<", e.spelling) or not of(e.get_template_argument_type(0)): return 0
            elif "std::tuple<" in s and not of(t): return 0
        if c.kind == K.CALL_EXPR and c.spelling in ("make_tuple", "tuple") and re.match(r"(?:std\s*::\s*)?(?:make_tuple|tuple)\b", u.text(c)) and c.extent.start.offset not in seen:
            q = c; to = of(c.type); x = u.up(c)
            while x is not None and x.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR, K.PAREN_EXPR) and (x.kind != K.CALL_EXPR or x.referenced is not None and x.referenced.kind == K.CONSTRUCTOR): to = of(x.type) or to; x = u.up(x)
            if x is not None and x.kind == K.RETURN_STMT and u.fn(c) is not None: to = of(u.fn(c).result_type) or to
            t = u.text(c); o = re.match(r"(?:std\s*::\s*)?(?:make_tuple|tuple)\s*(?:<[^(){}]*>\s*)?([({])", t)
            if to is None or not o or not t.endswith((")", "}")): return 0
            seen.add(c.extent.start.offset); a = c.extent.start.offset; args = [k for k in cr._split_top(t[o.end():-1]) if k.strip()]
            if len(args) != len(kinds[to]): return 0
            edits += [(a, a + o.end(), to + "{"), (c.extent.end.offset - 1, c.extent.end.offset, "}")]
        elif c.kind == K.CALL_EXPR and c.spelling == "get" and (m := re.match(r"(?:std\s*::\s*)?get\s*<\s*(\d+)\s*>\s*\(", u.text(c))) and len(list(c.get_arguments())) == 1 and of(list(c.get_arguments())[0].type):
            a = c.extent.start.offset; edits += [(a, a + len(m[0]), "("), (c.extent.end.offset, c.extent.end.offset, f".v{m[1]}")]
        elif c.kind == K.CALL_EXPR and c.spelling == "operator=" and (m := re.match(r"(?:std\s*::\s*)?tie\s*\(", u.text(c))):
            if not u.is_stmt(c): return 0
            x, y = c.get_arguments(); n = of(y.type); t = u.text(x).strip(); a = [k.strip() for k in cr._split_top(t[t.index("(") + 1:-1])]
            if n is None or len(a) != len(kinds[n]): return 0
            v = fresh(src, "tie"); ind = _indent_at(src, c.extent.start.offset); s0, s1 = _whole(u, c)
            edits += [(s0, y.extent.start.offset, f"{n} {v} = "), (y.extent.end.offset, s1, f";\n{ind}" + " ".join(f"{k} = {v}.v{i};" for i, k in enumerate(a) if k.replace("std::", "") != "ignore"))]
    for m in re.finditer(r"(?<![\w:])(?:std\s*::\s*)?tuple\s*<", code):
        if any(a <= m.start() < b for a, b, _ in edits): continue
        d, j = 1, m.end()
        while d and j < len(code): d += {"<": 1, ">": -1}.get(code[j], 0); j += 1
        if re.match(r"\s*[({]", code[j:]) and m.start() in seen: continue
        want = [re.sub(r"\s+", " ", re.sub(r"\bstd::", "", x)).strip() for x in cr._split_top(code[m.end():j - 1])]
        hit = [n for n, es in kinds.items() if len(es) == len(want) and all(_same(w, e) for w, e in zip(want, es))]
        if len(hit) != 1: return 0
        edits.append((m.start(), j, hit[0]))
    if not kinds or not edits: return 0
    ms = [m.end() for m in re.finditer(rb"^[ \t]*#[^\n]*\n", src, re.M)]; o = ms[-1] if ms else 0
    edits.append((o, o, "".join(f"struct {n} {{ " + " ".join(f"{e} v{i}{'' if e == 'std::string' else ' = ' + _zero(e)};" for i, e in enumerate(es)) + " };\n" for n, es in kinds.items())))
    _apply(path, src, sorted(set(edits), key=lambda e: (e[0], e[1])))
    return 0 if refused(path, src, flags, "tuples") else len(kinds)


_ALIAS = {"size_t": "unsigned long", "int64_t": "long", "uint64_t": "unsigned long", "int32_t": "int", "uint32_t": "unsigned int", "unsigned": "unsigned int", "uint8_t": "unsigned char", "long int": "long", "string": "std::string", "uint": "unsigned int"}


def _same(w, e): return _ALIAS.get(w, w) == e or w == e


def loop_bindings(path, flags):
    """`for (const auto& [a, b] : v) f(a, b);` over structs of this file: `for (const auto& e : v) f(e.first, e.second);`"""
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or u.templates: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or c.extent.start.offset in skip: continue
            t = u.src[c.extent.start.offset:c.extent.end.offset]; m = re.match(rb"for\s*\(\s*((?:const\s+)?auto\s*(?:const\s*)?&{0,2}\s*)\[([\w\s,]+)\]\s*:", t)
            r = next((k for k in _kids(c)[:-1] if k.kind.is_expression() and re.match(r"(?:const )?std::(?:vector|array)<", k.type.get_canonical().spelling)), None)
            if not m or r is None: continue
            E = r.type.get_canonical().get_template_argument_type(0).get_canonical().get_declaration()
            if E is None or E.kind not in CLASS or not _mine(E, path): continue
            fs = [k.spelling for k in _kids(E) if k.kind == K.FIELD_DECL]; names = [x.strip().decode() for x in m[2].split(b",")]
            if len(fs) != len(names): continue
            e = fresh(u.src, "e"); a = c.extent.start.offset; b = _kids(c)[-1]; toks = list(b.get_tokens())
            if any(k.kind in (K.VAR_DECL, K.PARM_DECL) and k.spelling in names for k, _ in _walk(b)): skip.add(a); continue
            hit = [(a + m.start(1), a + m.end(2) + 1, m[1].decode() + (" " if m[1][-1:] not in (b" ", b"&") else "") + e)]
            for i, k in enumerate(toks):
                if k.kind == cl.TokenKind.IDENTIFIER and k.spelling in names and (i == 0 or toks[i - 1].spelling not in (".", "->", "::")): hit.append((k.extent.start.offset, k.extent.end.offset, f"{e}.{fs[names.index(k.spelling)]}"))
            break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "loop_bindings"): skip.add(a); continue
        n += 1
    return n


def recursive_structs(path, flags):
    """A function that calls itself and gives a struct of numbers back fills the caller's numbers: `S x = f(a);` is `int x_a = 0; int x_b = 0; f(a, x_a, x_b); S x{x_a, x_b};`."""
    n = 0; skip = set()
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs or u.templates: return n
        fs = {}
        for c in u.tu.cursor.get_children():
            if c.kind == K.FUNCTION_DECL and _mine(c, path): fs.setdefault(c.canonical.hash, []).append(c)
        for h, ds in fs.items():
            f = next((d for d in ds if d.is_definition()), None)
            if f is None or f.spelling in skip or f.result_type.get_canonical().kind != TK.RECORD: continue
            S = f.result_type.get_canonical().get_declaration(); vs = _values(S, path) if S is not None and _mine(S, path) and S.kind in CLASS else None
            calls = [c for c, _ in _walk(u.tu.cursor) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == h]
            if not vs or not all(_scalar(g.type.get_canonical()) for g in vs) or not any(f.extent.start.offset <= c.extent.start.offset < f.extent.end.offset for c in calls): continue
            out = fresh(u.src, "out"); eds, ok = [], True
            for d in ds:
                a = d.extent.start.offset; m = re.fullmatch(rf"((?:static\s+|inline\s+)*)(?:struct\s+)?{re.escape(S.spelling)}\s+", u.src[a:d.location.offset].decode(errors="replace")); o = u.src.find(b"(", d.location.offset); z = _close(u.src, o)
                if not m: ok = False; break
                eds += [(a, d.location.offset, m[1] + "void "), (z, z, (", " if list(d.get_arguments()) else "") + ", ".join(f"{g.type.get_canonical().spelling}& {out}_{g.spelling}" for g in vs))]
            for r, _ in _walk(f):
                if r.kind == K.LAMBDA_EXPR: ok = False
                if r.kind != K.RETURN_STMT or not ok: continue
                e = _core(_kids(r)[0])
                if e.kind != K.DECL_REF_EXPR or not u.is_stmt(r): ok = False; break
                d = e.referenced; ds_ = u.parent.get(nid(d)) if d is not None else None; same = u.up(r)      # `S t{a, b}; return t;`: its values go straight out
                m = re.fullmatch(r"\s*\{(.*)\}\s*", u.src[d.location.offset + len(d.spelling):d.extent.end.offset].decode(errors="replace"), re.S) if d is not None and d.kind == K.VAR_DECL else None
                a = [x.strip() for x in cr._split_top(m[1])] if m else []
                if len(a) == len(vs) and ds_ is not None and ds_.kind == K.DECL_STMT and len(_kids(ds_)) == 1 and sum(1 for k, _ in _walk(f) if k.kind == K.DECL_REF_EXPR and k.referenced is not None and k.referenced.hash == d.hash) == 1:
                    ks = _kids(same); i = next((i for i, k in enumerate(ks) if k.hash == r.hash), 0)
                    if i and ks[i - 1].hash == ds_.hash:
                        eds.append((ds_.extent.start.offset, _whole(u, r)[1], " ".join(f"{out}_{g.spelling} = {x};" for g, x in zip(vs, a)) + f"\n{_indent_at(u.src, r.extent.start.offset)}return;")); continue
                eds.append((*_whole(u, r), " ".join(f"{out}_{g.spelling} = {e.spelling}.{g.spelling};" for g in vs) + f"\n{_indent_at(u.src, r.extent.start.offset)}return;"))
            for c in calls if ok else ():
                q = u.up(c)
                while q is not None and (q.kind == K.UNEXPOSED_EXPR or q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.kind == K.CONSTRUCTOR): q = u.up(q)
                s = u.up(q) if q is not None and q.kind == K.VAR_DECL else None
                if s is None or s.kind != K.DECL_STMT or len(_kids(s)) != 1 or not u.is_stmt(s) or q.type.get_canonical().kind != TK.RECORD: ok = False; break
                T = u.text(c); T = T[:T.rindex(")")]
                w = [fresh(u.src, "got") + f"_{q.spelling}_{g.spelling}" for g in vs]; ind = _indent_at(u.src, s.extent.start.offset); inside = f.extent.start.offset <= s.extent.start.offset < f.extent.end.offset; us = None
                if inside:                                                        # the checker wants a recursive call to hand its own references on: they are read right after it
                    us = _parts_only(u, f, q, dict(zip([g.spelling for g in vs], w))); mine = ", ".join(f"{out}_{g.spelling}" for g in vs)
                    eds.append((*_whole(u, s), f"{T}{'' if T.rstrip().endswith('(') else ', '}{mine});\n{ind}" + " ".join(f"{g.type.get_canonical().spelling} {x} = {out}_{g.spelling};" for g, x in zip(vs, w)) + (f"\n{ind}{S.spelling} {q.spelling}{{{', '.join(w)}}};" if us is None else ""))); eds += us or []; continue
                eds.append((*_whole(u, s), " ".join(f"{g.type.get_canonical().spelling} {x} = {_zero(g.type.get_canonical().spelling)};" for g, x in zip(vs, w)) + f"\n{ind}{T}{'' if T.rstrip().endswith('(') else ', '}{', '.join(w)});" + f"\n{ind}{S.spelling} {q.spelling}{{{', '.join(w)}}};"))
            if ok: hit = eds; who = f.spelling; break
            skip.add(f.spelling)
        if not hit: return n
        _apply(path, u.src, sorted(set(hit), key=lambda e: (e[0], e[1])))
        if refused(path, u.src, flags, "recursive_structs"): skip.add(who); continue
        n += 1
    return n


def _parts_only(u, f, v, names):
    """The edits that use the numbers themselves where f only reads fields of the struct v; None when it is used in another way."""
    out = []
    for k, _ in _walk(f):
        if k.kind != K.DECL_REF_EXPR or k.referenced is None or k.referenced.hash != v.hash: continue
        p = u.up(k)
        while p is not None and p.kind == K.PAREN_EXPR: p = u.up(p)
        if p is None or p.kind != K.MEMBER_REF_EXPR or p.spelling not in names: return None
        out.append((p.extent.start.offset, p.extent.end.offset, names[p.spelling]))
    return out

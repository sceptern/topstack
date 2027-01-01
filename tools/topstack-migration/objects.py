"""V78: two things every class-based program has.

static_members: a class's static data and functions are the file's:

    class Account { static int count; ... static int getCount(); };  int Account::count = 0;      static int Account_count = 0;  static int Account_getCount() ...

plain_objects: objects kept in a vector. A buffer's items are plain structs to the checked code, so a class that a std::vector or an array holds becomes one, and its
constructors and methods become functions on it, as the compiler makes of them:

    class Account { double bal; public: Account(double b) : bal(b) {}  void add(double a) { bal += a; } };      struct Account { double bal = 0.0; };
    v.push_back(Account(5));                                                            static Account Account_make(double b) { Account self; self.bal = b; return self; }
    v[i].add(2);                                                                        static void Account_add(Account& self, double a) { self.bal += a; }

A class with a base, virtual functions, a destructor, operators, or a method that gives out *this stays."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _semi_end, _indent_at, _mine, _body
from array_rewrites import Unit, _whole, fresh, refused, _el

TK = cl.TypeKind
CLASS = (K.STRUCT_DECL, K.CLASS_DECL)


def _line_start(src, a):
    while a > 0 and src[a - 1:a] in (b" ", b"\t"): a -= 1
    return a


def static_members(path, flags):
    n = 0; skip = set()
    while n < 40:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, p in _walk(u.tu.cursor):
            if p is None or p.kind not in CLASS or not _mine(c, path) or c.spelling in skip: continue
            if c.kind == K.VAR_DECL or c.kind == K.CXX_METHOD and c.is_static_method(): hit = _static(u, c, p, path)
            if hit: break
            if c.kind in (K.VAR_DECL,) or c.kind == K.CXX_METHOD and c.is_static_method(): skip.add(c.spelling)
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "static_members"): skip.add(c.spelling); continue
        n += 1
    return n


def _static(u, c, p, path):
    src = u.src; new = f"{p.spelling}_{c.spelling}"; top = p
    if not p.spelling or re.search(rb"\b" + new.encode() + rb"\b", src): return None
    while top.semantic_parent is not None and top.semantic_parent.kind in CLASS: top = top.semantic_parent
    outs = [x for x, _ in _walk(u.tu.cursor) if x.kind == c.kind and x.semantic_parent is not None and x.semantic_parent.hash == p.hash and x.lexical_parent is not None and x.lexical_parent.hash != p.hash and x.spelling == c.spelling and _mine(x, path)]
    a, b = c.extent.start.offset, _semi_end(src, c.extent.end.offset); text = src[a:b].decode(errors="replace"); edits = [(a, b, "")]
    if c.kind == K.VAR_DECL:
        if c.type.get_canonical().kind in (TK.RECORD, TK.LVALUEREFERENCE): return None
        if outs:
            o = outs[0]; oa, ob = o.extent.start.offset, _semi_end(src, o.extent.end.offset); t = src[oa:ob].decode(errors="replace"); edits.append((oa, ob, ""))
            t = re.sub(rf"\b(?:\w+\s*::\s*)*{p.spelling}\s*::\s*{c.spelling}\b", new, t)
        else: t = re.sub(rf"\b{c.spelling}\b", new, re.sub(r"\b(?:static|inline)\s+", "", text), count=1)
        # a value that names other constants of the class has been given theirs by then, or will not compile
        edits.append((top.extent.start.offset, top.extent.start.offset, ("" if "const" in t else "static ") + t + "\n"))
    else:
        d = outs[0] if outs else c
        if _body(d) is None or any(x.kind == K.CXX_METHOD and x.spelling == c.spelling and x.hash != c.hash for x in _kids(p)): return None
        t = src[d.extent.start.offset:d.extent.end.offset].decode(errors="replace"); h = t[:t.index("{")]
        t2 = re.sub(rf"\b(?:{p.spelling}\s*::\s*)?{c.spelling}\b(?=\s*\()", new, h, count=1) + t[t.index("{"):]
        if re.search(rf"\b{c.spelling}\s*\(", t[t.index("{"):]): return None
        if not re.match(r"\s*static\b", t2): t2 = "static " + t2
        end = _semi_end(src, top.extent.end.offset)
        if outs: edits.append((d.extent.start.offset, d.extent.end.offset, ""))
        proto = re.sub(r"\)\s*(?:const\s*)?$", ");", t2[:t2.index("{")].rstrip()) + "\n"
        if "=" in proto: return None
        edits += [(top.extent.start.offset, top.extent.start.offset, proto if p.spelling not in proto.replace(new, "") else f"struct {p.spelling};\n" + proto), (end, end, "\n" + t2 + "\n")]
    gone = [(x[0], x[1]) for x in edits if x[0] != x[1]]
    for x, _ in _walk(u.tu.cursor):
        if x.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or x.referenced is None or x.referenced.canonical.hash != c.canonical.hash or not _mine(x, path): continue
        s, e = x.extent.start.offset, x.extent.end.offset
        if any(g <= s < f for g, f in gone): 
            if outs or c.kind != K.VAR_DECL: return None if c.kind == K.VAR_DECL and not outs else None
            continue
        t = src[s:e].decode(errors="replace")
        if not re.fullmatch(rf"(?:[\w:]+\s*::\s*|\w+\s*(?:\.|->)\s*)*{c.spelling}", t): return None
        edits.append((s, e, new))
    return edits


def plain_objects(path, flags):
    n = 0; skip = set()
    while n < 12:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        held = set()
        for x, _ in _walk(u.tu.cursor):
            if x.kind not in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) or not _mine(x, path): continue
            t = x.type.get_canonical()
            if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
            e = t.get_template_argument_type(0) if re.sub(r"^const ", "", t.spelling).startswith("std::vector<") else t.element_type if t.kind == TK.CONSTANTARRAY else None
            if e is not None and e.get_canonical().kind == TK.RECORD: held.add(e.get_canonical().get_declaration().hash)
        for x, _ in _walk(u.tu.cursor):                    # V85: or that a function gives out
            if x.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(x, path) and x.result_type.get_canonical().kind == TK.RECORD: held.add(x.result_type.get_canonical().get_declaration().hash)
        for x, _ in _walk(u.tu.cursor):                    # V105: or that one is assigned to another: the checked code has that for plain structs only
            if x.kind == K.CALL_EXPR and x.spelling == "operator=" and _mine(x, path) and _kids(x) and (t := _kids(x)[0].type.get_canonical()).kind == TK.RECORD and not any(k.kind == K.CXX_METHOD and k.spelling == "operator=" for k in _kids(t.get_declaration())): held.add(t.get_declaration().hash)
        for c, _ in _walk(u.tu.cursor):                    # V85: or whose methods call each other in a circle over a text: a parser
            if c.kind in CLASS and c.is_definition() and _mine(c, path) and any(k.kind == K.FIELD_DECL and re.sub(r"^const ", "", k.type.get_canonical().spelling).startswith("std::basic_string<char>") for k in _kids(c)):
                ms = {k.canonical.hash: k for k in _kids(c) if k.kind == K.CXX_METHOD and k.is_definition()}
                to = {h: {x.referenced.canonical.hash for x, _ in _walk(k) if x.kind == K.CALL_EXPR and x.referenced is not None} & set(ms) for h, k in ms.items()}
                for _ in ms: to = {h: t | set().union(*(to[x] for x in t)) for h, t in to.items()}
                if any(h in t for h, t in to.items()): held.add(c.hash)
        for c, p in _walk(u.tu.cursor):
            if c.kind in CLASS and c.is_definition() and _mine(c, path) and c.hash in held and c.spelling not in skip and p is not None and p.kind not in CLASS:
                hit = _object(u, c, path)
                if hit: break
                skip.add(c.spelling)
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit)))
        if refused(path, u.src, flags, "plain_objects"): skip.add(c.spelling); continue
        if any(k.kind == K.CONSTRUCTOR for k in _kids(c)) and re.search(rb"(?<![\w.>~])" + c.spelling.encode() + rb"\s*\(", re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', b"", path.read_bytes(), flags=re.S)):
            path.write_bytes(u.src); skip.add(c.spelling); continue        # an object that would be made without its constructor
        n += 1
    return n


def _object(u, c, path):
    src, S = u.src, c.spelling; ks = [k for k in _kids(c) if k.kind != K.CXX_ACCESS_SPEC_DECL]
    fields = [k for k in ks if k.kind == K.FIELD_DECL]; ms = [k for k in ks if k.kind == K.CXX_METHOD]; cs = [k for k in ks if k.kind == K.CONSTRUCTOR]
    if not ms and not cs or len(fields) + len(ms) + len(cs) != len(ks): return None
    text = lambda f: src[f.extent.start.offset:f.extent.end.offset].decode(errors="replace")
    if any(not (_el(f.type) or f.type.get_canonical().spelling.startswith("std::basic_string<char>")) or f.type.is_const_qualified() for f in fields): return None
    if any(m.is_static_method() or m.is_virtual_method() or m.spelling.startswith("operator") or _body(m) is None or not m.is_definition() for m in ms) or any(not k.is_definition() for k in cs): return None
    if len({m.spelling for m in ms}) != len(ms) or any(k.is_copy_constructor() or k.is_move_constructor() for k in cs if hasattr(k, "is_copy_constructor")): return None
    inside = lambda x: c.extent.start.offset <= x.extent.start.offset < c.extent.end.offset
    make = {}
    for i, k in enumerate(cs): make[k.canonical.hash] = f"{S}_make" + (f"_{i + 1}" if i else "")
    if re.search(rb"\b" + S.encode() + rb"_(?:make|" + b"|".join(m.spelling.encode() for m in ms) + rb")\b", src): return None
    fn = {m.canonical.hash: m for m in ms}
    if any(x.kind in (K.CXX_NEW_EXPR,) and x.type.get_canonical().get_pointee().get_canonical().get_declaration().hash == c.hash for x, _ in _walk(u.tu.cursor)): return None

    def rewrite(root, a, b):
        """The text from a to b, an expression or body of one of the class's functions, with its fields and methods named through self."""
        ed = []
        for x, _ in _walk(root):
            s, e = x.extent.start.offset, x.extent.end.offset
            if not (a <= s and e <= b): continue
            if x.kind == K.LAMBDA_EXPR: return None
            # V100: objects made in a method go through the constructor's function too. (Left alone, `return S(a, b);` compiles in C++20 and only fills the fields.)
            if x.kind == K.VAR_DECL and cs and x.type.get_canonical().kind == TK.RECORD and x.type.get_canonical().get_declaration().hash == c.hash:
                at = x.location.offset + len(x.spelling); t = src[at:e].decode(errors="replace"); k = next((q for q, _ in _walk(x) if q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.canonical.hash in make), None)
                if k is None: continue
                m = re.match(r"\s*([({])", t)
                if m: ed.append((at, at + len(m[0].encode()), f" = {make[k.referenced.canonical.hash]}(")); ed += [(e - 1, e, ")")] if m[1] == "{" else []
                elif not t.strip(): ed.append((e, e, f" = {make[k.referenced.canonical.hash]}()"))
                elif not re.match(r"\s*=", t): return None
                continue
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in make or x.kind == K.CXX_FUNCTIONAL_CAST_EXPR and x.type.get_canonical().get_declaration().hash == c.hash:
                q = x if x.kind == K.CALL_EXPR else next((z for z, _ in _walk(x) if z.kind == K.CALL_EXPR and z.referenced is not None and z.referenced.canonical.hash in make), None)
                t = src[s:e].decode(errors="replace"); m = re.match(rf"{S}\s*([({{])", t)
                if q is not None and m: ed.append((s, s + len(m[0].encode()), make[q.referenced.canonical.hash] + "(")); ed += [(e - 1, e, ")")] if m[1] == "{" else []
                elif q is not None and t.startswith("{") and t.endswith("}"): ed += [(s, s + 1, make[q.referenced.canonical.hash] + "("), (e - 1, e, ")")]
            if x.kind == K.CXX_THIS_EXPR and src[s:e] == b"this": 
                q = u.up(x)
                if q is not None and q.kind == K.UNARY_OPERATOR and re.fullmatch(rb"\*\s*this", src[q.extent.start.offset:q.extent.end.offset]) and (root.kind != K.CXX_METHOD or root.result_type.kind != TK.LVALUEREFERENCE):
                    ed.append((q.extent.start.offset, q.extent.end.offset, "self")); continue                # V104: `dot(*this)`
                if q is None or q.kind != K.MEMBER_REF_EXPR: return None
                continue
            if x.kind == K.MEMBER_REF_EXPR and x.referenced is not None and x.referenced.semantic_parent is not None and x.referenced.semantic_parent.hash == c.hash:
                t = src[s:e].decode(errors="replace"); own = re.fullmatch(r"(?:this\s*->\s*)?(\w+)", t)
                if x.referenced.kind == K.FIELD_DECL:
                    if own: ed.append((s, e, f"self.{own[1]}"))
                else:
                    if not own: return None if _call(u, x) is None else None
                    q = _call(u, x)
                    if q is None: return None
                    par = src.index(b"(", e); has = len(list(q.get_arguments())) > 0
                    ed.append((s, par + 1, f"{S}_{own[1]}(self" + (", " if has else "")))
        t = src[a:b]
        for s, e, z in sorted(set(ed), reverse=True): t = t[:s - a] + z.encode() + t[e - a:]
        return t.decode(errors="replace")
    funcs, protos = [], []
    for k in cs:
        h = text(k); b = _body(k); b0 = b.extent.start.offset; ps = h[h.index("(") + 1:]; d = 1; j = 0
        while d: d += {"(": 1, ")": -1}.get(ps[j], 0); j += 1
        params = ps[:j - 1].strip(); il = src[k.extent.start.offset + len(h[:h.index("(") + 1 + j].encode()):b0].decode(errors="replace").strip()
        if "noexcept" in il: il = il.replace("noexcept", "").strip()
        pn = {q.spelling for q in k.get_arguments()}; sets = []
        if il:
            if not il.startswith(":"): return None
            parts, d, cur = [], 0, ""
            for ch in il[1:]:
                d += (ch in "({[") - (ch in ")}]")
                if ch == "," and d == 0: parts.append(cur); cur = ""
                else: cur += ch
            parts.append(cur)
            for q in parts:
                m = re.fullmatch(r"\s*(\w+)\s*[({]\s*(.*?)\s*[)}]\s*", q, re.S)
                if not m or m[1] not in {f.spelling for f in fields}: return None
                names = set(re.findall(r"(?<![\w.>])[A-Za-z_]\w*", re.sub(r'"(?:\\.|[^"\\])*"', "", m[2]))) & {f.spelling for f in fields} - pn
                v = m[2]
                for z in names: v = re.sub(rf"(?<![\w.>]){z}\b", f"self.{z}", v)
                if v: sets.append(f"self.{m[1]} = {v};")
        body = rewrite(b, b0 + 1, b.extent.end.offset - 1)
        if body is None or re.search(r"\breturn\b", body): return None
        # a parameter with the name of a field: the body means the parameter, and so does rewrite, which goes by what is referred to
        funcs.append(f"static {S} {make[k.canonical.hash]}({params}) {{ {S} self; {' '.join(sets)} {body} return self; }}"); protos.append(f"static {S} {make[k.canonical.hash]}({params});")
    for m in ms:
        h = text(m); b = _body(m); i = h.index("(", m.location.offset - m.extent.start.offset); ps = h[i + 1:]; d = 1; j = 0
        while d: d += {"(": 1, ")": -1}.get(ps[j], 0); j += 1
        params = ps[:j - 1].strip(); rt = re.sub(r"\b(?:inline|static|constexpr)\s+", "", h[:m.location.offset - m.extent.start.offset]).strip()
        if m.result_type.get_canonical().kind == TK.LVALUEREFERENCE: return None
        body = rewrite(b, b.extent.start.offset, b.extent.end.offset)
        if body is None: return None
        head = f"static {rt} {S}_{m.spelling}({'const ' if m.is_const_method() else ''}{S}& self{', ' + params if params and params != 'void' else ''})"
        funcs.append(f"{head} {body}"); protos.append(head + ";")
    fs = [f"    {re.sub(r'^mutable ', '', text(f))};" for f in fields]
    if any(k.extent.start.offset == o.extent.start.offset for k in fields for o in fields if k.hash != o.hash): return None
    protos = [re.sub(r"\s*=\s*(?:\"(?:\\.|[^\"\\])*\"|[^,()]+)(?=[,)])", "", q) if False else q for q in protos]
    dflt = any("=" in q[q.index("("):] for q in protos)
    if dflt: funcs = [re.sub(r"\(.*?\)(?= \{)", lambda z: _undefault(z[0]), f, count=1, flags=re.S) for f in funcs]
    end = _semi_end(src, c.extent.end.offset); edits = [(c.extent.start.offset, end, f"struct {S} {{\n" + "\n".join(fs) + "\n};\n" + "\n".join(protos + funcs) + "\n")]
    none = [k for k in cs if not list(k.get_arguments()) or all("=" in src[q.extent.start.offset:q.extent.end.offset].decode(errors="replace") for q in k.get_arguments())]
    for x, p in _walk(u.tu.cursor):
        if not _mine(x, path) or inside(x): continue
        s, e = x.extent.start.offset, x.extent.end.offset
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in fn:
            r = next((k for k in _kids(x) if k.kind == K.MEMBER_REF_EXPR), None)
            if r is None or not _kids(r): return None
            o = _kids(r)[0]; ot = u.text(o); name = x.referenced.spelling; ptr = o.type.get_canonical().kind == TK.POINTER
            a0 = r.extent.end.offset; par = src.index(b"(", a0); has = len([z for z in x.get_arguments() if u.text(z)]) > 0
            edits.append((s, par + 1, f"{S}_{name}({'*' if ptr else ''}{ot}" + (", " if has else "")))
            continue
        if x.kind == K.VAR_DECL and x.type.get_canonical().kind == TK.RECORD and x.type.get_canonical().get_declaration().hash == c.hash and cs:
            t = src[x.location.offset + len(x.spelling):e].decode(errors="replace").strip(); k = next((q for q, _ in _walk(x) if q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.canonical.hash in make), None)
            if k is None: continue
            if t.startswith("("): edits.append((x.location.offset + len(x.spelling), x.location.offset + len(x.spelling) + src[x.location.offset + len(x.spelling):].index(b"(") + 1, f" = {make[k.referenced.canonical.hash]}("))
            elif t == "": edits.append((e, e, f" = {make[k.referenced.canonical.hash]}()"))
            elif t.startswith("{") and t.endswith("}"): edits += [(x.location.offset + len(x.spelling), x.location.offset + len(x.spelling) + src[x.location.offset + len(x.spelling):].index(b"{") + 1, f" = {make[k.referenced.canonical.hash]}("), (e - 1, e, ")")]
            continue
        if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in make or x.kind == K.CXX_FUNCTIONAL_CAST_EXPR and x.type.get_canonical().get_declaration().hash == c.hash:
            t = src[s:e].decode(errors="replace"); q = x if x.kind == K.CALL_EXPR else next((z for z, _ in _walk(x) if z.kind == K.CALL_EXPR and z.referenced is not None and z.referenced.canonical.hash in make), None)
            if q is None: continue
            m = re.match(rf"{S}\s*([({{])", t)
            if m: edits.append((s, s + len(m[0].encode()), make[q.referenced.canonical.hash] + "(")); edits += [(e - 1, e, ")")] if m[1] == "{" else []
            elif t.startswith("{") and t.endswith("}"): edits += [(s, s + 1, make[q.referenced.canonical.hash] + "("), (e - 1, e, ")")]
        if x.kind == K.CALL_EXPR and x.spelling == "emplace_back" and cs and u.is_stmt(x):
            r = next((k for k in _kids(x) if k.kind == K.MEMBER_REF_EXPR), None); vt = r and _kids(r) and _kids(r)[0].type.get_canonical()
            if vt and re.sub(r"^const ", "", vt.spelling).startswith("std::vector<") and vt.get_template_argument_type(0).get_canonical().get_declaration().hash == c.hash:
                k = next((q for q in cs if len(list(q.get_arguments())) == len(list(x.get_arguments()))), None)
                z = list(x.get_arguments())
                if len(z) == 1 and re.sub(r"^const ", "", z[0].type.get_canonical().spelling) == c.type.get_canonical().spelling:                  # V104: a copy of one
                    edits.append((r.extent.end.offset - len("emplace_back"), r.extent.end.offset, "push_back")); continue
                if k is None: return None
                par = src.index(b"(", r.extent.end.offset); edits += [(r.extent.end.offset - len("emplace_back"), par + 1, f"push_back({make[k.canonical.hash]}("), (e, e, ")")]
        if x.kind == K.CALL_EXPR and x.spelling == "resize" or none and x.kind == K.VAR_DECL and re.search(rf"vector<{S}>|{S}\s*\[", x.type.get_canonical().spelling) and re.match(r"\s*\(|\s*\[", src[x.location.offset + len(x.spelling):e].decode(errors="replace")) and none:
            if x.kind == K.VAR_DECL and u.text(none[0]).count("{") and _kids(_body(none[0])): return None
    return edits


def _undefault(t):
    out, d, skip = "", 0, False
    for ch in t:
        if ch in "([{": d += 1
        if ch in ")]}": d -= 1
        if skip and (ch == "," and d == 1 or d == 0): skip = False
        if ch == "=" and d == 1: skip = True; out = out.rstrip()
        if not skip: out += ch
    return out


def _call(u, x):
    p = u.up(x)
    return p if p is not None and p.kind == K.CALL_EXPR else None


def element_refs(path, flags):
    """`f(v[i], x)` where f takes an S& of a vector's item: the item is copied out, handed over, and copied back when f may change it."""
    from struct_values import _peel
    n = 0
    while n < 200:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for x, _ in _walk(u.tu.cursor):
            if x.kind != K.CALL_EXPR or x.referenced is None or x.referenced.kind != K.FUNCTION_DECL or not _mine(x, path) or not _mine(x.referenced, path): continue
            ps = list(x.referenced.get_arguments())
            for i, a in enumerate(x.get_arguments()):
                t = ps[i].type.get_canonical() if i < len(ps) else None
                if t is None or t.kind != TK.LVALUEREFERENCE or t.get_pointee().get_canonical().kind != TK.RECORD: continue
                fs = _strs(t.get_pointee()); y = _elem_any(u, _peel(a))
                if not fs or y is None: continue
                st = u.stmt(x)
                if st is None or u.maybe(x, st) or st.kind == K.RETURN_STMT and not t.get_pointee().is_const_qualified(): continue
                S = t.get_pointee().get_canonical().get_declaration().spelling; v = fresh(u.src, "t"); ind = _indent_at(u.src, st.extent.start.offset); at = u.text(a); pre = ""
                if not re.fullmatch(r"\w+", y[1]):
                    k = fresh(u.src, "k"); pre = f"int {k} = static_cast<int>({y[1]});\n{ind}"; at = f"{y[0]}[{k}]"
                hit = [(st.extent.start.offset, st.extent.start.offset, f"{pre}{S} {v} = {at};\n{ind}"), (a.extent.start.offset, a.extent.end.offset, v)]
                if not t.get_pointee().is_const_qualified():
                    if st.kind == K.IF_STMT:
                        c0 = _kids(st)[0]; w = fresh(u.src, "c"); txt = u.text(c0); r = txt[:a.extent.start.offset - c0.extent.start.offset] + v + txt[a.extent.end.offset - c0.extent.start.offset:]
                        hit = [(st.extent.start.offset, st.extent.start.offset, f"{pre}{S} {v} = {at};\n{ind}bool {w} = {r};\n{ind}{at} = {v};\n{ind}"), (c0.extent.start.offset, c0.extent.end.offset, w)]
                    elif st.kind in (K.DECL_STMT, K.CALL_EXPR, K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) or u.is_stmt(st):
                        e = _whole(u, st)[1]; hit.append((e, e, f"\n{ind}{at} = {v};"))
                    else: hit = None; continue
                break
            if hit: break
        if hit is None: return n
        _apply(path, u.src, sorted(hit))
        if refused(path, u.src, flags, "element_refs"): return n
        n += 1
    return n


def _strs(t):
    d = t.get_canonical().get_declaration(); d = d.get_definition() or d
    ks = [k for k in _kids(d) if k.kind != K.CXX_ACCESS_SPEC_DECL]
    return [k.spelling for k in ks] if ks and all(k.kind == K.FIELD_DECL and (_el(k.type) or k.type.get_canonical().spelling.startswith("std::basic_string<char>")) for k in ks) else None


def _elem_any(u, e):
    """`v[i]` of a std::vector of plain structs, their strings std::string or Str."""
    if e.kind != K.CALL_EXPR or e.spelling != "operator[]": return None
    a = list(e.get_arguments()); t = a[0].type.get_canonical() if a else None
    if t is None or not re.sub(r"^const ", "", t.spelling).startswith("std::vector<") or not _strs(t.get_template_argument_type(0)): return None
    return u.text(a[0]), u.text(a[1]).strip()


def lone_virtuals(path, flags):
    """`virtual` on the functions of a class nothing derives from, and which has no base, does nothing."""
    u = Unit(path, flags); based, edits = set(), []
    if u.errs or b"virtual" not in u.src: return 0
    for c, p in _walk(u.tu.cursor):
        if c.kind == K.CXX_BASE_SPECIFIER:
            d = c.type.get_canonical().get_declaration(); based.add(d.canonical.hash)
            if p is not None: based.add(p.canonical.hash)
    for c, p in _walk(u.tu.cursor):
        if c.kind not in (K.CXX_METHOD, K.DESTRUCTOR) or not _mine(c, path) or c.semantic_parent is None or c.semantic_parent.canonical.hash in based or c.semantic_parent.kind not in CLASS: continue
        m = re.match(rb"\s*virtual\s+", u.src[c.extent.start.offset:])
        if m and not c.is_pure_virtual_method(): edits.append((c.extent.start.offset, c.extent.start.offset + m.end(), ""))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "lone_virtuals") else len(edits)


def constructor_nodes(path, flags):
    """`class Trie { Node* root; public: Trie() { root = heap_new...; } };  Trie t;`: a constructor is not where the checked code may allocate nodes, so
    its body becomes a method, and each `Trie t;` calls it: `Trie t; t.topstack_make();`."""
    n = 0; skip = set()
    while n < 10:
        u = Unit(path, flags); hit = None; src = u.src
        if u.errs: return n
        for k, c in _walk(u.tu.cursor):
            if k.kind != K.CONSTRUCTOR or not _mine(k, path) or c is None or c.kind not in CLASS or c.spelling in skip or _body(k) is None or not k.is_definition(): continue
            b = _body(k); text = u.text(b)
            if "heap_new" not in text and not any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) for x, _ in _walk(b)): continue
            if sum(x.kind == K.CONSTRUCTOR for x in _kids(c)) != 1 or any(x.kind == K.RETURN_STMT for x, _ in _walk(b)): skip.add(c.spelling); continue
            head = src[k.extent.start.offset:b.extent.start.offset].decode(errors="replace"); i = head.index("("); d = 1; j = i + 1
            while d: d += {"(": 1, ")": -1}.get(head[j], 0); j += 1
            params = head[i:j]; init = head[j:].strip(); sets = ""
            if init:                                                      # : head(nullptr), size(0)
                parts = re.findall(r"(\w+)\s*[({]([^(){},]*)[)}]", init)
                if not init.startswith(":") or re.sub(r"(\w+)\s*[({]([^(){},]*)[)}]|[\s,:]", "", init): skip.add(c.spelling); continue
                sets = " ".join(f"{a} = {v};" for a, v in parts if v.strip())
            edits = [(k.extent.start.offset, b.extent.start.offset + 1, f"void topstack_make{params} {{ {sets}")]; ok = True
            for v, p in _walk(u.tu.cursor):
                t = v.type.get_canonical() if v.kind in (K.VAR_DECL, K.FIELD_DECL, K.CXX_NEW_EXPR, K.CXX_TEMPORARY_OBJECT_EXPR if hasattr(K, "CXX_TEMPORARY_OBJECT_EXPR") else K.VAR_DECL) else None
                if t is None: continue
                if t.kind == TK.POINTER: t = t.get_pointee().get_canonical() if v.kind == K.CXX_NEW_EXPR else t
                if t.kind != TK.RECORD or t.get_declaration().hash != c.hash: continue
                if v.kind != K.VAR_DECL or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: ok = False; break
                rest = src[v.location.offset + len(v.spelling):v.extent.end.offset].decode(errors="replace").strip(); m = re.fullmatch(r"\((.*)\)|\{(.*)\}|", rest, re.S)
                if not m: ok = False; break
                e = _whole(u, p)[1]; edits += [(v.location.offset + len(v.spelling), v.extent.end.offset, ""), (e, e, f" {v.spelling}.topstack_make({m[1] or m[2] or ''});")]
            if not ok or len(edits) < 2: skip.add(c.spelling); continue
            hit = c.spelling; break
        if hit is None: return n
        _apply(path, src, sorted(e for e in edits if e[0] != e[1] or e[2]))
        if refused(path, src, flags, "constructor_nodes"): skip.add(hit); continue
        n += 1
    return n


def idle_destructors(path, flags):
    """A destructor that only walks and changes variables of its own, now that a Scope frees the nodes it walked over, goes."""
    n = 0
    while n < 20:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for d, c in _walk(u.tu.cursor):
            if d.kind != K.DESTRUCTOR or not _mine(d, path) or _body(d) is None: continue
            own = {v.hash for v, _ in _walk(d) if v.kind == K.VAR_DECL}; ok = True
            for x, _ in _walk(_body(d)):
                if x.kind in (K.CXX_DELETE_EXPR, K.CXX_NEW_EXPR, K.CXX_THROW_EXPR, K.LAMBDA_EXPR) or x.kind == K.CALL_EXPR and x.spelling not in ("operator[]", "size", "get", "empty"): ok = False; break
                w = _kids(x)[0] if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and u.op(x).endswith("=") and u.op(x) not in ("==", "!=", "<=", ">=") or x.kind == K.UNARY_OPERATOR and re.search(r"\+\+|--", u.text(x)) else None
                if w is not None:
                    while w.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and _kids(w): w = _kids(w)[0]
                    if w.kind != K.DECL_REF_EXPR or w.referenced is None or w.referenced.hash not in own: ok = False; break
            if ok and u.text(_body(d)).strip("{} \n\t"): hit = d; break
        if hit is None: return n
        a, b = hit.extent.start.offset, hit.extent.end.offset; path.write_bytes(u.src[:a] + u.src[b:])
        if refused(path, u.src, flags, "idle_destructors"): return n
        n += 1
    return n

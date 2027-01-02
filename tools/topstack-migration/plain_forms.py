"""V85: everyday C++ written the plain way before the other rules see it. Each rule works on the program as the person wrote it, and leaves what it is not sure of.

  choice_assigns  `x = c ? a : b;` is an if and an else; `a = b = 0;` is two assignments
  stream_ops      a type's own `ostream& operator<<(ostream& o, const T& v)` is a function that prints: `cout << a << v;` -> `cout << a; T_print(v);`
  operator_names  a class's own `+`, `==` and the like are functions with names: `a + b` -> `Vec_plus(a, b)`
  optionals       std::optional of a number is a struct of a bool and the number
  part_copies     `vector<int> L(a.begin() + l, a.begin() + m);` is a loop that copies those elements
  const_tables    a constant table in a function is an ordinary array that nothing changes; one of texts holds strings
  open_fors       `for (; i < n; ++i) { ... }` is a while
  square_tests    a loop's `i * i <= n` is worked out as long long, where it can't overflow; `i <= sqrt(n)` is the same test
  matrix_fields   `T** m;` in a struct, with rows of one length, is one array of rows * columns
  vla_rows        `int d[n][m];` with lengths that are not constants is one array too
  self_returns    a function that only gives back its own first argument returns nothing
"""
from text_type import is_text
import re

import clang.cindex as cl
from certify_rewrites import _parse, _walk, _kids, _txt, _strip, _apply, _mine, _body, _indent_at, _semi_end
from accessors import _pure, _vector

K, TK = cl.CursorKind, cl.TypeKind
BODIES = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)


def _again(rule):
    """Runs a rule until it finds nothing more; a step that does not compile is undone and ends it."""
    def run(path, flags):
        n = 0
        while n < 300:
            tu, errs = _parse(path, flags); src = path.read_bytes()
            if errs: return n
            edits = rule(tu, src, path)
            if not edits: return n
            _apply(path, src, edits)
            if _parse(path, flags)[1]: path.write_bytes(src); return n
            n += 1
        return n
    run.__name__ = rule.__name__
    return run


def _stmts(tu, path):
    for c, _ in _walk(tu.cursor):
        if c.kind == K.COMPOUND_STMT and _mine(c, path):
            for s in _kids(c): yield s


def _op(src, c):
    a, b = _kids(c); return src[a.extent.end.offset:b.extent.start.offset].decode().strip()


@_again
def choice_assigns(tu, src, path):
    for s in _stmts(tu, path):
        x = _strip(s)
        if x.kind not in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) or len(_kids(x)) != 2: continue
        l, r = _kids(x); op = _op(src, x); r0 = _strip(r)
        if not re.fullmatch(r"[-+*/%&|^]?=", op) or not _pure(l, src): continue
        a, b = s.extent.start.offset, _semi_end(src, s.extent.end.offset); ind = _indent_at(src, a)
        if src[b - 1:b] != b";": continue
        if r0.kind == K.CONDITIONAL_OPERATOR and l.type.get_canonical().kind != TK.POINTER and "TYPE" not in str(l.type.kind):
            c, p, q = (_txt(src, z) for z in _kids(r0))
            if any("?" in z and '"' in z for z in (p, q)): continue
            return [(a, b, f"if ({c}) {{\n{ind}    {_txt(src, l)} {op} {p};\n{ind}}} else {{\n{ind}    {_txt(src, l)} {op} {q};\n{ind}}}")]
        if op == "=" and r0.kind == K.BINARY_OPERATOR and len(_kids(r0)) == 2 and _op(src, r0) == "=" and r.type.get_canonical().kind != TK.RECORD:
            m = _kids(r0)[0]; same = m.type.get_canonical().spelling == l.type.get_canonical().spelling
            if not _pure(m, src) or not same: continue
            return [(a, b, f"{_txt(src, r0)};\n{ind}{_txt(src, l)} = {_txt(src, m)};")]


def _operands(c, src):
    """The stream and the operands of `s << a << b`, each a cursor."""
    out = []; c = _strip(c)
    while c.kind == K.CALL_EXPR and c.spelling == "operator<<":
        a = list(c.get_arguments())
        if len(a) == 1:                                                  # the stream's own member function
            ks = _kids(c); s = ks[0]
            while s.kind in (K.MEMBER_REF_EXPR, K.UNEXPOSED_EXPR) and _kids(s): s = _kids(s)[0]
            a = [s, a[0]]
        if len(a) != 2: return None
        out.append((a[1], c)); c = _strip(a[0])
        while c.kind == K.UNEXPOSED_EXPR and len(_kids(c)) == 1: c = _strip(_kids(c)[0])
    return c, out[::-1]


class _Named:
    def __init__(self, n): self.spelling = n


@_again
def stream_ops(tu, src, path):
    ops = {}
    for f, _ in _walk(tu.cursor):
        if f.kind != K.FUNCTION_DECL or f.spelling != "operator<<" or not _mine(f, path): continue
        ps = list(f.get_arguments())
        if len(ps) != 2 or "basic_ostream<char>" not in ps[0].type.get_canonical().spelling: continue
        T = ps[1].type.get_canonical(); T = T.get_pointee() if T.kind == TK.LVALUEREFERENCE else T
        d = T.get_declaration()
        if re.match(r"(?:const )?std::(?:vector|pair)<", T.spelling): d = _Named({"std::vector": "topstack_vector", "std::pair": "topstack_pair"}[T.spelling.replace("const ", "").split("<")[0]])
        elif d.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not _mine(d, path): return None
        ops.setdefault(f.canonical.hash, []).append((f, ps, d))
    if not ops: return None
    kinds = [fs[0][2].spelling for fs in ops.values()]
    def part(q):                                                                            # V95: one for vector<int> and one for vector<double>
        t = q.type.get_canonical(); t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t; n = re.match(r"(?:const )?std::(vector|pair)<", t.spelling)
        return "_" + re.sub(r"\W+", "_", t.get_template_argument_type(0).get_canonical().spelling) if n and kinds.count("topstack_" + n[1]) > 1 else ""
    edits = []
    for h, fs in ops.items():
        for f, ps, d in fs:
            friend = f.lexical_parent is not None and f.lexical_parent.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.FRIEND_DECL)
            if friend or not f.is_definition(): return None                # a friend: left as written
            b = _body(f); sts = _kids(b); o, v = ps[0].spelling, ps[1].spelling
            if not sts or sts[-1].kind != K.RETURN_STMT or any(x.kind == K.RETURN_STMT for s in sts[:-1] for x, _ in _walk(s)): return None
            # the stream is only ever printed to
            for x, p in _walk(b):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == ps[0].hash: edits.append((x.extent.start.offset, x.extent.end.offset, "std::cout"))
                if x.kind == K.MEMBER_REF_EXPR and _kids(x) and _strip(_kids(x)[0]).kind == K.DECL_REF_EXPR and _strip(_kids(x)[0]).referenced.hash == ps[0].hash and x.spelling != "operator<<": return None
            last = _kids(sts[-1])[0]; ra = sts[-1].extent.start.offset
            if _strip(last).kind == K.DECL_REF_EXPR: edits = [e for e in edits if not ra <= e[0] < sts[-1].extent.end.offset] + [(ra, _semi_end(src, sts[-1].extent.end.offset), "")]
            else: edits.append((ra, last.extent.start.offset, ""))
            edits.append((f.extent.start.offset, f.get_arguments and next(iter(f.get_arguments())).extent.start.offset, f"void {d.spelling}{part(ps[1])}_print("))
            edits.append((ps[0].extent.start.offset, ps[1].extent.start.offset, ""))
    names = {h: fs[0][2].spelling + part(fs[0][1][1]) + "_print" for h, fs in ops.items()}
    if any(re.search(rb"\b" + n.encode() + rb"\b", src) for n in names.values()): return None
    done = set()
    for s in _stmts(tu, path):
        got = [x for x, _ in _walk(s) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in names]
        if not got: continue
        if s.kind == K.RETURN_STMT and s.extent.start.offset < 0: return None
        chain = s if s.kind != K.RETURN_STMT else _kids(s)[0]
        if s.kind in (K.IF_STMT, K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.COMPOUND_STMT, K.SWITCH_STMT): continue     # its inner statements come by themselves
        o = _operands(chain, src)
        if o is None: return None
        st, xs = o; inside = any(f.extent.start.offset <= s.extent.start.offset < f.extent.end.offset for fs in ops.values() for f, _, _ in fs)
        if not inside and _txt(src, st).replace("std::", "") != "cout": return None
        ind = _indent_at(src, s.extent.start.offset); out, run = [], []
        def text(c):
            a, b = c.extent.start.offset, c.extent.end.offset; t = src[a:b]
            for x, y, n in sorted([e for e in edits if a <= e[0] and e[1] <= b], reverse=True): t = t[:x - a] + n.encode() + t[y - a:]
            return t.decode()
        for e, call in xs:
            if call.referenced is not None and call.referenced.canonical.hash in names:
                if run: out.append("std::cout << " + " << ".join(run) + ";"); run = []
                out.append(f"{names[call.referenced.canonical.hash]}({text(e)});")
            else: run.append(text(e))
        if run: out.append("std::cout << " + " << ".join(run) + ";")
        a, b = s.extent.start.offset, _semi_end(src, s.extent.end.offset)
        edits = [e for e in edits if not (a <= e[0] and e[1] <= b)] + [(a, b, ("\n" + ind).join(out))]
        done |= {g.extent.start.offset for g in got}
    allc = {x.extent.start.offset for x, _ in _walk(tu.cursor) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in names}
    if allc - done: return None                                          # used some other way
    return sorted(set(edits))


@_again
def optionals(tu, src, path):
    M = re.compile(r"(?:const )?std::optional<(int|bool|char|double|float|long|unsigned int|unsigned long|long long)>(?: &)?")
    def opt(t):
        m = M.fullmatch(t.get_canonical().spelling); return m and m[1]
    edits, kinds, ors = [], set(), set()
    if b"optional" not in src: return None
    parent = {}
    for c, p in _walk(tu.cursor): parent[(c.extent.start.offset, c.extent.end.offset, c.kind)] = p
    name = lambda T: "topstack_opt_" + T.replace(" ", "_")
    zero = {"bool": "false", "char": "'\\0'", "double": "0.0", "float": "0.0f"}
    for f, _ in _walk(tu.cursor):
        if f.kind in (K.FIELD_DECL, K.PARM_DECL) and _mine(f, path) and opt(f.type) and f.kind == K.FIELD_DECL: return None
        if f.kind not in BODIES or not _mine(f, path): continue
        T = opt(f.result_type)
        if T:
            t = src[f.extent.start.offset:f.location.offset]; m = re.search(rb"(?:std::)?optional\s*<[^<>]*>\s*(?=(?:\w+::)*\Z)", t)
            if not m: return None
            a = f.extent.start.offset + m.start(); edits.append((a, a + len(m[0].rstrip()), name(T))); kinds.add(T)
            if f.is_definition():
                for r, _ in _walk(_body(f)):
                    if r.kind != K.RETURN_STMT: continue
                    e = _kids(r)[0]; t = _txt(src, e)
                    if re.fullmatch(r"(?:std::)?nullopt|\{\s*\}", t): edits.append((e.extent.start.offset, e.extent.end.offset, name(T) + "{false, " + zero.get(T, "0") + "}"))
                    elif opt(_strip(e).type) and _strip(e).kind in (K.DECL_REF_EXPR, K.CALL_EXPR) and not _kids(_strip(e)) : continue
                    else:
                        if any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) and opt(x.type) for x, _ in _walk(e)): return None
                        edits.append((e.extent.start.offset, e.extent.end.offset, name(T) + "{true, static_cast<" + T + ">(" + t.strip("{}") + ")}"))
    seen = set()
    for c, p in _walk(tu.cursor):
        if not _mine(c, path): continue
        if c.kind in (K.VAR_DECL, K.PARM_DECL) and opt(c.type):
            T = opt(c.type); t = src[c.extent.start.offset:c.location.offset].decode(); kinds.add(T)
            if "&" in t: return None
            edits.append((c.extent.start.offset, c.location.offset, name(T) + " "))
            init = [k for k in _kids(c) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
            if init and not any(x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path) for x, _ in _walk(init[0])) and src[c.location.offset + len(c.spelling):c.extent.end.offset].strip(): return None
        if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and opt(c.referenced.type):
            q = p
            while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q = parent.get((q.extent.start.offset, q.extent.end.offset, q.kind)) if parent.get((q.extent.start.offset, q.extent.end.offset, q.kind)) is not q else None
            a, b = c.extent.start.offset, c.extent.end.offset; after = src[b:b + 20].decode(errors="replace"); before = src[max(0, a - 2):a].decode(errors="replace")
            if (a, b) in seen: continue
            seen.add((a, b))
            m = re.match(r"\s*\.\s*(has_value|value)\s*\(\s*\)", src[b:b + 40].decode(errors="replace"))
            if m: edits.append((b, b + len(m[0]), ".has" if m[1] == "has_value" else ".value"))
            elif (m := re.match(rb"\s*\.\s*value_or\s*\(", src[b:b + 40])): edits += [(a, a, f"topstack_or_{opt(c.referenced.type).replace(' ', '_')}("), (b, b + len(m[0]), ", ")]; ors.add(opt(c.referenced.type))      # V102
            elif before.endswith("*") and re.match(r"\s*[;,)<>+\-*/%=!]", after) and re.search(r"(?:^|[(,=<>+\-*/%&|!;{]|return)\s*\*$", src[max(0, a - 12):a].decode(errors="replace")): edits += [(a - 1, a, ""), (b, b, ".value")]
            elif re.match(r"\s*(\)|&&|\|\||\?)", after) and re.search(r"(?:[(!]|&&|\|\|)\s*$", src[max(0, a - 6):a].decode(errors="replace")): edits.append((b, b, ".has"))
            else: return None
        if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.kind in BODIES and _mine(c.referenced, path) and opt(c.type):
            after = src[c.extent.end.offset:c.extent.end.offset + 4].decode(errors="replace")
            m = re.match(rb"\s*\.\s*value_or\s*\(", src[c.extent.end.offset:c.extent.end.offset + 40])
            if m: a = c.extent.start.offset; b = c.extent.end.offset; edits += [(a, a, f"topstack_or_{opt(c.type).replace(' ', '_')}("), (b, b + len(m[0]), ", ")]; ors.add(opt(c.type)); kinds.add(opt(c.type)); continue
            if re.match(r"\s*\)", after) and re.search(r"(?:if|while)\s*\(\s*!?\s*$", src[max(0, c.extent.start.offset - 12):c.extent.start.offset].decode(errors="replace")): edits.append((c.extent.end.offset, c.extent.end.offset, ".has"))
    if not edits: return None
    first = min([c.extent.start.offset for c in _kids(tu.cursor) if _mine(c, path) and c.kind not in (K.USING_DIRECTIVE, K.USING_DECLARATION, K.INCLUSION_DIRECTIVE, K.MACRO_DEFINITION, K.MACRO_INSTANTIATION)])
    edits.append((first, first, "".join(f"struct {name(T)} {{ bool has = false; {T} value = {zero.get(T, '0')}; }};\n" + (f"static {T} topstack_or_{T.replace(' ', '_')}({name(T)} o, {T} other) {{ if (o.has) {{ return o.value; }} return other; }}\n" if T in ors else "") for T in sorted(kinds))))
    return sorted(set(edits))


NAMES = {"+": "plus", "-": "minus", "*": "times", "/": "over", "%": "modulo", "==": "same_as", "!=": "differs_from", "<": "less_than", ">": "more_than", "<=": "at_most", ">=": "at_least",
         "+=": "add", "-=": "subtract", "*=": "scale", "/=": "divide"}


def _brace_type(edits, f, src, T):
    """`return {a, b};` in a function that gives out a struct says which."""
    for r, _ in _walk(_body(f)):
        if r.kind == K.RETURN_STMT and _kids(r) and (e := _kids(r)[0]) is not None and src[e.extent.start.offset:e.extent.start.offset + 1] == b"{": edits.append((e.extent.start.offset, e.extent.start.offset, T))


def operator_names(path, flags):
    """A class's own operators are functions with names: `a + b * 2` -> `Vec_plus(a, Vec_times(b, 2))`."""
    tu, errs = _parse(path, flags); src = path.read_bytes()
    if errs or b"operator" not in src: return 0
    library = re.search(rb"\b(?:priority_queue|sort|set|map|find|min|max|count|unique|lower_bound|upper_bound|nth_element|min_element|max_element|equal|less|greater)\s*[<(]", src)
    ops, edits, names = {}, [], {}
    for f, _ in _walk(tu.cursor):
        if f.kind not in (K.CXX_METHOD, K.FUNCTION_DECL) or not f.spelling.startswith("operator") or not _mine(f, path): continue
        o = f.spelling[8:].strip(); ps = list(f.get_arguments()); own = f.kind == K.CXX_METHOD
        if o not in NAMES or len(ps) + own != 2: continue
        if o in ("<", ">", "<=", ">=", "==", "!=") and library: continue
        cls = f.semantic_parent if own else None
        if not own:
            t = ps[0].type.get_canonical(); t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t; cls = t.get_declaration()
            if f.lexical_parent.kind in (K.CLASS_DECL, K.STRUCT_DECL): continue
        if cls.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not _mine(cls, path) or not f.is_definition() or f.semantic_parent.hash != f.lexical_parent.hash: continue
        if own and (any(k.kind in (K.CXX_BASE_SPECIFIER, K.DESTRUCTOR) for k in _kids(cls)) or f.is_virtual_method() or cls.semantic_parent.kind in (K.CLASS_DECL, K.STRUCT_DECL)): continue
        rt = f.result_type.get_canonical()
        if rt.kind == TK.LVALUEREFERENCE:
            if o not in ("+=", "-=", "*=", "/="): continue
            rs = [r for r, _ in _walk(_body(f)) if r.kind == K.RETURN_STMT]
            if len(rs) != 1 or _kids(_body(f))[-1].hash != rs[0].hash or _txt(src, _kids(rs[0])[0]) != ("*this" if own else ps[0].spelling): continue
        ops[f.canonical.hash] = (f, o, ps, own, cls)
    if not ops: return 0
    calls = {}
    parent = {}
    for c, p in _walk(tu.cursor):
        parent[c.hash] = p
        if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in ops: calls.setdefault(c.referenced.canonical.hash, []).append((c, p))
    # an operator that gives its object back is only a statement of its own
    for h, (f, o, ps, own, cls) in list(ops.items()):
        if f.result_type.get_canonical().kind == TK.LVALUEREFERENCE and any(p is None or p.kind != K.COMPOUND_STMT for _, p in calls.get(h, [])): del ops[h]
    taken = {}
    for h, (f, o, ps, own, cls) in sorted(ops.items(), key=lambda x: x[1][0].extent.start.offset):
        n = f"{cls.spelling}_{NAMES[o]}"
        if n in taken.values() or re.search(rb"\b" + n.encode() + rb"\b", src): n += "_" + re.sub(r"\W+", "_", ps[-1].type.get_canonical().spelling.replace("const ", "").rstrip(" &")).strip("_")
        if n in taken.values() or re.search(rb"\b" + n.encode() + rb"\b", src): return 0
        taken[h] = n
    if not taken: return 0
    def text(a, b, root):
        """src[a:b], under root, with the operators in it called by name."""
        eds = []
        def visit(c):
            if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in taken:
                x, y = list(c.get_arguments()); eds.append((c.extent.start.offset, c.extent.end.offset, f"{taken[c.referenced.canonical.hash]}({text(x.extent.start.offset, x.extent.end.offset, x)}, {text(y.extent.start.offset, y.extent.end.offset, y)})")); return
            for k in _kids(c): visit(k)
        visit(root); t = src[a:b]
        for s, e, z in sorted(set(e for e in eds if a <= e[0] and e[1] <= b), reverse=True): t = t[:s - a] + z.encode() + t[e - a:]
        return t.decode()
    def bare(t):                                           # `(a + b)` as an argument
        return t
    moved = []                                             # methods become functions behind their class
    inside = []
    for h in taken:
        f, o, ps, own, cls = ops[h]; b = _body(f); a0, b0 = f.extent.start.offset, f.extent.end.offset
        rt = "void" if f.result_type.get_canonical().kind == TK.LVALUEREFERENCE else src[f.extent.start.offset:src.index(b"operator", a0)].decode().strip()
        rt = re.sub(r"\b(?:inline|constexpr|friend|static)\s+", "", rt); body = text(b.extent.start.offset, b.extent.end.offset, b)
        if not own:
            if rt == "void": body = body[:body.rindex("return")].rstrip() + "\n}"
            if re.search(r"\breturn\s*\{", body): body = re.sub(r"\breturn\s*\{", f"return {f.result_type.get_canonical().spelling}{{", body)
            edits.append((a0, b0, f"{rt} {taken[h]}({', '.join(_txt(src, p) for p in ps)}) {body}")); inside.append((a0, b0)); continue
        me = "self"; 
        if re.search(r"\bself\b", _txt(src, f)): return 0
        # fields and `this` through the parameter
        eds = []; base = b.extent.start.offset
        for x, q in _walk(b):
            s, e = x.extent.start.offset, x.extent.end.offset
            if x.kind == K.CXX_THIS_EXPR and src[s:e] == b"this":
                if src[s:s + 6] == b"this->": continue
                if src[s - 1:s] == b"*": eds.append((s - 1, e, me)); continue
                return 0
            if x.kind == K.MEMBER_REF_EXPR and x.referenced is not None and x.referenced.semantic_parent is not None and x.referenced.semantic_parent.hash == cls.hash and re.fullmatch(r"(?:this\s*->\s*)?\w+", src[s:e].decode()):
                eds.append((s, e, f"{me}.{x.spelling}"))
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in taken: return 0       # one that uses another: left
        t = src[base:b.extent.end.offset]
        for s, e, z in sorted(set(eds), reverse=True): t = t[:s - base] + z.encode() + t[e - base:]
        body = t.decode()
        if rt == "void": body = body[:body.rindex("return")].rstrip() + "\n}"
        body = re.sub(r"\breturn\s*\{", f"return {f.result_type.get_canonical().spelling}{{", body)
        w = "const " if f.is_const_method() else ""; other = _txt(src, ps[0])
        if rt == "void" and all(len({_txt(src, z) for z in c.get_arguments()}) == 2 and all(re.fullmatch(r"\w+", _txt(src, z)) for z in c.get_arguments()) for c, _ in calls.get(h, [])): other = re.sub(r"^const\s+(.*?)\s*&\s*(?=\w+$)", r"\1 ", other)
        moved.append((cls, f"{rt} {taken[h]}({w}{cls.spelling}& {me}, {other}) {body}")); edits.append((a0, b0, "")); inside.append((a0, b0))
        if cls.kind == K.CLASS_DECL:
            br = src.find(b"{", cls.location.offset); edits.append((br + 1, br + 1, " public:"))
            edits += [(k.extent.start.offset, k.extent.end.offset, "public:") for k in _kids(cls) if k.kind == K.CXX_ACCESS_SPEC_DECL and not src[k.extent.start.offset:].startswith(b"public")]
    for cls in {c.hash: c for c, _ in moved}.values():
        e = _semi_end(src, cls.extent.end.offset); edits.append((e, e, "".join("\n" + t for c, t in moved if c.hash == cls.hash)))
    for h, cs in calls.items():
        if h not in taken: continue
        for c, p in cs:
            q = p; outer = False
            while q is not None:
                if q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.canonical.hash in taken: outer = True
                q = parent.get(q.hash)
            if outer or any(a <= c.extent.start.offset < b for a, b in inside): continue
            edits.append((c.extent.start.offset, c.extent.end.offset, text(c.extent.start.offset, c.extent.end.offset, c)))
    _apply(path, src, sorted(set(edits)))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(taken)


@_again
def part_copies(tu, src, path):
    from array_rewrites import fresh
    for s in _stmts(tu, path):
        if s.kind != K.DECL_STMT or not all(k.kind == K.VAR_DECL and _vector(k.type) for k in _kids(s)): continue
        vs = _kids(s); a, b = s.extent.start.offset, _semi_end(src, s.extent.end.offset); ind = _indent_at(src, a); hit = False; out = []
        ty = src[a:vs[0].location.offset].decode().strip()
        for v in vs:
            t = src[v.location.offset:v.extent.end.offset].decode()
            m = re.fullmatch(r"(\w+)\s*[({]\s*(\w+(?:\.\w+)*)\.c?begin\(\)\s*(?:\+\s*(.+?))?\s*,\s*(\w+(?:\.\w+)*)\.c?(begin|end)\(\)\s*(?:([-+])\s*(.+?))?\s*[)}]", t, re.S)
            if not m or m[2] != m[4] or m[1] == m[2]: out.append(f"{ty} {t};"); continue
            hit = True; k, n = fresh(src, "k"), fresh(src, "n")
            lo = m[3] or "0"; hi = f"static_cast<int>({m[2]}.size())" if m[5] == "end" else "0"
            if m[7]: hi = (m[7] if hi == "0" and m[6] == "+" else f"{hi} {m[6]} ({m[7]})")
            out += [f"{ty} {m[1]};", f"int {n} = static_cast<int>({hi});", f"for (int {k} = static_cast<int>({lo}); {k} < {n}; ++{k}) {{ {m[1]}.push_back({m[2]}[{k}]); }}"]
        if hit and "auto" not in ty: return [(a, b, ("\n" + ind).join(out))]


@_again
def const_tables(tu, src, path):
    for s in _stmts(tu, path):
        if s.kind != K.DECL_STMT or len(_kids(s)) != 1 or _kids(s)[0].kind != K.VAR_DECL: continue
        v = _kids(s)[0]; t = v.type.get_canonical()
        if t.kind != TK.CONSTANTARRAY: continue
        e = t.element_type.spelling; a = v.extent.start.offset; head = src[s.extent.start.offset:v.location.offset].decode()
        il = [k for k in _kids(v) if k.kind == K.INIT_LIST_EXPR] or [y for k in _kids(v) if k.kind == K.UNEXPOSED_EXPR for y in _kids(k) if y.kind == K.INIT_LIST_EXPR]
        if not il: continue
        if is_text(e) and re.fullmatch(r"(?:const\s+)?(?:std::)?string\s+", head):
            z = v.location.offset + len(v.spelling); m = re.match(rb"\s*\[[^\]]*\]\s*=?", src[z:]); n = len(_kids(il[0]))
            if m and n == t.element_count: return [(s.extent.start.offset, v.location.offset, "std::vector<std::string> "), (z, z + len(m[0]), " =")] + ([] if b"<vector>" in src else [(0, 0, "#include <vector>\n")])
            continue
        if re.fullmatch(r"const char \*(?: ?const)?", e):
            if not all(any(z.kind == K.STRING_LITERAL for z, _ in _walk(k)) for k in _kids(il[0])): continue
            # used only to print it, or as a string's next part
            used = [(c, p) for c, p in _walk(tu.cursor) if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.hash == v.hash]
            if any(p is None or p.kind not in (K.ARRAY_SUBSCRIPT_EXPR, K.UNEXPOSED_EXPR) for _, p in used): continue
            if b"printf" in src: continue
            z = v.location.offset + len(v.spelling); m = re.match(rb"\s*\[[^\]]*\]", src[z:])
            if not m: continue
            return [(s.extent.start.offset, v.location.offset, "std::vector<std::string> "), (z, z + len(m[0]), "")] + [(0, 0, f"#include <{h}>\n") for h in ("string", "vector") if f"<{h}>".encode() not in src]
        m = re.match(r"(?:static\s+)?(?:const|constexpr)\s+(?!char\b)(?=\w)", head)
        if m and "static" not in head and t.element_type.kind not in (TK.RECORD, TK.POINTER, TK.CONSTANTARRAY) and "auto" not in head:
            if any(c.kind == K.LAMBDA_EXPR for c, _ in _walk(tu.cursor)): continue
            used = [p for c, p in _walk(tu.cursor) if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.hash == v.hash]
            return [(s.extent.start.offset, s.extent.start.offset + len(m[0]), "")]


@_again
def open_fors(tu, src, path):
    for s in _stmts(tu, path):
        if s.kind != K.FOR_STMT: continue
        t = _txt(src, s); m = re.match(r"for\s*\(\s*;", t); ks = _kids(s)
        if not m or len(ks) != 3 or ks[-1].kind != K.COMPOUND_STMT: continue
        c, i, b = ks
        def skips(x, top=True):
            return any(k.kind == K.CONTINUE_STMT or k.kind not in (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.LAMBDA_EXPR) and skips(k) for k in _kids(x))
        if skips(b): continue
        if src[s.extent.start.offset + len(m[0]):c.extent.start.offset].strip() or src[c.extent.end.offset:i.extent.start.offset].strip() != b";": continue
        a, e = s.extent.start.offset, b.extent.end.offset; ind = _indent_at(src, a); inner = src[b.extent.start.offset + 1:e - 1].decode().rstrip()
        return [(a, e, f"while ({_txt(src, c)}) {{{inner}\n{ind}    {_txt(src, i)};\n{ind}}}")]


def split_objects(path, flags):
    """A function that calls itself takes an object's fields one by one (`dfs(u, g)` -> `dfs(u, g.all, g.ends)`): certified recursion takes numbers, pointers and
    buffers, not objects. The functions it hands the object on to change with it."""
    tu, errs = _parse(path, flags); src = path.read_bytes()
    if errs: return 0
    fns = {f.canonical.hash: f for f, _ in _walk(tu.cursor) if f.kind == K.FUNCTION_DECL and f.is_definition() and _mine(f, path)}
    calls = {h: [c for c, _ in _walk(_body(f)) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in fns] for h, f in fns.items()}
    reach = {h: {c.referenced.canonical.hash for c in cs} for h, cs in calls.items()}
    changed = True
    while changed:
        changed = False
        for h in reach:
            new = set().union(reach[h], *(reach[x] for x in reach[h]))
            if new != reach[h]: reach[h] = new; changed = True
    def plain(t):
        """The struct of `S&`, S only fields that are buffers and numbers."""
        t = t.get_canonical()
        if t.kind != TK.LVALUEREFERENCE: return None
        d = t.get_pointee().get_declaration()
        if d.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not _mine(d, path) or t.get_pointee().is_const_qualified(): return None
        ks = _kids(d)
        if not ks or any(k.kind != K.FIELD_DECL for k in ks) or not any(re.search(r"topstack::(?:GrowBuf<|Str\b)", k.type.get_canonical().spelling) for k in ks): return None
        ok = all(k.type.get_canonical().spelling.startswith("topstack::GrowBuf<") or re.fullmatch(r"topstack::Str|(?:unsigned )?(?:int|long|char|bool|double|float|short)", k.type.get_canonical().spelling) for k in ks)
        return ks if ok else None
    todo = {(h, i) for h, f in fns.items() if h in reach[h] for i, p in enumerate(f.get_arguments()) if plain(p.type)}
    if not todo: return 0
    grow = True
    while grow:
        grow = False
        for h, i in list(todo):
            p = list(fns[h].get_arguments())[i]
            for c in calls[h]:
                for j, a in enumerate(c.get_arguments()):
                    a = _strip(a)
                    if a.kind == K.DECL_REF_EXPR and a.referenced is not None and a.referenced.hash == p.hash:
                        k = (c.referenced.canonical.hash, j)
                        if k not in todo:
                            if not plain(list(fns[k[0]].get_arguments())[j].type): return 0
                            todo.add(k); grow = True
    edits = []
    decls = [c for c, _ in _walk(tu.cursor) if c.kind == K.FUNCTION_DECL and _mine(c, path) and c.canonical.hash in {h for h, _ in todo}]
    params = {}
    for d in decls:
        for i, p in enumerate(d.get_arguments()):
            if (d.canonical.hash, i) not in todo: continue
            ks = plain(p.type); n = p.spelling or f"topstack_o{i}"
            if any(re.search(rb"\b" + f"{n}_{k.spelling}".encode() + rb"\b", src[d.extent.start.offset:d.extent.end.offset]) for k in ks): return 0
            edits.append((p.extent.start.offset, p.extent.end.offset, ", ".join(f"{k.type.spelling}{'' if k.type.get_canonical().spelling == 'topstack::Str' else '&'} {n}_{k.spelling}" for k in ks)))
            if d.is_definition(): params[p.hash] = ks
    done = set()
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or not _mine(c, path) or c.referenced is None: continue
        for j, a in enumerate(c.get_arguments()):
            if (c.referenced.canonical.hash, j) not in todo: continue
            a = _strip(a); ks = plain(list(fns[c.referenced.canonical.hash].get_arguments())[j].type); t = _txt(src, a)
            if a.kind == K.DECL_REF_EXPR and a.referenced.hash in params: z = ", ".join(f"{t}_{k.spelling}" for k in ks); done.add(a.extent.start.offset)
            elif re.fullmatch(r"\w+(?:\.\w+)*", t): z = ", ".join(f"{t}.{k.spelling}" for k in ks)
            else: return 0
            edits.append((a.extent.start.offset, a.extent.end.offset, z))
    for c, p in _walk(tu.cursor):
        if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.hash in params and _mine(c, path) and c.extent.start.offset not in done:
            if p is None or p.kind != K.MEMBER_REF_EXPR: return 0
            if p.type.get_canonical().spelling == "topstack::Str" and re.match(rb"\s*(?:=(?!=)|\+=|\.\s*(?!size|empty|substr|find|starts|ends|front|back)\w+\s*\()", src[p.extent.end.offset:p.extent.end.offset + 40]): return 0      # a text that changes
            edits.append((c.extent.end.offset, p.extent.end.offset, "_" + p.spelling))
    _apply(path, src, sorted(set(edits)))
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(todo)


_CTYPE = {"isdigit": "{0} >= '0' && {0} <= '9'", "isupper": "{0} >= 'A' && {0} <= 'Z'", "islower": "{0} >= 'a' && {0} <= 'z'",
          "isalpha": "({0} >= 'a' && {0} <= 'z') || ({0} >= 'A' && {0} <= 'Z')",
          "isalnum": "({0} >= 'a' && {0} <= 'z') || ({0} >= 'A' && {0} <= 'Z') || ({0} >= '0' && {0} <= '9')",
          "isspace": "{0} == ' ' || ({0} >= '\\t' && {0} <= '\\r')"}


def char_tests(path, flags):
    """`isdigit(c)` in a test is what it means in the "C" locale, which a program has unless it asks for another: `(c >= '0' && c <= '9')`."""
    tu, errs = _parse(path, flags); src = path.read_bytes(); edits = []
    if errs or re.search(rb"\b(setlocale|locale)\b", src): return 0
    parent = {}
    for c, p in _walk(tu.cursor):
        parent[c.hash] = p
        if c.kind != K.CALL_EXPR or c.spelling not in _CTYPE or not _mine(c, path) or c.referenced is None or _mine(c.referenced, path): continue
        a = list(c.get_arguments())
        if len(a) != 1: continue
        x = _strip(a[0])
        while x.kind in (K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.UNEXPOSED_EXPR, K.PAREN_EXPR) and _kids(x): x = _strip(_kids(x)[-1])
        if x.type.get_canonical().spelling.replace("const ", "") not in ("char", "int", "unsigned char") or not _pure(x, src): continue
        q, below = p, c
        while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q, below = parent.get(q.hash), q
        ks = _kids(q) if q is not None else []
        test = q is not None and (q.kind in (K.IF_STMT, K.WHILE_STMT, K.CONDITIONAL_OPERATOR) and ks[0].hash == below.hash or q.kind == K.UNARY_OPERATOR and src[q.extent.start.offset:q.extent.start.offset + 1] == b"!"
                                  or q.kind == K.BINARY_OPERATOR and _op(src, q) in ("&&", "||") or q.kind == K.FOR_STMT and len(ks) > 2 and below.hash in (ks[0].hash, ks[1].hash)
                                  or q.kind == K.VAR_DECL and q.type.get_canonical().kind == TK.BOOL)
        if test: edits.append((c.extent.start.offset, c.extent.end.offset, "(" + _CTYPE[c.spelling].format(_txt(src, x) if re.fullmatch(r"[\w.]+(\[\w+\])?", _txt(src, x)) else f"({_txt(src, x)})") + ")"))
    if not edits: return 0
    _apply(path, src, [e for e in edits if not any(o is not e and o[0] <= e[0] and e[1] <= o[1] for o in edits)])
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


@_again
def named_objects(tu, src, path):
    """`Parser(text).parse()` in a statement: the object gets a name first."""
    from array_rewrites import fresh
    from certify_rewrites import _conditional_part
    for s in _stmts(tu, path):
        if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT, K.IF_STMT): continue
        up = {x.hash: p for x, p in _walk(s)}
        for x, p in _walk(s):
            if x.kind != K.CALL_EXPR or not x.referenced or x.referenced.kind != K.CXX_METHOD or not _mine(x.referenced, path): continue
            m = _kids(x)[0]
            if m.kind != K.MEMBER_REF_EXPR or not _kids(m): continue
            o = _kids(m)[0]
            while o.kind == K.UNEXPOSED_EXPR and len(_kids(o)) == 1: o = _kids(o)[0]
            cls = x.referenced.semantic_parent; t = _txt(src, o)
            if not re.match(rf"{cls.spelling}\s*[({{]", t) or o.kind not in (K.CALL_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.UNEXPOSED_EXPR) or _conditional_part(x, s, up): continue
            if any(k.kind == K.DESTRUCTOR for k in _kids(cls)): continue
            n = fresh(src, "o"); a = s.extent.start.offset
            return [(a, a, f"{cls.spelling} {n}{t[len(cls.spelling):].lstrip()};\n{_indent_at(src, a)}"), (o.extent.start.offset, o.extent.end.offset, n)]


@_again
def counted_places(tu, src, path):
    """`a[k++] = c ? x : y;` counts k after the statement; the choice can then be an if."""
    for s in _stmts(tu, path):
        x = _strip(s)
        if x.kind not in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) or len(_kids(x)) != 2: continue
        l, r = _kids(x)
        if _strip(r).kind != K.CONDITIONAL_OPERATOR: continue
        for u, _ in _walk(l):
            if u.kind != K.UNARY_OPERATOR or not _txt(src, u).endswith(("++", "--")): continue
            v = _strip(_kids(u)[0])
            if v.kind != K.DECL_REF_EXPR or sum(1 for z, _ in _walk(s) if z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.hash == v.referenced.hash) != 1: continue
            e = _semi_end(src, s.extent.end.offset)
            return [(u.extent.start.offset, u.extent.end.offset, v.spelling), (e, e, f"\n{_indent_at(src, s.extent.start.offset)}{v.spelling}{_txt(src, u)[-2:]};")]


def text_tests(path, flags):
    """In functions that call themselves, what reads a character of a text is worked out by a function of its own: `if (p < s.size() && s[p] == '(')` ->
    `if (topstack_test1(s, p))`. A text may not be open while certified code calls itself, and a call ends what it opened."""
    from array_rewrites import fresh
    n = 0
    while n < 200:
        tu, errs = _parse(path, flags); src = path.read_bytes()
        if errs: return n
        fns = {f.canonical.hash: f for f, _ in _walk(tu.cursor) if f.kind == K.FUNCTION_DECL and f.is_definition() and _mine(f, path)}
        to = {h: {c.referenced.canonical.hash for c, _ in _walk(_body(f)) if c.kind == K.CALL_EXPR and c.referenced is not None} & set(fns) for h, f in fns.items()}
        for _ in range(len(fns).bit_length() + 1): to = {h: t | set().union(*(to[x] for x in t)) for h, t in to.items()}
        edit = None
        for h, f in fns.items():
            if h not in to[h] or not any(p.type.get_canonical().spelling == "topstack::Str" for p in f.get_arguments()): continue
            up = {x.hash: p for x, p in _walk(_body(f))}
            for x, _ in _walk(_body(f)):
                if x.kind != K.CALL_EXPR or x.spelling not in ("operator[]", "size", "empty") or not re.match(r"\w+(?:\s*\[|\.)", _txt(src, x)): continue
                b = next((z for z, _ in _walk(x) if z.kind == K.DECL_REF_EXPR and z.type.get_canonical().spelling.replace("const ", "") == "topstack::Str"), None)
                if b is None or not src[x.extent.start.offset:].startswith(b.spelling.encode()): continue
                edit = _loop_out(x, up, src, h, to, fns, fresh, tu, path)       # a loop with no such call in it: all of it
                if edit: break
                e = x                                      # the largest expression around it that only reads
                while (q := up.get(e.hash)) is not None and q.kind.is_expression() and (q.kind != K.CALL_EXPR or q.spelling in ("operator[]", "size", "empty")) and _reads(q, src): e = q
                T = e.type.get_canonical().spelling.replace("const ", "")
                if T not in ("bool", "int", "char", "unsigned long", "long", "unsigned int", "double", "float"): continue
                vs = {}
                for z, _ in _walk(e):
                    if z.kind == K.DECL_REF_EXPR and z.referenced is not None and z.referenced.kind in (K.VAR_DECL, K.PARM_DECL):
                        t = z.referenced.type.get_canonical(); t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t; vs[z.spelling] = t.spelling.replace("const ", "")
                if not vs or any(not re.fullmatch(r"topstack::Str|bool|int|char|unsigned long|long|unsigned int|unsigned char|double|float", t) for t in vs.values()): continue
                g = fresh(src, "test" if T == "bool" else "part"); a = min(z.extent.start.offset for z in fns.values() if h in to[z.canonical.hash] or z.canonical.hash == h)
                a = min([a] + [d.extent.start.offset for d, _ in _walk(tu.cursor) if d.kind == K.FUNCTION_DECL and _mine(d, path) and d.canonical.hash in fns])
                t = _txt(src, e); t = t[1:-1] if t.startswith("(") and _strip(e).hash != e.hash else t
                body = f"if ({t}) {{ return true; }}\n    return false;" if T == "bool" else f"return {t};"
                edit = [(a, a, f"static {T} {g}({', '.join(f'{t} {v}' for v, t in vs.items())}) {{\n    {body}\n}}\n"), (e.extent.start.offset, e.extent.end.offset, f"{g}({', '.join(vs)})")]
                break
            if edit: break
        if edit is None: return n
        _apply(path, src, edit)
        if _parse(path, flags)[1]: path.write_bytes(src); return n
        n += 1
    return n


OK_TYPES = r"topstack::Str|bool|int|char|unsigned long|long|unsigned int|unsigned char|double|float"


def _loop_out(x, up, src, h, to, fns, fresh, tu, path):
    loop, q = None, up.get(x.hash)
    while q is not None:
        if q.kind in (K.WHILE_STMT, K.FOR_STMT) and up.get(q.hash) is not None and up[q.hash].kind == K.COMPOUND_STMT: loop = q
        if any(z.kind == K.CALL_EXPR and z.referenced is not None and h in to.get(z.referenced.canonical.hash, ()) or z.kind == K.RETURN_STMT for z, _ in _walk(q)): break
        good = loop if loop is not None and loop.hash == q.hash else (good if loop is not None else None); q = up.get(q.hash)
    else: return None
    if loop is None or good is None: return None
    loop = good
    if any(z.kind in (K.RETURN_STMT, K.LAMBDA_EXPR, K.GOTO_STMT) or z.kind == K.CALL_EXPR and z.referenced is not None and h in to.get(z.referenced.canonical.hash, ()) for z, _ in _walk(loop)): return None
    a, b = loop.extent.start.offset, _semi_end(src, loop.extent.end.offset); vs, changed = {}, set(); pp = {z.hash: q for z, q in _walk(loop)}
    for z, _ in _walk(loop):
        if z.kind != K.DECL_REF_EXPR or z.referenced is None or z.referenced.kind not in (K.VAR_DECL, K.PARM_DECL): continue
        d = z.referenced
        if a <= d.extent.start.offset < b or d.semantic_parent is not None and d.semantic_parent.kind == K.TRANSLATION_UNIT: continue
        t = d.type.get_canonical(); t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t; T = t.spelling.replace("const ", "")
        buf = re.fullmatch(r"topstack::GrowBuf<.*>", T)
        if not buf and not re.fullmatch(OK_TYPES, T): return None
        vs[z.spelling] = T
        if buf: changed.add(z.spelling); continue
        y = z; q = pp.get(z.hash)
        while q is not None and q.kind in (K.PAREN_EXPR,): y, q = q, pp.get(q.hash)
        if q is None: continue
        if q.kind == K.UNARY_OPERATOR and re.search(r"\+\+|--|&", _txt(src, q)[:2] + _txt(src, q)[-2:]) or q.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and re.fullmatch(r"[-+*/%&|^<>]*=", _op(src, q)) and _op(src, q) not in ("<=", ">=", "==") and _kids(q)[0].hash == y.hash:
            if T == "topstack::Str": return None
            changed.add(z.spelling)
        elif q.kind == K.CALL_EXPR: 
            if q.referenced is None or q.spelling.startswith("operator") and q.spelling not in ("operator[]", "operator==", "operator!=", "operator<<"): return None
            for g, w in zip(q.get_arguments(), q.referenced.get_arguments()):
                wt = w.type.get_canonical()
                if _strip(g).hash == z.hash and wt.kind == TK.LVALUEREFERENCE and not wt.get_pointee().is_const_qualified(): changed.add(z.spelling)
        elif q.kind == K.MEMBER_REF_EXPR and T == "topstack::Str" and q.spelling not in ("size", "empty", "substr", "find", "starts_with", "ends_with", "front", "back"): return None
    if not vs: return None
    g = fresh(src, "loop"); at = min(d.extent.start.offset for d, _ in _walk(tu.cursor) if d.kind == K.FUNCTION_DECL and _mine(d, path) and d.canonical.hash in fns)
    own = [d.extent.start.offset for d, _ in _walk(tu.cursor) if d.kind == K.FUNCTION_DECL and d.is_definition() and _mine(d, path) and d.extent.start.offset > at]
    f = fns[h]; at = f.extent.start.offset                 # right before the function it is taken from, behind what it calls
    ps = ", ".join(f"{t}{'&' if v in changed else ''} {v}" for v, t in vs.items())
    text = src[a:b].decode(); ind = _indent_at(src, a); text = re.sub(rf"(?m)^{ind}", "    ", text)
    return [(at, at, f"static void {g}({ps}) {{\n    {text}\n}}\n"), (a, b, f"{g}({', '.join(vs)});")]


def _reads(c, src):
    for x, _ in _walk(c):
        if x.kind == K.CALL_EXPR and x.spelling not in ("operator[]", "size", "empty"): return False
        if x.kind in (K.LAMBDA_EXPR, K.CXX_NEW_EXPR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.CONDITIONAL_OPERATOR): return False
        if x.kind == K.UNARY_OPERATOR and re.search(r"\+\+|--", _txt(src, x)): return False
        if x.kind == K.BINARY_OPERATOR and re.fullmatch(r"[-+*/%&|^]?=|,", _op(src, x)): return False
    return True


@_again
def same_texts(tu, src, path):
    """`topstack::Str t = s;`, where neither changes: t is s."""
    for f, _ in _walk(tu.cursor):
        if f.kind not in BODIES or not f.is_definition() or not _mine(f, path): continue
        uses, changed = {}, set(); b = _body(f)
        for x, p in _walk(f):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.type.get_canonical().spelling.replace("const ", "") == "topstack::Str":
                uses.setdefault(x.referenced.hash, []).append(x)
                after = src[x.extent.end.offset:x.extent.end.offset + 30]
                if re.match(rb"\s*(?:=(?!=)|\+=|\.\s*(?!size|empty|substr|find|starts|ends|front|back|data|write)\w+\s*\()", after): changed.add(x.referenced.hash)
                if p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.spelling not in ("operator[]", "operator==", "operator!=", "operator+"):
                    for a, q in zip(p.get_arguments(), p.referenced.get_arguments()):
                        t = q.type.get_canonical()
                        if a.extent.start.offset == x.extent.start.offset and t.kind == TK.LVALUEREFERENCE and not t.get_pointee().is_const_qualified(): changed.add(x.referenced.hash)
        for s, p in _walk(b):
            if s.kind != K.DECL_STMT or len(_kids(s)) != 1 or p.kind != K.COMPOUND_STMT: continue
            v = _kids(s)[0]
            if v.kind != K.VAR_DECL or v.type.get_canonical().spelling != "topstack::Str" or v.hash in changed or not v.spelling.startswith("topstack_"): continue
            m = re.fullmatch(r"topstack::Str\s+\w+\s*=\s*(\w+)", _txt(src, v))
            y = next((x for x, _ in _walk(v) if x.kind == K.DECL_REF_EXPR), None)
            if not m or y is None or y.referenced is None or y.referenced.kind not in (K.PARM_DECL, K.VAR_DECL) or y.referenced.hash in changed or y.referenced.semantic_parent.hash != f.hash: continue
            if y.referenced.type.get_canonical().kind == TK.LVALUEREFERENCE: continue
            a, e = s.extent.start.offset, _semi_end(src, s.extent.end.offset)
            while src[e:e + 1] in (b" ", b"\n") and src[e:e + 1]: e += 1
            return [(a, e, "")] + [(x.extent.start.offset, x.extent.end.offset, m[1]) for x in uses.get(v.hash, [])]


@_again
def else_calls(tu, src, path):
    """`else if (f(x)) ...` is `else { if (f(x)) ... }` where f is the program's: what a call gives is worked out before the test."""
    for c, _ in _walk(tu.cursor):
        if c.kind != K.IF_STMT or not _mine(c, path) or len(_kids(c)) != 3: continue
        e = _kids(c)[2]
        if e.kind != K.IF_STMT or not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(x.referenced, path) for x, _ in _walk(_kids(e)[0])): continue
        a, b = e.extent.start.offset, _semi_end(src, e.extent.end.offset); ind = _indent_at(src, a)
        return [(a, a, f"{{\n{ind}    "), (b, b, f"\n{ind}}}")]


_NUMS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.DOUBLE, TK.FLOAT, TK.SHORT, TK.USHORT, TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.BOOL)


@_again
def emplaces(tu, src, path):
    """`v.emplace_back(a, b)` where the elements are pairs or structs: `v.push_back(T{a, b})`; `q.emplace(a, b)`: `q.push(T{a, b})`."""
    for c, p in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("emplace", "emplace_back") or not _mine(c, path) or p is None or p.kind not in (K.COMPOUND_STMT, K.UNEXPOSED_EXPR): continue
        m = _kids(c)[0]
        if m.kind != K.MEMBER_REF_EXPR or not _kids(m): continue
        t = _kids(m)[0].type.get_canonical(); n = re.match(r"(?:const )?std::(vector|queue|priority_queue|stack|deque|list)<", t.spelling); a = list(c.get_arguments())
        if not n or t.get_num_template_arguments() < 1: continue
        e = t.get_template_argument_type(0).get_canonical()
        if e.kind != TK.RECORD: want = _txt(src, a[0]) if len(a) == 1 else None
        elif re.match(r"std::pair<(?:[\w ]+|std::basic_string<char>), (?:[\w ]+|std::basic_string<char>)>$", e.spelling) and len(a) == 2: want = f"{e.spelling.replace('std::basic_string<char>', 'std::string')}{{{_txt(src, a[0])}, {_txt(src, a[1])}}}"
        elif _mine(e.get_declaration(), path) and len(a) > 1:
            d = e.get_declaration().get_definition(); ctor = any(k.kind == K.CONSTRUCTOR for k in _kids(d)); fs = [k for k in _kids(d) if k.kind == K.FIELD_DECL]
            def whole(x, f):                                                                # V105: a brace takes no number that may not fit
                T = f.type.get_canonical(); i = _strip(x)
                return _txt(src, x) if ctor or len(fs) != len(a) or T.kind not in _NUMS or i.kind in (K.INTEGER_LITERAL, K.FLOATING_LITERAL, K.CHARACTER_LITERAL) or i.type.get_canonical().kind in (T.kind, TK.RECORD) else f"static_cast<{T.spelling.replace('const ', '')}>({_txt(src, x)})"
            want = d.spelling + ("(" if ctor else "{") + ", ".join(whole(x, fs[j] if j < len(fs) else x) for j, x in enumerate(a)) + (")" if ctor else "}")
        else: want = None
        if want is None: continue
        o = c.extent.end.offset - 1; s = m.extent.end.offset - len(c.spelling)
        if src[s:m.extent.end.offset] != c.spelling.encode(): continue
        return [(s, c.extent.end.offset, ("push" if c.spelling == "emplace" else "push_back") + f"({want})")]


@_again
def row_bindings(tu, src, path):
    """`for (auto [v, w] : edges)` over pairs or structs: `for (const T& t : edges) { int v = t.first; int w = t.second; ...`."""
    from array_rewrites import fresh
    for c, p in _walk(tu.cursor):
        if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or _kids(c)[-1].kind != K.COMPOUND_STMT: continue
        m = re.match(r"for\s*\(\s*((?:const\s+)?)auto\s*(&{0,2})\s*\[([\w\s,]+)\]\s*:", _txt(src, c))
        if not m: continue
        v = next((k for k in _kids(c) if k.kind.is_expression()), None)
        if v is None: continue
        t = v.type.get_canonical(); e = _vector(t); b = _kids(c)[-1]
        if e is None: continue
        ns = [x.strip() for x in m[3].split(",")]; e = e.replace("std::basic_string<char>", "std::string"); pm = re.fullmatch(r"std::pair<([\w: ]+), ([\w: ]+)>", e)
        if pm: fs = [("first", pm[1]), ("second", pm[2])]
        else:
            d = t.get_template_argument_type(0).get_canonical().get_declaration()
            if d.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not _mine(d, path): continue
            fs = [(k.spelling, k.type.spelling) for k in _kids(d.get_definition()) if k.kind == K.FIELD_DECL]
        if len(fs) != len(ns) or "&" in m[2] and not m[1] and any(re.search(rf"\b{n}\b\s*(?:[-+*/%&|^]?=(?!=)|\+\+|--)|(?:\+\+|--)\s*{n}\b", _txt(src, b)) for n in ns): continue
        z = fresh(src, "t"); a = c.extent.start.offset; bo = b.extent.start.offset + 1; ind = _indent_at(src, a) + "    "
        return [(a, a + len(m[0].encode()), f"for (const {e}& {z} :"), (bo, bo, "".join(f"\n{ind}{T} {n} = {z}.{f};" for (f, T), n in zip(fs, ns)))]


@_again
def free_less(tu, src, path):
    """A struct's own `bool operator<(const S& o) const { return ...; }`, there for a priority_queue or std::sort, stands behind the struct: the struct is then plain."""
    if not re.search(rb"\b(priority_queue|sort)\b", src): return None
    for f, _ in _walk(tu.cursor):
        if f.kind != K.CXX_METHOD or f.spelling not in ("operator<", "operator>") or not f.is_definition() or not _mine(f, path): continue
        cls = f.semantic_parent; ps = list(f.get_arguments()); st = _kids(_body(f))
        if cls.kind != K.STRUCT_DECL or f.lexical_parent.hash != cls.hash or len(ps) != 1 or len(st) != 1 or st[0].kind != K.RETURN_STMT or cls.semantic_parent.kind in (K.STRUCT_DECL, K.CLASS_DECL): continue
        e = _kids(st[0])[0]; base = e.extent.start.offset; t = src[base:e.extent.end.offset]; subs = []; ok = b"\n" not in t
        for x, _ in _walk(e):
            s, z = x.extent.start.offset - base, x.extent.end.offset - base
            if x.kind in (K.CXX_THIS_EXPR,) and t[s:z] == b"this" or x.kind == K.CALL_EXPR and x.referenced is not None and _mine(x.referenced, path): ok = False
            if x.kind == K.MEMBER_REF_EXPR and re.fullmatch(rb"\w+", t[s:z]): subs.append((s, s, "topstack_a."))
        if not ok: continue
        for s, z, n in sorted(set(subs), reverse=True): t = t[:s] + n.encode() + t[z:]
        o = _semi_end(src, cls.extent.end.offset); q = ps[0].spelling
        return [(f.extent.start.offset, f.extent.end.offset, ""), (o, o, f"\n/* topstack: for std::sort */ static bool {f.spelling}(const {cls.spelling}& topstack_a, const {cls.spelling}& {q}) {{ return {t.decode()}; }}")]


def text_rows(path, flags):
    """`maze[r][c] == '#'` over a buffer of strings: the string gets a name first, inside what decides whether it is read:
    `if (r < 0 || maze[r][c] == '#')` -> `bool t = r < 0; if (!t) { topstack::Str s = maze[r]; t = s[c] == '#'; } if (t)`."""
    from array_rewrites import Unit, fresh, nid
    n = 0
    while n < 200:
        u = Unit(path, flags); src = u.src; edit = None
        if u.errs or b"GrowBuf<topstack::Str>" not in src: return n
        for x, _ in _walk(u.tu.cursor):
            if x.kind != K.CALL_EXPR or x.spelling not in ("operator[]", "size", "empty") or not _mine(x, path) or not _kids(x): continue
            f = _kids(x)[0]
            while f.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.MEMBER_REF_EXPR) and _kids(f): f = _kids(f)[0]
            if f.kind != K.CALL_EXPR or f.spelling != "operator[]" or f.type.get_canonical().spelling.replace("const ", "") != "topstack::Str" or "GrowBuf<" not in list(f.get_arguments())[0].type.get_canonical().spelling: continue
            if not _pure(f, src): continue
            st = u.stmt(x); z, loop = x, None
            while (q := u.parent.get(nid(z))) is not None and q.kind not in (K.COMPOUND_STMT, K.LAMBDA_EXPR):
                if q.kind == K.WHILE_STMT and nid(z) == nid(_kids(q)[0]): loop = q; break
                if q.kind == K.FOR_STMT and nid(z) != nid(_kids(q)[-1]): loop = False; break
                z = q
            if loop is False: continue
            if loop is not None:
                b = _kids(loop)[1]
                if b.kind != K.COMPOUND_STMT: continue
                a = loop.extent.start.offset; ind = _indent_at(src, a)
                edit = [(a, b.extent.start.offset + 1, f"while (true) {{\n{ind}    if (!({u.text(_kids(loop)[0])})) {{ break; }}")]; break
            if st is None: continue
            s0 = st.extent.start.offset; ind = _indent_at(src, s0)
            if u.maybe(x, st):
                z, top = x, None
                while nid(z) != nid(st):
                    q = u.parent.get(nid(z))
                    if q.kind == K.CONDITIONAL_OPERATOR and nid(z) != nid(_kids(q)[0]): top = None; break
                    if q.kind == K.BINARY_OPERATOR and u.op(q) in ("&&", "||") and nid(z) == nid(_kids(q)[1]): top = q
                    z = q
                if top is None: continue
                l, r = _kids(top); t = fresh(src, "c"); y = "" if u.op(top) == "&&" else "!"
                edit = [(s0, s0, f"bool {t} = {u.text(l)};\n{ind}if ({y}{t}) {{\n{ind}    {t} = {u.text(r)};\n{ind}}}\n{ind}"), (top.extent.start.offset, top.extent.end.offset, t)]; break
            t = fresh(src, "s")
            edit = [(s0, s0, f"topstack::Str {t} = {u.text(f)};\n{ind}"), (f.extent.start.offset, f.extent.end.offset, t)]; break
        if edit is None: return n
        _apply(path, src, edit)
        if _parse(path, flags)[1]: path.write_bytes(src); return n
        n += 1
    return n


@_again
def ctor_lists(tu, src, path):
    """`Graph(int n_) : n(n_) { ... }` in a class with buffers: the numbers are set in the body, which is where certified constructors do things."""
    for f, _ in _walk(tu.cursor):
        if f.kind != K.CONSTRUCTOR or not f.is_definition() or not _mine(f, path): continue
        cls = f.semantic_parent; b = _body(f); ps = {p.spelling for p in f.get_arguments()}
        if b is None or f.lexical_parent.hash != cls.hash or not any(k.kind == K.FIELD_DECL and "topstack::GrowBuf<" in k.type.get_canonical().spelling for k in _kids(cls)): continue
        ks = _kids(f); sets = []; first = None
        for i, k in enumerate(ks[:-1]):
            if k.kind != K.MEMBER_REF or not f.location.offset < k.extent.start.offset < b.extent.start.offset: continue
            first = first if first is not None else k.extent.start.offset; e = ks[i + 1]
            if not re.fullmatch(r"topstack::Str|(?:unsigned )?(?:int|long|char|bool|double|float|short)", k.referenced.type.get_canonical().spelling) or k.spelling in ps: sets = None; break
            sets.append(f"{k.spelling} = {_txt(src, e).strip('(){}') if e.kind == K.INIT_LIST_EXPR else _txt(src, e)};")
        if not sets: continue
        c = src.rfind(b":", f.location.offset, first); o = b.extent.start.offset; ind = _indent_at(src, f.extent.start.offset) + "    "
        return [(c, o, " "), (o + 1, o + 1, "".join(f"\n{ind}{t}" for t in sets))]


@_again
def found_entries(tu, src, path):
    """`auto it = m.find(k); if (it != m.end()) use(it->second);` is `const K key = k; const bool found = m.count(key) != 0; if (found) use(m[key]);`:
    an iterator that only looks at, changes or erases what was found."""
    from array_rewrites import fresh
    for f, _ in _walk(tu.cursor):
        if f.kind not in BODIES or not f.is_definition() or not _mine(f, path): continue
        for s, p in _walk(_body(f)):
            if s.kind != K.DECL_STMT or len(_kids(s)) != 1 or p.kind != K.COMPOUND_STMT: continue
            v = _kids(s)[0]
            if v.kind != K.VAR_DECL: continue
            m = re.fullmatch(r"(?:const\s+)?(?:auto|[\w:]+(?:<.*>)?::(?:const_)?iterator)\s+(\w+)\s*=\s*((?:\w+(?:\.|->))*\w+)\.find\((.*)\)", _txt(src, v), re.S)
            if not m: continue
            c = next((x for x, _ in _walk(v) if x.kind == K.CALL_EXPR and x.spelling == "find"), None)
            if c is None: continue
            o = next((x for x, _ in _walk(c) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and re.match(r"(?:const )?std::(?:unordered_)?(?:map|set)<", x.type.get_canonical().spelling)), None)
            if o is None: continue
            t = o.type.get_canonical(); ismap = "map" in t.spelling.split("<")[0]; const = t.is_const_qualified() or o.kind == K.MEMBER_REF_EXPR and f.kind == K.CXX_METHOD and f.is_const_method()
            kt = t.get_template_argument_type(0).get_canonical().spelling; M = m[2]
            num = r"(?:unsigned )?(?:int|char|long|long long|bool|short)|double|float"
            if not re.fullmatch(num + r"|std::basic_string<char>", kt) or not ismap or const and b"catch" in src: continue
            uses = [x for x, _ in _walk(f) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
            edits, ok, found, key = [], True, fresh(src, "found"), fresh(src, "key"); end = re.escape(M) + r"\s*\.\s*c?end\(\)"
            for x in uses:
                a, b = x.extent.start.offset, x.extent.end.offset; aft = src[b:b + 120].decode(errors="replace"); bef = src[max(0, a - 120):a].decode(errors="replace")
                if (z := re.match(rf"\s*(==|!=)\s*{end}", aft)): edits.append((a, b + len(z[0].encode()), found if z[1] == "!=" else "!" + found))
                elif (z := re.search(rf"{end}\s*(==|!=)\s*\Z", bef)): edits.append((a - len(z[0].encode()), b, found if z[1] == "!=" else "!" + found))
                elif ismap and (z := re.match(r"\s*->\s*(first|second)\b", aft)): edits.append((a, b + len(z[0].encode()), key if z[1] == "first" else f"{M}.at({key})" if const else f"{M}[{key}]"))
                elif (z := re.search(rf"{re.escape(M)}\s*\.\s*erase\(\s*\Z", bef)) and re.match(r"\s*\)\s*;", aft): edits.append((a, b, key))
                elif not ismap and bef.endswith("*"): edits.append((a - 1, b, key))
                else: ok = False; break
            if not ok or not uses: continue
            K_ = "std::string" if "basic_string" in kt else kt; a = s.extent.start.offset; ind = _indent_at(src, a)
            return [(a, _semi_end(src, s.extent.end.offset), f"const {K_} {key} = {m[3]};\n{ind}const bool {found} = {M}.count({key});")] + edits


def const_methods(path, flags):
    """In a class that holds a vector the methods lose their `const` before the vector becomes a GrowBuf: certified code has no constant buffers."""
    tu, errs = _parse(path, flags); src = path.read_bytes(); n = 0
    if errs: return 0
    names = {c.spelling for c, _ in _walk(tu.cursor) if c.kind in (K.CLASS_DECL, K.STRUCT_DECL) and c.is_definition() and _mine(c, path) and any(k.kind == K.FIELD_DECL and _vector(k.type) for k in _kids(c))}
    for name in sorted(names):
        tu, _ = _parse(path, flags); src = path.read_bytes(); edits = []
        for f, _ in _walk(tu.cursor):
            if f.kind != K.CXX_METHOD or not f.is_const_method() or not _mine(f, path) or f.semantic_parent.spelling != name: continue
            b = _body(f); e = b.extent.start.offset if b is not None else f.extent.end.offset; a = f.location.offset; t = src[a:e]
            m = list(re.finditer(rb"\)\s*(const)\b", t))
            if m: edits.append((a + m[-1].start(1), a + m[-1].end(1), ""))
        # what the program hands around as constant is not constant any more
        for p, _ in _walk(tu.cursor):
            if p.kind == K.PARM_DECL and _mine(p, path) and p.type.kind == TK.LVALUEREFERENCE and p.type.get_pointee().is_const_qualified() and p.type.get_canonical().get_pointee().get_declaration().spelling == name:
                m = re.match(rb"const\s+", src[p.extent.start.offset:p.extent.end.offset])
                if m: edits.append((p.extent.start.offset, p.extent.start.offset + len(m[0]), ""))
        if not edits: continue
        _apply(path, src, sorted(set(edits)))
        if _parse(path, flags)[1]: path.write_bytes(src)
        else: n += len(edits)
    return n


def object_results(path, flags):
    """A function that gives out an object with buffers fills one its caller made: `Matrix c = a.mul(b);` -> `Matrix c; a.mul(b, c);`. The object it made and
    returned is then that one, and what its constructor did is a method, `start`, called on it."""
    done = 0; skip = set()
    while done < 20:
        tu, errs = _parse(path, flags); src = path.read_bytes()
        if errs: return done
        cls = next((c for c, _ in _walk(tu.cursor) if c.kind in (K.CLASS_DECL, K.STRUCT_DECL) and c.is_definition() and _mine(c, path) and c.spelling not in skip
                    and any(k.kind == K.FIELD_DECL and "topstack::GrowBuf<" in k.type.get_canonical().spelling for k in _kids(c))
                    and any(f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(f, path) and f.result_type.get_canonical().get_declaration().hash == c.hash and f.result_type.get_canonical().kind == TK.RECORD for f, _ in _walk(tu.cursor))), None)
        if cls is None: return done
        skip.add(cls.spelling); e = _results_out(tu, src, path, cls)
        if not e: continue
        _apply(path, src, sorted(set(e)))
        if _parse(path, flags)[1]: path.write_bytes(src)
        else: done += 1
    return done


def _results_out(tu, src, path, cls):
    C = cls.spelling; O = "topstack_out"; ctors = [k for k in _kids(cls) if k.kind == K.CONSTRUCTOR]
    if len(ctors) > 1 or any(k.kind in (K.DESTRUCTOR, K.CXX_BASE_SPECIFIER) for k in _kids(cls)) or re.search(rb"\b" + O.encode() + rb"\b", src): return None
    is_c = lambda t: t.get_canonical().kind == TK.RECORD and t.get_canonical().get_declaration().hash == cls.hash
    fs = {}
    for f, _ in _walk(tu.cursor):
        if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(f, path) and is_c(f.result_type): fs.setdefault(f.canonical.hash, []).append(f)
        if f.kind in (K.FIELD_DECL, K.PARM_DECL) and _mine(f, path) and is_c(f.type) or f.kind == K.CXX_NEW_EXPR and is_c(f.type.get_pointee()): return None
    edits, outs, calls = [], set(), 0
    for h, ds in fs.items():
        for f in ds:
            b = _body(f)
            a, o = f.extent.start.offset, src.index(b"(", f.location.offset)
            head = src[a:f.location.offset].decode(); m = re.search(rf"(?:\b\w+::)*\b{C}\s*$", head)
            if not m: return None
            edits.append((a + m.start(), a + len(head), "void "))
            z = b.extent.start.offset if b is not None else f.extent.end.offset; cl_ = src.rfind(b")", o, z)
            edits.append((cl_, cl_, (", " if list(f.get_arguments()) else "") + f"{C}& {O}"))
            if b is None: continue
            rs = [r for r, _ in _walk(b) if r.kind == K.RETURN_STMT]; v = None
            for r in rs:
                x = next((y for y, _ in _walk(r) if y.kind == K.DECL_REF_EXPR), None)
                if x is None or x.referenced is None or _txt(src, _kids(r)[0]) != x.spelling or v is not None and x.referenced.hash != v.hash: return None
                v = x.referenced
            if v is None or v.kind != K.VAR_DECL or not is_c(v.type): return None
            d = next((s for s in _kids(b) if s.kind == K.DECL_STMT and _kids(s)[0].hash == v.hash and len(_kids(s)) == 1), None)
            if d is None: return None
            outs.add(v.hash); t = _txt(src, v); m = re.fullmatch(rf"{C}\s+\w+\s*(?:[({{](.*)[)}}])?", t, re.S)
            if not m: return None
            edits.append((d.extent.start.offset, _semi_end(src, d.extent.end.offset), f"{O}.start({m[1]});" if m[1] else ""))
            for r in rs:
                last = _kids(b)[-1].hash == r.hash
                edits.append((r.extent.start.offset, _semi_end(src, r.extent.end.offset), "" if last else "return;"))
            for y, _ in _walk(b):
                if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == v.hash and not any(r.extent.start.offset <= y.extent.start.offset < r.extent.end.offset for r in rs): edits.append((y.extent.start.offset, y.extent.end.offset, O))
    covered = set()
    for s, p in _walk(tu.cursor):
        if s.kind != K.DECL_STMT or not _mine(s, path) or p is None or p.kind != K.COMPOUND_STMT: continue
        for v in _kids(s):
            if v.kind != K.VAR_DECL or not is_c(v.type) or v.hash in outs: continue
            if len(_kids(s)) != 1: return None
            t = _txt(src, v); a, e = s.extent.start.offset, _semi_end(src, s.extent.end.offset); ind = _indent_at(src, a)
            c = next((x for x, _ in _walk(v) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in fs), None)
            if c is not None:
                if _txt(src, c) != re.sub(rf"^(?:{C}|auto)\s+{v.spelling}\s*=\s*", "", t).strip(): return None
                covered.add(c.extent.start.offset); u = _txt(src, c); has = bool(list(c.get_arguments()))
                edits.append((a, e, f"{C} {v.spelling};\n{ind}{u[:-1]}{', ' if has else ''}{v.spelling});")); calls += 1; continue
            m = re.fullmatch(rf"{C}\s+\w+\s*(?:[({{](.*)[)}}])?", t, re.S)
            if not m: return None
            if m[1]: edits.append((a, e, f"{C} {v.spelling};\n{ind}{v.spelling}.start({m[1]});"))
    if any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in fs and _mine(x, path) and x.extent.start.offset not in covered for x, _ in _walk(tu.cursor)): return None
    if ctors:
        k = ctors[0]; b = _body(k)
        if b is None or any(x.kind == K.MEMBER_REF for x in _kids(k)): return None
        ps = src[src.index(b"(", k.location.offset):b.extent.start.offset].decode().strip()
        if not list(k.get_arguments()): return None
        edits.append((k.extent.start.offset, b.extent.start.offset, f"void start{ps} "))
    return edits if calls else None


@_again
def pointer_calls(tu, src, path):
    """`int n = t.get(3)->uses;`: the pointer a call gives gets a name first. Only the statement's one call of the program's own, and not one that runs only sometimes."""
    from array_rewrites import fresh
    from certify_rewrites import _conditional_part, _has_block
    for s in _stmts(tu, path):
        if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT): continue
        scan = _kids(s)[0] if s.kind == K.IF_STMT else s
        if _has_block(scan): continue
        up = {x.hash: p for x, p in _walk(scan)}
        cs = [x for x, _ in _walk(scan) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(x.referenced, path)]
        if len(cs) != 1 or cs[0].type.get_canonical().kind != TK.POINTER or cs[0].type.get_canonical().get_pointee().kind != TK.RECORD: continue
        c = cs[0]; q = up.get(c.hash)
        while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q = up.get(q.hash)
        if q is None or q.kind != K.MEMBER_REF_EXPR or _conditional_part(c, scan, up): continue
        if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and s.extent.start.offset <= x.referenced.extent.start.offset < s.extent.end.offset for x, _ in _walk(c)): continue
        n = fresh(src, "p"); a = s.extent.start.offset
        return [(a, a, f"{c.type.get_canonical().get_pointee().spelling.replace('(anonymous namespace)::', '')}* {n} = {_txt(src, c)};\n{_indent_at(src, a)}"), (c.extent.start.offset, c.extent.end.offset, n)]


@_again
def text_ref_fields(tu, src, path):
    """A class that keeps `const std::string& text;` keeps the text: a Str is 8 bytes. Only where nothing the program hands its constructor changes later."""
    for c, _ in _walk(tu.cursor):
        if c.kind != K.FIELD_DECL or not _mine(c, path) or c.type.get_canonical().spelling != "const std::basic_string<char> &": continue
        cls = c.semantic_parent; given = set()
        for x, _ in _walk(tu.cursor):
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.CONSTRUCTOR and x.referenced.semantic_parent.hash == cls.hash: given |= {y.referenced for a in x.get_arguments() for y, _ in _walk(a) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and "basic_string" in y.type.get_canonical().spelling}
        if any(re.search(rb"\b" + d.spelling.encode() + rb"\s*(?:=(?!=)|\+=|\.\s*(?:push_back|append|clear|insert|erase|pop_back|resize|replace|swap)\b|\[[^\]]*\]\s*=(?!=))", src[d.extent.end.offset:]) for d in given): continue
        t = src[c.extent.start.offset:c.location.offset]
        if t.count(b"&") != 1: continue
        return [(c.extent.start.offset, c.location.offset, "std::string ")]


@_again
def idle_params(tu, src, path):
    """A field that split_objects hands to a function that does not look at it is not handed to it."""
    fns = [f for f, _ in _walk(tu.cursor) if f.kind == K.FUNCTION_DECL and _mine(f, path)]
    for f in fns:
        if not f.is_definition(): continue
        ps = list(f.get_arguments())
        for i, p in enumerate(ps):
            if not re.match(r"self_\w+$", p.spelling) or any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == p.hash and not _own_arg(x, q, f, i) for x, q in _walk(_body(f))): continue
            def cut(lst):
                a, b = lst[i].extent.start.offset, lst[i].extent.end.offset
                if i + 1 < len(lst): return (a, lst[i + 1].extent.start.offset, "")
                return (lst[i - 1].extent.end.offset, b, "") if i else (a, b, "")
            edits = [cut(list(d.get_arguments())) for d in fns if d.canonical.hash == f.canonical.hash]
            edits += [cut(list(c.get_arguments())) for c, _ in _walk(tu.cursor) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == f.canonical.hash and _mine(c, path)]
            return edits


def _own_arg(x, q, f, i):
    """x is only handed on, as the same argument, to f itself."""
    return q is not None and q.kind == K.CALL_EXPR and q.referenced is not None and q.referenced.canonical.hash == f.canonical.hash and i < len(list(q.get_arguments())) and list(q.get_arguments())[i].extent.start.offset == x.extent.start.offset


@_again
def written_types(tu, src, path):
    """`auto setup() { ... }`: the type it gives out is written."""
    for f, _ in _walk(tu.cursor):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not f.is_definition() or not _mine(f, path) or f.lexical_parent.kind == K.CLASS_TEMPLATE: continue
        a = f.extent.start.offset; h = src[a:f.location.offset].decode(errors="replace"); m = re.search(r"\bauto\s*$", h)
        if not m or f.spelling.startswith("operator") or any(re.search(r"\bauto\b", src[p.extent.start.offset:p.extent.end.offset].decode(errors="replace")) for p in f.get_arguments()): continue
        T = f.result_type.get_canonical().spelling.replace("std::basic_string<char>", "std::string")
        if "(" in T or "auto" in T or "type-parameter" in T or T == "": continue
        z = src[f.location.offset:_body(f).extent.start.offset]; w = re.search(rb"->[^{]*", z); edits = [(a + m.start(), a + m.start() + 4, T)]
        if w: edits.append((f.location.offset + w.start(), f.location.offset + w.end(), " "))
        return edits


def _lambda(t):
    """(parameter type, its name, the statements before the return, the returned expression or None) of a one-parameter lambda, from its text."""
    m = re.fullmatch(r"\[[^\]]*\]\s*\(\s*((?:const\s+)?[\w:]+(?:<[^()]*>)?(?:\s*(?:const)?\s*&)?)\s*(\w+)\s*\)\s*(?:mutable\s*)?(?:->\s*[\w:]+\s*)?\{(.*)\}", t.strip(), re.S)
    if not m: return None
    b = m[3].strip()
    if len(re.findall(r"\breturn\b", b)) == 0: return m[1], m[2], b, None
    q = re.fullmatch(r"(.*?)\breturn\b\s*([^;{}]*);\s*", b, re.S)
    if not q or len(re.findall(r"\breturn\b", b)) != 1 or q[1].count("{") != q[1].count("}"): return None
    return m[1], m[2], q[1].strip(), q[2].strip()


@_again
def erase_remove(tu, src, path):
    """`v.erase(std::remove_if(v.begin(), v.end(), [&](const T& x) { return x > n; }), v.end());` keeps the others in a loop; std::remove the same way;
    `std::for_each(v.begin(), v.end(), [&](const T& x) { ... });` is a loop over them."""
    from array_rewrites import fresh
    for c, p in _walk(tu.cursor):
        if c.kind not in (K.CALL_EXPR, K.UNEXPOSED_EXPR) or p is None or p.kind != K.COMPOUND_STMT or not _mine(c, path): continue
        t = _txt(src, c); a = c.extent.start.offset; e = _semi_end(src, c.extent.end.offset); ind = _indent_at(src, a)
        N = r"((?:\w+(?:\.|->))*\w+)"
        m = re.fullmatch(rf"(?:std::)?for_each\(\s*{N}\.c?begin\(\),\s*\1\.c?end\(\),\s*(\[.*)\)", t, re.S)
        if m:
            l = _lambda(m[2])
            if l is None or l[3] is not None: continue
            return [(a, e, f"for ({l[0]} {l[1]} : {m[1]}) {{\n{ind}    {l[2]}\n{ind}}}")]
        m = re.fullmatch(rf"{N}\.erase\(\s*(?:std::)?(remove|remove_if)\(\s*\1\.begin\(\),\s*\1\.end\(\),\s*(.*)\)\s*,\s*\1\.end\(\)\s*\)", t, re.S)
        if not m: continue
        v = m[1]; o = next((x for x, _ in _walk(c) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _vector(x.type)), None)
        if o is None or _vector(o.type) == "bool": continue
        i, k, n = fresh(src, "i"), fresh(src, "k"), fresh(src, "n"); T = _vector(o.type).replace("std::basic_string<char>", "std::string")
        if m[2] == "remove":
            w = fresh(src, "w"); pre, x, st, ex = f"const {T} {w} = {m[3].strip()};\n{ind}", None, "", f"{v}[{i}] == {w}"
        else:
            l = _lambda(m[3])
            if l is None or l[3] is None: continue
            pre, st, ex = "", f"{l[0]} {l[1]} = {v}[{i}];\n{ind}    " + (l[2] + f"\n{ind}    " if l[2] else ""), l[3]
        return [(a, e, f"{pre}int {k} = 0;\n{ind}int {n} = static_cast<int>({v}.size());\n{ind}for (int {i} = 0; {i} < {n}; ++{i}) {{\n{ind}    {st}if (!({ex})) {{\n{ind}        {v}[{k}] = {v}[{i}];\n{ind}        {k} = {k} + 1;\n{ind}    }}\n{ind}}}\n"
                       f"{ind}while (static_cast<int>({v}.size()) > {k}) {{\n{ind}    {v}.pop_back();\n{ind}}}")]


@_again
def element_names(tu, src, path):
    """`const Task& t = tasks[i];`, used as t.name: the element is written out, `tasks[i].name`. Not where the vector or the index changes further on."""
    for s, p in _walk(tu.cursor):
        if s.kind != K.DECL_STMT or len(_kids(s)) != 1 or p is None or p.kind != K.COMPOUND_STMT or not _mine(s, path): continue
        v = _kids(s)[0]
        if v.kind != K.VAR_DECL or v.type.get_canonical().kind != TK.LVALUEREFERENCE or v.type.get_canonical().get_pointee().kind != TK.RECORD: continue
        m = re.fullmatch(r"(?:const\s+)?[\w:]+(?:<[^=]*>)?\s*(?:const\s*)?&\s*\w+\s*=\s*((?:\w+(?:\.|->))*\w+)\s*\[\s*(\w+)\s*\]", _txt(src, v), re.S)
        if not m: continue
        o = next((x for x, _ in _walk(v) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and _vector(x.type)), None)
        if o is None: continue
        rest = src[s.extent.end.offset:p.extent.end.offset].decode(errors="replace"); V, i = re.escape(m[1]), m[2]
        if re.search(rf"\b{V}\s*(?:=(?!=)|\.\s*(?:push_back|emplace_back|pop_back|resize|clear|erase|insert|assign|swap)\b)", rest) or not i.isdigit() and re.search(rf"\b{i}\s*(?:[-+*/%]?=(?!=)|\+\+|--)|(?:\+\+|--)\s*{i}\b", rest): continue
        us = [(x, q) for x, q in _walk(p) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash]
        if any(q is None or q.kind != K.MEMBER_REF_EXPR or q.referenced is None or q.referenced.kind != K.FIELD_DECL for _, q in us) or re.search(rf"\b(?:auto|int|size_t)\s*&?\s*{i}\b\s*=", rest): continue
        a, e = s.extent.start.offset, _semi_end(src, s.extent.end.offset)
        while src[e:e + 1] in (b" ", b"\t"): e += 1
        return [(a, e, "")] + [(x.extent.start.offset, x.extent.end.offset, f"{m[1]}[{i}]") for x, _ in us]


@_again
def row_arguments(tu, src, path):
    """`f(table[i])`, where f only reads the row: the row is copied into a vector of its own first, which a table kept in one buffer can give."""
    from array_rewrites import fresh
    from certify_rewrites import _conditional_part, _has_block
    for s in _stmts(tu, path):
        if s.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT, K.SWITCH_STMT): continue
        scan = _kids(s)[0] if s.kind == K.IF_STMT else s
        if _has_block(scan): continue
        up = {x.hash: p for x, p in _walk(scan)}
        for c, _ in _walk(scan):
            if c.kind != K.CALL_EXPR or c.referenced is None or not _mine(c.referenced, path) or c.referenced.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or _conditional_part(c, scan, up): continue
            for a, q in zip(c.get_arguments(), c.referenced.get_arguments()):
                t = q.type.get_canonical()
                if t.kind == TK.LVALUEREFERENCE and not t.get_pointee().is_const_qualified(): continue
                m = re.fullmatch(r"((?:\w+(?:\.|->))*\w+)\s*\[([^\[\]]+)\]", _txt(src, a))
                E = _vector(_strip(a).type)
                if not m or not E or not re.fullmatch(r"(?:unsigned )?(?:int|long|long long|char|short|double|float)", E) or not re.fullmatch(r"[\w+\-* ]+", m[2]): continue
                base = next((x for x, _ in _walk(a) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and (_vector(x.type) or "").startswith("std::vector<")), None)
                if base is None: continue
                r, k = fresh(src, "row"), fresh(src, "k"); a0 = s.extent.start.offset; ind = _indent_at(src, a0); R = _txt(src, a)
                return [(a0, a0, f"std::vector<{E}> {r};\n{ind}for (std::size_t {k} = 0; {k} < {R}.size(); ++{k}) {{\n{ind}    {r}.push_back({R}[{k}]);\n{ind}}}\n{ind}"), (a.extent.start.offset, a.extent.end.offset, r)]


@_again
def idle_stream_ops(tu, src, path):
    """An `ostream& operator<<(ostream&, const std::string&)` that prints the string is the one there is."""
    for f, _ in _walk(tu.cursor):
        if f.kind != K.FUNCTION_DECL or f.spelling != "operator<<" or not f.is_definition() or not _mine(f, path): continue
        ps = list(f.get_arguments())
        if len(ps) == 2 and "basic_ostream<char>" in ps[0].type.get_canonical().spelling and ps[1].type.get_canonical().spelling == "const std::basic_string<char> &" \
                and re.fullmatch(rf"\{{\s*return\s+{ps[0].spelling}\s*<<\s*{ps[1].spelling}(?:\.c_str\(\))?\s*;\s*\}}", _txt(src, _body(f))):
            return [(f.extent.start.offset, f.extent.end.offset, "")] + ([] if b"<string>" in src else [(0, 0, "#include <string>\n")])


_INT = {"bool": (0, 1), "char": (0, 1), "signed char": (0, 1), "unsigned char": (0, 1), "short": (0, 1), "unsigned short": (0, 1), "int": (0, 1), "unsigned int": (1, 0), "long": (2, 1), "long long": (2, 1), "unsigned long": (3, 0), "unsigned long long": (3, 0)}


_UNSIGNED = ("unsigned int", "unsigned long", "unsigned long long")


@_again
def mixed_updates(tu, src, path):
    """`total += count * v[k];` where the right side is unsigned long and total is not: C++ adds as unsigned long and converts back, which is written out."""
    for s in _stmts(tu, path):
        x = _strip(s)
        if x.kind != K.COMPOUND_ASSIGNMENT_OPERATOR or len(_kids(x)) != 2: continue
        l, r = _kids(x); op = _op(src, x); T = l.type.get_canonical().spelling
        y = r
        while y.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(y)) == 1: y = _kids(y)[0]
        U = y.type.get_canonical().spelling.replace("const ", "")
        if T not in ("int", "unsigned int", "long", "long long", "unsigned long") or U not in _INT or op not in ("+=", "-=", "*=", "/=", "%=") or not _pure(l, src): continue
        if T in _UNSIGNED and U in ("int", "long", "short", "signed char", "char") and _INT[U][0] <= _INT[T][0] and not re.fullmatch(r"\(?\s*\d+\s*\)?", _txt(src, r)):      # V95: C++ converts the number first
            return [(r.extent.start.offset, r.extent.end.offset, f"static_cast<{T}>({_txt(src, r)})")]
        if _INT[U][0] <= _INT[T][0]: continue
        C = {1: "unsigned int", 2: "long", 3: "unsigned long"}[_INT[U][0]]
        return [(s.extent.start.offset, s.extent.end.offset, f"{_txt(src, l)} = static_cast<{T}>(static_cast<{C}>({_txt(src, l)}) {op[0]} ({_txt(src, r)}))")]


@_again
def iterator_sizes(tu, src, path):
    """`v.end() - v.begin()` is v's size."""
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CALL_EXPR or not _mine(c, path) or c.type.get_canonical().kind not in (TK.LONG, TK.LONGLONG): continue
        m = re.fullmatch(r"((?:\w+(?:\.|->))*\w+)\.c?end\(\)\s*-\s*\1\.c?begin\(\)", _txt(src, c))
        if m: return [(c.extent.start.offset, c.extent.end.offset, f"static_cast<long>({m[1]}.size())")]


# ================================================================ V86, second round
@_again
def sizeof_types(tu, src, path):
    """`sizeof(b[0])` and `sizeof *b` are the size of a type, and don't use b: `sizeof(int)`."""
    for c, _ in _walk(tu.cursor):
        if c.kind != K.CXX_UNARY_EXPR or not _mine(c, path) or len(_kids(c)) != 1: continue
        m = re.fullmatch(r"sizeof\s*(\(.*\)|\*.*)", _txt(src, c), re.S); e = _strip(_kids(c)[0]); t = e.type.get_canonical()
        if not m or e.kind not in (K.ARRAY_SUBSCRIPT_EXPR, K.UNARY_OPERATOR) or t.kind in (TK.CONSTANTARRAY, TK.DEPENDENT, TK.UNEXPOSED, TK.INVALID, TK.POINTER): continue
        n = re.sub(r"^(const |volatile )+", "", t.spelling)
        if not re.fullmatch(r"[\w ]+(::\w+)*", n) or "anonymous" in n or "unnamed" in n: continue
        return [(c.extent.start.offset, c.extent.end.offset, f"sizeof({n})")]


@_again
def default_args(tu, src, path):
    """A default argument that is a constant is written at each call, and the parameter has none."""
    fs = {}
    for c, _ in _walk(tu.cursor):
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path) and c.type.kind != TK.FUNCTIONNOPROTO: fs.setdefault(c.canonical.hash, []).append(c)
    for h, ds in fs.items():
        ps = []
        for d in ds:
            for i, p in enumerate(d.get_arguments()):
                v = [x for x in _kids(p) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF) and p.extent.start.offset <= x.extent.start.offset < p.extent.end.offset]      # (V104: a definition shows its declaration's value too)
                if v: ps.append((i, p, v[-1]))
        if not ps or not any("basic_string" in p.type.get_canonical().spelling for _, p, _ in ps) and not re.search(r"basic_string<|std::vector<", ds[0].result_type.get_canonical().spelling) and len(ds) == 1 or any(d.is_virtual_method() for d in ds if d.kind == K.CXX_METHOD): continue
        text = {i: re.sub(r"^\s*=\s*", "", src[p.location.offset + len(p.spelling):p.extent.end.offset].decode()) for i, p, v in ps}
        n = len(list(ds[0].get_arguments())); first = min(text)
        if set(text) != set(range(first, n)) or any(not re.fullmatch(r'\s*(?:"(?:\\.|[^"\\\n])*"|-?[\d.]+\w*|true|false|\'(?:\\.|[^\'\\])\'|(?:std::)?string\(\)|\{\s*\})\s*', t) for t in text.values()): continue
        edits, ok = [], True
        for c, _ in _walk(tu.cursor):
            if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.canonical.hash == h and not _mine(c, path): ok = False
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.referenced is None or c.referenced.canonical.hash != h: continue
            b = c.extent.end.offset - 1
            if src[b:b + 1] != b")": ok = False; break
            k = len([a for a in c.get_arguments() if list(a.get_tokens()) and a.extent.start.offset >= c.extent.start.offset and a.extent.end.offset <= b and a.extent.end.offset > a.extent.start.offset])
            if k < first: ok = False; break
            if k < n: edits.append((b, b, ", ".join(([""] if k else []) + [text[i].strip() if text[i].strip() != "{}" else 'std::string()' for i in range(k, n)])))
        if not ok: continue
        for i, p, v in {q[1].extent.start.offset: q for q in ps}.values(): edits.append((p.location.offset + len(p.spelling), p.extent.end.offset, ""))
        return edits


@_again
def early_templates(tu, src, path):
    """A function template that is announced first and written later is written where it was announced."""
    fs = {}
    for c in tu.cursor.get_children():
        if c.kind == K.FUNCTION_TEMPLATE and _mine(c, path): fs.setdefault(c.canonical.hash, []).append(c)
    for h, ds in fs.items():
        d = [x for x in ds if x.is_definition()]
        if len(ds) != 2 or len(d) != 1 or ds[0].is_definition(): continue
        a, b = ds[0].extent.start.offset, _semi_end(src, ds[0].extent.end.offset); t = _txt(src, d[0])
        if "=" in src[a:b].decode(errors="replace"): continue
        return [(a, b, t), (d[0].extent.start.offset, d[0].extent.end.offset, "")]


@_again
def zeroed_mallocs(tu, src, path):
    """`p = malloc(n * sizeof(T)); memset(p, 0, n * sizeof(T));` is `p = calloc(n, sizeof(T));`"""
    flat = lambda t: re.sub(r"\s+", "", t)
    for blk, _ in _walk(tu.cursor):
        if blk.kind != K.COMPOUND_STMT or not _mine(blk, path): continue
        ks = _kids(blk)
        for a, b in zip(ks, ks[1:]):
            m = _strip(b)
            if m.kind != K.CALL_EXPR or m.spelling != "memset" or len(list(m.get_arguments())) != 3: continue
            p, z, n = (_txt(src, x) for x in m.get_arguments())
            if z.strip() not in ("0", "'\\0'") or not re.fullmatch(r"\w+", p.strip()): continue
            calls = [x for x, _ in _walk(a) if x.kind == K.CALL_EXPR and x.spelling == "malloc"]
            if len(calls) != 1 or not re.search(rf"\b{p.strip()}\s*=[^=;]*$", src[a.extent.start.offset:calls[0].extent.start.offset].decode()): continue
            s = _txt(src, list(calls[0].get_arguments())[0])
            q = re.fullmatch(r"\s*(.+?)\s*\*\s*(sizeof\s*\([\w ]+\))\s*", s, re.S) or re.fullmatch(r"\s*(?P<z>sizeof\s*\([\w ]+\))\s*\*\s*(?P<n>.+?)\s*", s, re.S)
            if flat(s) != flat(n) or not q or re.search(r"\+\+|--|\w\s*\(", q[0].replace("sizeof", "").replace("sizeof(", "")): continue
            g = q.groupdict() or {"n": q[1], "z": q[2]}
            e = _semi_end(src, b.extent.end.offset)
            return [(calls[0].extent.start.offset, calls[0].extent.end.offset, f"calloc({g['n']}, {g['z']})"), (b.extent.start.offset, e, "")]


def _up(tu):
    up = {}
    for c, p in _walk(tu.cursor): up.setdefault((c.kind, c.extent.start.offset, c.extent.end.offset, c.spelling), []).append(p)
    return up


def _chain(ps):
    return [p for p in reversed(ps) if p.kind not in (K.UNEXPOSED_EXPR, K.PAREN_EXPR)]


def _path(c, ps=()):
    yield c, ps
    for k in _kids(c): yield from _path(k, (*ps, c))


def _count(t, T, src):
    """N of `malloc(N * sizeof(T))`, `calloc(N, sizeof(T))`, `new T[N]` (t: the text, without a cast)."""
    t = re.sub(r"^\s*\(\s*[\w :]+\**\s*\*\s*\)\s*", "", t.strip()); T = rf"(?:struct\s+)?{T}"
    for r in (rf"malloc\s*\(\s*(.+?)\s*\*\s*sizeof\s*\(\s*{T}\s*\)\s*\)", rf"malloc\s*\(\s*sizeof\s*\(\s*{T}\s*\)\s*\*\s*(.+?)\s*\)", rf"calloc\s*\(\s*(.+?)\s*,\s*sizeof\s*\(\s*{T}\s*\)\s*\)", rf"new\s+{T}\s*\[(.+?)\](?:\s*\(\s*\))?"):
        m = re.fullmatch(r, t, re.S)
        if m and re.fullmatch(r"[\w\s.>+*()-]+", m[1]) and not re.search(r"\+\+|--|\w\s*\(", m[1]) and m[1].count("(") == m[1].count(")"): return m[1].strip()
    return None


@_again
def matrix_fields(tu, src, path):
    """`T** m;` in a struct, whose rows are all made with one length, is one array of rows * columns: `s->m[i][j]` -> `s->m[(i) * s->m_cols + (j)]`."""
    for f, _ in _walk(tu.cursor):
        if f.kind != K.FIELD_DECL or not _mine(f, path): continue
        t = f.type.get_canonical()
        if t.kind != TK.POINTER or t.get_pointee().get_canonical().kind != TK.POINTER: continue
        e = t.get_pointee().get_canonical().get_pointee().get_canonical()
        if e.kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.DOUBLE, TK.FLOAT) or e.is_const_qualified(): continue
        T, n = e.spelling, f.spelling; a, b = f.extent.start.offset, _semi_end(src, f.extent.end.offset)
        if not re.fullmatch(rf"{T}\s*\*\s*\*\s*{n}\s*;", src[a:b].decode()) or re.search(rb"\b" + n.encode() + rb"_cols\b", src): continue
        edits, whole, rows, ok = [(a, b, f"{T} *{n}; int {n}_cols;")], [], [], True
        for c, ps in _path(tu.cursor):
            if c.kind == K.MEMBER_REF_EXPR and c.referenced is not None and c.referenced.hash == f.hash:
                o = _txt(src, c); q = _chain(ps); p = q[0]
                m = re.fullmatch(rf"((?:\w+(?:->|\.))*\w+(?:->|\.)){n}", o)
                if not m: ok = False; break
                own = m[1]; st = next((s for s, r in zip(q, q[1:]) if r.kind == K.COMPOUND_STMT), None)
                if p.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(p)[0]).extent == c.extent:
                    i = _kids(p)[1]; r = q[1]
                    if r.kind == K.ARRAY_SUBSCRIPT_EXPR and _strip(_kids(r)[0]).extent == p.extent:
                        j = _kids(r)[1]; edits.append((p.extent.start.offset, r.extent.end.offset, f"{own}{n}[({_txt(src, i)}) * {own}{n}_cols + ({_txt(src, j)})]")); continue
                    if r.kind == K.BINARY_OPERATOR and _op(src, r) == "=" and _strip(_kids(r)[0]).extent == p.extent and st is not None and st.extent == r.extent:
                        N = _count(_txt(src, _kids(r)[1]), T, src)
                        if N is None: ok = False; break
                        rows.append((own, N, r, q)); continue
                    if r.kind == K.CALL_EXPR and r.spelling == "free" and st is not None and st.extent == r.extent or r.kind == K.CXX_DELETE_EXPR:
                        edits.append((r.extent.start.offset, _semi_end(src, r.extent.end.offset), "")); continue
                    ok = False; break
                if p.kind == K.BINARY_OPERATOR and _op(src, p) == "=" and _strip(_kids(p)[0]).extent == c.extent and st is not None and st.extent == p.extent:
                    N = _count(_txt(src, _kids(p)[1]), rf"{T}\s*\*", src)
                    if N is None: ok = False; break
                    whole.append((own, N, p, q, "new " in _txt(src, _kids(p)[1]))); continue
                if p.kind == K.CALL_EXPR and p.spelling == "free" or p.kind == K.CXX_DELETE_EXPR: continue
                ok = False; break
        if not ok or len(whole) != 1 or len(rows) != 1 or whole[0][0] != rows[0][0]: continue
        own, R, p, q, new = whole[0]; _, C, r, q2 = rows[0]
        fn = next((x for x in q if x.kind in BODIES), None); fn2 = next((x for x in q2 if x.kind in BODIES), None)
        if fn is None or fn2 is None or fn.hash != fn2.hash or r.extent.start.offset < p.extent.start.offset: continue
        names = set(re.findall(r"[A-Za-z_]\w*", C)); bad = False
        for x, _ in _walk(fn):                                           # C means the same where the whole is made
            if x.kind in (K.VAR_DECL, K.PARM_DECL) and x.spelling in names and x.location.offset > p.extent.start.offset: bad = True
            if x.extent.start.offset > p.extent.start.offset and x.extent.start.offset < r.extent.start.offset and x.kind in (K.BINARY_OPERATOR, K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) \
                    and re.match(rf"\s*(?:\+\+|--)?\s*(?:\w+(?:->|\.))*(?:{'|'.join(map(re.escape, names)) or '-'})\s*(?:=(?!=)|\+\+|--|[-+*/]=|$)", _txt(src, x)): bad = True
        if bad: continue
        make = f"new {T}[({R}) * {own}{n}_cols]()" if new else f"({T} *)calloc(({R}) * {own}{n}_cols, sizeof({T}))"
        edits += [(p.extent.start.offset, p.extent.end.offset, f"{own}{n}_cols = {C};\n{_indent_at(src, p.extent.start.offset)}{own}{n} = {make}"), (r.extent.start.offset, _semi_end(src, r.extent.end.offset), "")]
        edits.sort()
        if any(x[1] > y[0] for x, y in zip(edits, edits[1:])): continue
        return edits


@_again
def vla_rows(tu, src, path):
    """`T d[A][B];` with lengths that are not constants is `int d_cols = B; T d[(A) * d_cols];`, and `d[i][j]` is `d[(i) * d_cols + (j)]`."""
    for f, _ in _walk(tu.cursor):
        if f.kind not in BODIES or not f.is_definition() or not _mine(f, path): continue
        for s, _ in _walk(f):
            if s.kind != K.DECL_STMT or len(_kids(s)) != 1 or _kids(s)[0].kind != K.VAR_DECL: continue
            d = _kids(s)[0]
            m = re.fullmatch(rf"(int|long|long long|double|float|unsigned int|unsigned)\s+{re.escape(d.spelling)}\s*\[([^\[\]]+)\]\s*\[([^\[\]]+)\]\s*;?", _txt(src, s))
            if not m or d.type.get_canonical().kind != TK.VARIABLEARRAY or re.search(r"\w\s*\(|\+\+|--", m[2] + " " + m[3]): continue
            n = d.spelling; edits, ok = [], re.search(rb"\b" + n.encode() + rb"_cols\b", src) is None
            for c, ps in _path(f):
                if c.kind != K.DECL_REF_EXPR or c.referenced is None or c.referenced.hash != d.hash: continue
                q = _chain(ps)
                if len(q) < 2 or q[0].kind != K.ARRAY_SUBSCRIPT_EXPR or q[1].kind != K.ARRAY_SUBSCRIPT_EXPR or _strip(_kids(q[0])[0]).extent != c.extent or _strip(_kids(q[1])[0]).extent != q[0].extent: ok = False; break
                edits += [(c.extent.end.offset, _kids(q[0])[1].extent.start.offset, "[("), (_kids(q[0])[1].extent.end.offset, _kids(q[1])[1].extent.start.offset, f") * {n}_cols + ("), (_kids(q[1])[1].extent.end.offset, q[1].extent.end.offset, ")]")]
            edits.sort()
            if not ok or any(x[1] > y[0] for x, y in zip(edits, edits[1:])): continue
            return [(s.extent.start.offset, _semi_end(src, s.extent.end.offset), f"int {n}_cols = {m[3].strip()};\n{_indent_at(src, s.extent.start.offset)}{m[1]} {n}[({m[2].strip()}) * {n}_cols];"), *edits]


@_again
def choice_calls(tu, src, path):
    """`c ? f(x) : g(y);` as a statement is an if and an else."""
    for s in _stmts(tu, path):
        x = _strip(s)
        if x.kind != K.CONDITIONAL_OPERATOR or len(_kids(x)) != 3: continue
        a, b = s.extent.start.offset, _semi_end(src, s.extent.end.offset); ind = _indent_at(src, a)
        c, p, q = (_txt(src, z) for z in _kids(x))
        return [(a, b, f"if ({c}) {{\n{ind}    {p};\n{ind}}} else {{\n{ind}    {q};\n{ind}}}")]


@_again
def counted_ones(tu, src, path):
    """`(char*)calloc(1, n)` is n bytes: `calloc(n, sizeof(char))`."""
    for c, ps in _path(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("calloc", "malloc") or not _mine(c, path): continue
        a = list(c.get_arguments()); q = _chain(ps)
        if not a or not q or q[0].kind != K.CSTYLE_CAST_EXPR or q[0].type.get_canonical().kind != TK.POINTER: continue
        e = q[0].type.get_canonical().get_pointee().get_canonical()
        if e.kind not in (TK.CHAR_S, TK.UCHAR, TK.SCHAR, TK.BOOL) or "sizeof" in _txt(src, c): continue
        if c.spelling == "calloc" and _txt(src, a[0]).strip() == "1": n = a[1]
        elif c.spelling == "calloc" and _txt(src, a[1]).strip() == "1": n = a[0]
        else: continue
        return [(c.extent.start.offset, c.extent.end.offset, f"calloc({_txt(src, n)}, sizeof({e.spelling}))")]


@_again
def counted_places_of_arrays(tu, src, path):
    """`a[e]++;` on an ordinary array: `a[e] = a[e] + 1;`, with e named first when it is more than a name."""
    for s in _stmts(tu, path):
        x = _strip(s)
        both = x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR and len(_kids(x)) == 2 and _strip(_kids(x)[1]).type.get_canonical().kind == x.type.get_canonical().kind
        if not both and (x.kind != K.UNARY_OPERATOR or not re.search(r"^(\+\+|--)|(\+\+|--)$", _txt(src, x))): continue
        l = _strip(_kids(x)[0])
        if l.kind != K.ARRAY_SUBSCRIPT_EXPR or l.type.get_canonical().kind not in (TK.INT, TK.LONG, TK.LONGLONG, TK.UINT, TK.ULONG, TK.ULONGLONG): continue
        v, i = _kids(l); v = _strip(v)
        if v.kind != K.DECL_REF_EXPR or v.type.get_canonical().kind != TK.CONSTANTARRAY: continue
        op = _op(src, x)[:-1] if both else "+" if "++" in _txt(src, x) else "-"; by = f"({_txt(src, _kids(x)[1])})" if both else "1"
        if op not in ("+", "-", "*", "&", "|", "^") or both and re.search(r"\w\s*\(", by): continue
        a, b = s.extent.start.offset, _semi_end(src, s.extent.end.offset); ind = _indent_at(src, a); e, pre = _txt(src, i), ""
        if not re.fullmatch(r"\w+", e):
            ty = _strip(i).type.get_canonical().spelling.replace("const ", "")
            if ty not in ("int", "long", "unsigned int", "unsigned long", "long long"): ty = "int"
            k = 1
            while f"at_{k}".encode() in src: k += 1
            pre = f"{ty} at_{k} = {e};\n{ind}"; e = f"at_{k}"
        return [(a, b, f"{pre}{v.spelling}[{e}] = {v.spelling}[{e}] {op} {by};")]


@_again
def self_returns(tu, src, path):
    """`T* f(T* p, ...) { ...; return p; }`, always called as `x = f(x, ...);`, returns nothing."""
    calls = {}
    for c, ps in _path(tu.cursor):
        if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.kind == K.FUNCTION_DECL and _mine(c, path): calls.setdefault(c.referenced.canonical.hash, []).append((c, _chain(ps)))
    decls = {}
    for c in tu.cursor.get_children():
        if c.kind == K.FUNCTION_DECL and _mine(c, path): decls.setdefault(c.canonical.hash, []).append(c)
    for h, ds in decls.items():
        d = next((x for x in ds if x.is_definition()), None)
        if d is None or d.result_type.get_canonical().kind != TK.POINTER or d.spelling == "main": continue
        rs = [x for x, ps in _path(_body(d)) if x.kind == K.RETURN_STMT]; ps = list(d.get_arguments())
        if not rs or any(not _kids(r) for r in rs) or _kids(_body(d))[-1].kind != K.RETURN_STMT: continue
        v = _strip(_kids(rs[0])[0])
        i = next((i for i, p in enumerate(ps) if v.kind == K.DECL_REF_EXPR and v.referenced is not None and p.hash == v.referenced.hash), None)
        if i is None or ps[i].type.get_canonical() != d.result_type.get_canonical() or any(re.sub(r"[()\s]", "", _txt(src, _kids(r)[0])) != ps[i].spelling for r in rs): continue
        n = ps[i].spelling; bad = False
        for x, _ in _walk(_body(d)):
            if x.kind == K.VAR_DECL and x.spelling == n: bad = True
            if x.kind in (K.BINARY_OPERATOR, K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and re.match(rf"\(?\s*(?:\+\+|--|&)?\s*{n}\s*(?:=(?!=)|\+\+|--|[-+]=|$)", _txt(src, x)): bad = True
        if bad or _changes(_body(d), n, src): continue
        edits = []
        for c, q in calls.get(h, []):
            if not q or q[0].kind != K.CALL_EXPR or _strip(_kids(q[0])[0]).extent != c.extent: bad = True; break
            k = q[0]; a = _txt(src, list(k.get_arguments())[i]).strip(); up = q[1]
            if up.kind == K.COMPOUND_STMT: continue
            if up.kind == K.BINARY_OPERATOR and len(q) > 2 and q[2].kind == K.COMPOUND_STMT and _op(src, up) == "=" and _txt(src, _kids(up)[0]).strip() == a and re.fullmatch(r"\w+", a): edits.append((up.extent.start.offset, k.extent.start.offset, "")); continue
            bad = True; break
        if bad: continue
        for x in ds:
            m = re.match(r"(?:(?:static|inline)\s+)*", _txt(src, x)); edits.append((x.extent.start.offset + m.end(), x.location.offset, "void "))
        last = _kids(_body(d))[-1]
        for r in rs: edits.append((r.extent.start.offset, _semi_end(src, r.extent.end.offset), "" if r.hash == last.hash else "return;"))
        return edits


def _changes(root, name, src):
    """The statements and loop headers in root that change the variable `name`, as text."""
    out = []
    for x, _ in _walk(root):
        if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.UNARY_OPERATOR):
            t = _txt(src, x).strip()
            if re.match(rf"\(?\s*(?:\+\+|--|&)\s*{name}\b", t) or re.match(rf"{name}\s*(?:\+\+|--|[-+*/%&|^]=|<<=|>>=|=(?!=))", t): out.append(t)
        elif x.kind == K.CALL_EXPR and any(a.kind == K.DECL_REF_EXPR and a.spelling == name for a in x.get_arguments()):
            f = x.referenced
            if f is None or any(p.type.get_canonical().kind == TK.LVALUEREFERENCE and not p.type.get_canonical().get_pointee().is_const_qualified() for p in (f.get_arguments() or [])): out.append("call")
        elif x.kind == K.LAMBDA_EXPR: out.append("lambda")
    return out


_ROOT = r"(?:std\s*::\s*)?(?:sqrt|sqrtf|sqrtl)\s*\(\s*(?:static_cast\s*<\s*(?:double|float|long double)\s*>\s*\(\s*(\w+)\s*\)|\(\s*(?:double|long double)\s*\)\s*(\w+)|(\w+))\s*\)"


@_again
def square_tests(tu, src, path):
    """A loop's `i * i <= n` is worked out as long long, where it can't overflow; `i <= sqrt(n)` is that same test when i counts up from 0 or more."""
    for f, _ in _walk(tu.cursor):
        if f.kind not in BODIES or not f.is_definition() or not _mine(f, path): continue
        vs = {}
        for x, _ in _walk(f):
            if x.kind in (K.VAR_DECL, K.PARM_DECL): vs.setdefault(x.spelling, []).append(x)
        one = lambda n, ks: len(vs.get(n, [])) == 1 and vs[n][0].type.get_canonical().kind in ks
        for w, _ in _walk(f):
            if w.kind not in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT): continue
            body = _kids(w)[-1] if w.kind != K.DO_STMT else _kids(w)[0]
            for c in _kids(w):
                if c.hash == body.hash: continue
                for x, _ in _walk(c):
                    if x.kind != K.BINARY_OPERATOR or len(_kids(x)) != 2 or _op(src, x) not in ("<", "<="): continue
                    l, r = _kids(x); L, R, op = _txt(src, l).strip(), _txt(src, r).strip(), _op(src, x)
                    m = re.fullmatch(r"\(?\s*(\w+)\s*\*\s*\1\s*\)?", L)
                    if m and _strip(l).type.get_canonical().kind == TK.INT and r.type.get_canonical().kind in (TK.INT, TK.LONG, TK.LONGLONG):
                        return [(l.extent.start.offset, l.extent.end.offset, f"static_cast<long long>({m[1]}) * {m[1]}")]
                    if not re.fullmatch(r"\w+", L) or not one(L, (TK.INT,)): continue
                    m = re.fullmatch(_ROOT, R) or re.fullmatch(r"(?:std\s*::\s*)?floor\s*\(\s*" + _ROOT + r"\s*\)", R) or re.fullmatch(r"\(\s*int\s*\)\s*" + _ROOT, R) or re.fullmatch(r"static_cast\s*<\s*int\s*>\s*\(\s*" + _ROOT + r"\s*\)", R)
                    named = None
                    if not m and re.fullmatch(r"\w+", R) and len(vs.get(R, [])) == 1 and vs[R][0].kind == K.VAR_DECL and vs[R][0].type.get_canonical().kind in (TK.INT, TK.DOUBLE):
                        named = vs[R][0]; t = _txt(src, named)
                        q = re.fullmatch(rf"[\w\s]+?\b{R}\s*(?:=\s*|\(\s*)(.+?)\)?", t, re.S) if "=" not in t else re.fullmatch(rf"[\w\s]+?\b{R}\s*=\s*(.+)", t, re.S)
                        e = q[1].strip() if q else ""
                        m = re.fullmatch(_ROOT, e) or re.fullmatch(r"\(\s*int\s*\)\s*" + _ROOT, e) or re.fullmatch(r"static_cast\s*<\s*int\s*>\s*\(\s*" + _ROOT + r"\s*\)", e)
                        if m and (named.type.is_const_qualified() is False and _changes(f, R, src)): m = None
                    if not m: continue
                    if op == "<" and re.search(r"\bint\b|floor", R if named is None else _txt(src, named)): continue              # i < (int)sqrt(n) is not i * i < n
                    n = next(g for g in m.groups() if g)
                    if not one(n, (TK.INT,)) or named is not None and any(True for _ in _changes(f, n, src)): continue
                    d = vs[L][0]; s = re.fullmatch(rf".*\b{L}\s*(?:=\s*|\(|\{{)\s*(\d+)\s*[)}}]?", _txt(src, d), re.S)
                    ups = _changes(f, L, src)
                    if d.kind != K.VAR_DECL or not s or not all(re.fullmatch(rf"\+\+\s*{L}|{L}\s*\+\+|{L}\s*\+=\s*\d+|{L}\s*=\s*{L}\s*\+\s*\d+|{L}\s*=\s*\d+", u) for u in ups): continue
                    return [(l.extent.start.offset, l.extent.end.offset, f"static_cast<long long>({L}) * {L}"), (r.extent.start.offset, r.extent.end.offset, n)]


@_again
def read_fields(tu, src, path):
    """`std::cin >> s.f;` reads into a variable first. A read that fails leaves the field as it would have been left."""
    for s in _stmts(tu, path):
        c = _strip(s)
        if c.kind != K.CALL_EXPR or c.spelling != "operator>>": continue
        ops = []; x = c
        while x.kind == K.CALL_EXPR and x.spelling == "operator>>":
            a = list(x.get_arguments())
            if len(a) == 1:
                k = _kids(x)[0]
                while k.kind in (K.MEMBER_REF_EXPR, K.UNEXPOSED_EXPR) and _kids(k): k = _kids(k)[0]
                a = [k, a[0]]
            if len(a) != 2: break
            ops.append(a[1]); x = _strip(a[0])
        if re.sub(r"\s", "", _txt(src, x)) not in ("std::cin", "cin") or not ops: continue
        ops.reverse()
        if not any(_strip(o).kind == K.MEMBER_REF_EXPR and o.type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.DOUBLE, TK.FLOAT) and _pure(o, src) for o in ops): continue
        ind = _indent_at(src, s.extent.start.offset); out = []; k = 1
        for o in ops:
            t = o.type.get_canonical(); e = _txt(src, o)
            if _strip(o).kind == K.MEMBER_REF_EXPR and t.kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.DOUBLE, TK.FLOAT) and _pure(o, src):
                while f"read_{k}".encode() in src: k += 1
                out.append(f"{t.spelling} read_{k} = {e};\n{ind}{_txt(src, x)} >> read_{k};\n{ind}{e} = read_{k};"); k += 1
            else: out.append(f"{_txt(src, x)} >> {e};")
        return [(s.extent.start.offset, _semi_end(src, s.extent.end.offset), f"\n{ind}".join(out))]


@_again
def recursive_results(tu, src, path):
    """A function that calls itself and returns a struct of up to four numbers gives them back through references: `S x = f(p->left);` ->
    `S x; int f_1 = 0; int f_2 = 0; f(p->left, f_1, f_2); x.a = f_1; x.b = f_2;`"""
    NUMS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.DOUBLE, TK.FLOAT, TK.BOOL)
    fs = {}
    for c in tu.cursor.get_children():
        if c.kind == K.FUNCTION_DECL and _mine(c, path): fs.setdefault(c.canonical.hash, []).append(c)
    for h, ds in fs.items():
        d = next((x for x in ds if x.is_definition()), None)
        if d is None or d.result_type.get_canonical().kind != TK.RECORD: continue
        S = d.result_type.get_canonical().get_declaration().get_definition()
        if S is None or not _mine(S, path) or S.kind != K.STRUCT_DECL or S.semantic_parent.kind != K.TRANSLATION_UNIT: continue
        fd = _kids(S)
        if not 1 <= len(fd) <= 4 or any(f.kind != K.FIELD_DECL or f.type.get_canonical().kind not in NUMS for f in fd): continue
        calls = [(c, _chain(ps)) for c, ps in _path(tu.cursor) if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash == h and _mine(c, path)]
        if not any(d.extent.start.offset <= c.extent.start.offset < d.extent.end.offset for c, _ in calls): continue
        names = [f.spelling for f in fd]; T = [re.sub("^const ", "", f.type.get_canonical().spelling) for f in fd]; o = f"{d.spelling}_out"
        if o.encode() in src or f"{d.spelling}_r".encode() in src: continue
        edits, ok, k = [], True, 0
        def values(e):
            """The fields' values of a returned expression, or None."""
            t = _txt(src, e).strip(); m = re.fullmatch(rf"(?:{S.spelling}\s*)?\{{(.*)\}}", t, re.S)
            if m:
                il = next((x for x, _ in _walk(e) if x.kind == K.INIT_LIST_EXPR), None)
                vs = [_txt(src, x).strip() for x in _kids(il)] if il is not None else []
                zero = lambda t: {"bool": "false", "double": "0.0", "float": "0.0f"}.get(t, "0")
                if il is not None and re.sub(r"[\s,]", "", "".join(vs)) == re.sub(r"[\s,]", "", m[1]) or not m[1].strip(): return vs + [zero(t) for t in T[len(vs):]]
                return None
            return [f"{t}.{n}" for n in names] if re.fullmatch(r"\w+(?:\.\w+)*", t) else None
        zero = {"bool": "false", "double": "0.0", "float": "0.0f"}
        for r, _ in _path(_body(d)):
            if r.kind != K.RETURN_STMT: continue
            vs = values(_kids(r)[0]) if _kids(r) else None
            if vs is None or any(re.search(rf"\b{d.spelling}\s*\(", v) for v in vs): ok = False; break
            edits.append((r.extent.start.offset, _semi_end(src, r.extent.end.offset), "{ " + " ".join(f"{o}_{n} = {v};" for n, v in zip(names, vs)) + " return; }"))
        if not ok: continue
        for c, q in calls:
            while q and q[0].kind == K.CALL_EXPR and q[0].extent == c.extent: q = q[1:]
            st = q[0] if q else None
            if st is None: ok = False; break
            args = _txt(src, c); close = args.rstrip().rfind(")"); k += 1
            inside = d.extent.start.offset <= c.extent.start.offset < d.extent.end.offset           # its own call: the results come through its own references
            tmp = [f"{o}_{n}" for n in names] if inside else [f"{d.spelling}_r{k}_{n}" for n in names]
            decl = "" if inside else " ".join(f"{t} {x} = {zero.get(t, '0')};" for t, x in zip(T, tmp))
            has = len([a for a in c.get_arguments()]) > 0
            call = args[:close] + (", " if has else "") + ", ".join(tmp) + ");"
            if st.kind == K.COMPOUND_STMT: edits.append((c.extent.start.offset, _semi_end(src, c.extent.end.offset), f"{decl} {call}")); continue
            if st.kind == K.VAR_DECL and len(q) > 2 and q[1].kind == K.DECL_STMT and len(_kids(q[1])) == 1 and q[2].kind == K.COMPOUND_STMT and st.type.get_canonical().kind == TK.RECORD:
                edits.append((q[1].extent.start.offset, _semi_end(src, q[1].extent.end.offset), f"{decl} {call} {S.spelling} {st.spelling}{{{', '.join(tmp)}}};")); continue
            full = st
            if st.kind in (K.BINARY_OPERATOR, K.CALL_EXPR) and len(q) > 1 and q[1].kind == K.COMPOUND_STMT:
                m = re.fullmatch(r"([\w.]+)\s*=\s*" + re.escape(args.strip()), _txt(src, st).strip(), re.S)
                if m and not re.search(rf"\b{re.escape(m[1])}\b", args): edits.append((st.extent.start.offset, _semi_end(src, st.extent.end.offset), f"{decl} {call} " + " ".join(f"{m[1]}.{n} = {x};" for n, x in zip(names, tmp)))); continue
            # `f(t).height` inside a statement: worked out just before it
            i = next((i for i in range(len(q) - 1) if q[i + 1].kind == K.COMPOUND_STMT), None)
            if st.kind == K.MEMBER_REF_EXPR and not inside and i is not None and q[i].kind in (K.CALL_EXPR, K.BINARY_OPERATOR, K.DECL_STMT, K.RETURN_STMT) and not any(z.kind in (K.CONDITIONAL_OPERATOR, K.LAMBDA_EXPR) or z.kind == K.BINARY_OPERATOR and _op(src, z) in ("&&", "||") for z in q[:i + 1]) \
                    and sum(1 for z, _ in calls if q[i].extent.start.offset <= z.extent.start.offset < q[i].extent.end.offset) == 1:
                edits += [(q[i].extent.start.offset, q[i].extent.start.offset, f"{decl} {call}\n{_indent_at(src, q[i].extent.start.offset)}"), (st.extent.start.offset, st.extent.end.offset, f"{d.spelling}_r{k}_{st.spelling}")]; continue
            ok = False; break
        if not ok: continue
        for x in ds:
            m = re.match(r"(?:(?:static|inline)\s+)*", _txt(src, x)); a = x.extent.start.offset + m.end(); edits.append((a, x.location.offset, "void "))
            i = src.index(b"(", x.location.offset); dep = 0; j = i
            while True:
                ch = src[j:j + 1]; dep += (ch == b"(") - (ch == b")")
                if dep == 0: break
                j += 1
            edits.append((j, j, (", " if list(x.get_arguments()) else "") + ", ".join(f"{t}& {o}_{n}" for t, n in zip(T, names))))
        edits.sort()
        if any(p[1] > q[0] for p, q in zip(edits, edits[1:])): continue
        return edits


@_again
def recursive_locals(tu, src, path):
    """In a function that calls itself, a local struct of numbers that is only used field by field is one variable per field."""
    NUMS = (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.DOUBLE, TK.FLOAT, TK.BOOL); zero = {"bool": "false", "double": "0.0", "float": "0.0f"}
    for f, _ in _walk(tu.cursor):
        if f.kind != K.FUNCTION_DECL or not f.is_definition() or not _mine(f, path): continue
        if not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash == f.canonical.hash for x, _ in _walk(_body(f))): continue
        for s, _ in _walk(_body(f)):
            if s.kind != K.DECL_STMT or len(_kids(s)) != 1 or _kids(s)[0].kind != K.VAR_DECL: continue
            v = _kids(s)[0]; t = v.type.get_canonical()
            if t.kind != TK.RECORD: continue
            S = t.get_declaration().get_definition()
            if S is None or not _mine(S, path): continue
            fd = [k for k in _kids(S)]
            if not 1 <= len(fd) <= 6 or any(k.kind != K.FIELD_DECL or k.type.get_canonical().kind not in NUMS for k in fd): continue
            m = re.fullmatch(rf"(?:const\s+)?(?:struct\s+)?{S.spelling}\s+{v.spelling}\s*(?:=\s*)?(?:{S.spelling}\s*)?(\{{.*\}})?", _txt(src, v), re.S)
            if not m or any(re.search(rb"\b" + f"{v.spelling}_{k.spelling}".encode() + rb"\b", src) for k in fd): continue
            il = next((x for x, _ in _walk(v) if x.kind == K.INIT_LIST_EXPR), None)
            vals = [_txt(src, x) for x in _kids(il)] if il is not None and m[1] and m[1].strip("{} \n\t") else []
            if m[1] and re.sub(r"[\s,{}]", "", "".join(vals)) != re.sub(r"[\s,{}]", "", m[1]): continue
            edits, ok = [], True
            for x, ps in _path(_body(f)):
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash:
                    q = _chain(ps)[0]
                    if q.kind != K.MEMBER_REF_EXPR or _txt(src, q) != f"{v.spelling}.{q.spelling}" or any(z.kind == K.LAMBDA_EXPR for z in ps): ok = False; break
                    edits.append((q.extent.start.offset, q.extent.end.offset, f"{v.spelling}_{q.spelling}"))
            if not ok: continue
            def start(i, k):
                if i < len(vals): return vals[i]
                e = [x for x in _kids(k) if x.kind != K.TYPE_REF]; return _txt(src, e[-1]) if e else zero.get(k.type.get_canonical().spelling, "0")
            ind = _indent_at(src, s.extent.start.offset)
            ds = f"\n{ind}".join(f"{re.sub('^const ', '', k.type.get_canonical().spelling)} {v.spelling}_{k.spelling} = {start(i, k)};" for i, k in enumerate(fd))
            return [(s.extent.start.offset, _semi_end(src, s.extent.end.offset), ds), *edits]

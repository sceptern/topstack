"""V75: vectors that travel between functions, written the way people write them.

  vector_values   a vector made in the middle of an expression (`f({1, 2})`, `a.values() == res`,
                  `for (int x : f())`) is given a name just before the statement
  vector_results  `std::vector<T> f(...)`, a function or a method, becomes `void f(..., std::vector<T>& out)`:
                  the caller's vector is filled in place, so there is nothing to hand over
  vector_tests    `a == b` and `a != b` of vectors of numbers compare them element by element

They work on plain C++ and leave plain C++: the later passes turn the vectors into GrowBufs.
"""
from text_type import is_text
import re
import clang.cindex as cl
import certify_rewrites as cr
from certify_rewrites import K, ROOT, _walk, _kids, _strip, _txt, _apply, _semi_end, _indent_at, _body, _mine, _in_lambda
from array_rewrites import Unit, refused, fresh, nid, _whole, LOOPS, _PRINTS

TK = cl.TypeKind


def _is_vec(t):
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    return re.sub(r"^const ", "", t.get_canonical().spelling).startswith("std::vector<")


def _elem_text(t):
    """The element type as C++ text, or None for one with no short name."""
    t = t.get_pointee() if t.kind == TK.LVALUEREFERENCE else t
    e = t.get_canonical().get_template_argument_type(0).get_canonical()
    while_ = e
    if while_.kind == TK.POINTER: while_ = while_.get_pointee().get_canonical()
    s = e.spelling
    if s.startswith("std::vector<"):
        i = _elem_text(e); return None if i is None else f"std::vector<{i}>"
    if is_text(s): return "std::string"
    if "<" in s or "(" in s or "lambda" in s or "$" in s: return None
    return s


def _value(e):
    """e under implicit conversions, copies and moves of the whole vector."""
    e = _strip(e)
    while True:
        ks = _kids(e)
        if e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(ks) == 1: e = _strip(ks[0]); continue
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(ks) == 1 and _is_vec(ks[0].type): e = _strip(ks[0]); continue
        if e.kind == K.CALL_EXPR and e.spelling == "move" and len(list(e.get_arguments())) == 1: e = _strip(list(e.get_arguments())[0]); continue
        return e


def _spot(u, c):
    """The statement a value of c can be named in front of, or None. A range for reads its range once, first."""
    x = c
    while x is not None:
        p = u.parent.get(nid(x))
        if p is not None and p.kind == K.CXX_FOR_RANGE_STMT and x.hash != _kids(p)[-1].hash:
            q = u.parent.get(nid(p)); return p if q is not None and q.kind == K.COMPOUND_STMT else None
        if p is None or p.kind in (K.COMPOUND_STMT, K.LAMBDA_EXPR) or p.kind in LOOPS: break
        x = p
    st = u.stmt(c)
    return None if st is None or u.maybe(c, st) else st


def _printing(u):
    """Functions that print, themselves or through what they call."""
    calls, out = {}, set()
    for f in u.fns:
        h = f.canonical.hash; calls[h] = set()
        for x, _ in _walk(_body(f)):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and _PRINTS.fullmatch(x.spelling) and not _mine(x.referenced, u.path): out.add(h)
            if x.kind == K.CALL_EXPR and x.referenced is not None: calls[h].add(x.referenced.canonical.hash)
    while True:
        more = {h for h, cs in calls.items() if h not in out and cs & out}
        if not more: return out
        out |= more


def _results(u):
    """The functions of the file that give back a vector, each with its calls."""
    fs = {f.canonical.hash: f for f in u.fns if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and f.spelling not in ("main", ROOT)
          and not f.spelling.startswith("operator") and f.result_type.kind != TK.LVALUEREFERENCE and _is_vec(f.result_type) and _elem_text(f.result_type)
          and not (f.kind == K.CXX_METHOD and f.is_virtual_method()) and "auto" not in _txt(u.src, f)[:12]}
    calls, named = {h: [] for h in fs}, {}
    for c, p in _walk(u.tu.cursor):
        if not _mine(c, u.path) or c.referenced is None: continue
        h = c.referenced.canonical.hash
        if h not in fs: continue
        if c.kind == K.CALL_EXPR: calls[h].append(c); named[h] = named.get(h, 0) - 1
        elif c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): named[h] = named.get(h, 0) + 1
    for h, n in named.items():
        if n > 0: fs.pop(h)                             # its address is taken
    return fs, calls


def _site(u, c):
    """How a call's vector is used: ("init", var, stmt), ("set", target, stmt), ("drop", stmt), ("ret", stmt) or None."""
    x, p = c, u.parent.get(nid(c))
    while p is not None and (p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) or p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR and len(_kids(p)) == 1 and _is_vec(p.type)):
        x, p = p, u.parent.get(nid(p))
    if p is None: return None
    if p.kind == K.COMPOUND_STMT: return "drop", None, x
    if p.kind == K.RETURN_STMT and not _in_lambda(p): return "ret", None, p
    if p.kind == K.VAR_DECL and _is_vec(p.type):
        d = u.parent.get(nid(p)); q = u.parent.get(nid(d)) if d is not None else None
        if d is not None and d.kind == K.DECL_STMT and len(_kids(d)) == 1 and q is not None and q.kind == K.COMPOUND_STMT and "static" not in u.text(d).split(): return "init", p, d
    if p.kind == K.CALL_EXPR and p.spelling == "operator=" and len(list(p.get_arguments())) == 2 and u.is_stmt(p):
        l = _strip(list(p.get_arguments())[0])
        if l.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and nid(_value(list(p.get_arguments())[1])) == nid(c): return "set", l, p
    return None


def vector_values(path, flags):
    done = 0
    while done < 80:
        u = Unit(path, flags)
        if u.errs: return done
        fs, calls = _results(u); prints = _printing(u); edit = None
        cand = []
        for h, cs in calls.items():
            if h in fs: cand += [(c, h) for c in cs if _site(u, c) is None]
        for c, _ in _walk(u.tu.cursor):                 # a vector written out as an argument or beside ==
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.referenced is None: continue
            user = _mine(c.referenced, path); same = c.spelling in ("operator==", "operator!=")
            if not user and not same: continue
            ps = list(c.referenced.get_arguments())
            for i, a in enumerate(c.get_arguments()):
                if i < len(ps) and not _is_vec(ps[i].type) and not same or not _is_vec(a.type) and _value(a).kind != K.INIT_LIST_EXPR: continue
                v = _value(a); t = u.text(a).strip()
                if i < len(ps) and ps[i].type.kind == TK.LVALUEREFERENCE and not ps[i].type.get_pointee().is_const_qualified(): continue
                if t.startswith("{") or re.match(r"(?:std::)?vector\s*<.*>\s*[({]", t, re.S): cand.append((a, None))
        # innermost first
        for c, h in sorted(cand, key=lambda z: (z[0].extent.end.offset - z[0].extent.start.offset, z[0].extent.start.offset)):
            st = _spot(u, c)
            if st is None: continue
            if h in prints and (re.search(r"<<|\bprintf\b", u.text(st).split("{")[0])): continue
            if h is not None:
                own = [x for x, _ in _walk(st) if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in u.defs and nid(x) != nid(c) and x.extent.start.offset < c.extent.start.offset
                       and not (x.extent.end.offset >= c.extent.end.offset) and st.kind != K.CXX_FOR_RANGE_STMT]
                if any(x.referenced.canonical.hash not in fs for x in own): continue    # a call before it may matter to it
            T = _elem_text(fs[h].result_type) if h is not None else _elem_text(c.type if _is_vec(c.type) else next((x.type for x, _ in _walk(c) if _is_vec(x.type)), c.type)) if _is_vec(c.type) or any(_is_vec(x.type) for x, _ in _walk(c)) else None
            if T is None: continue
            t = fresh(u.src, "l"); o = st.extent.start.offset; e = u.text(c).strip()
            edit = [(o, o, f"std::vector<{T}> {t}{e if e.startswith('{') else ' = ' + e};\n{_indent_at(u.src, o)}".replace(f"{t}{{", f"{t} = {{", 1)),
                    (c.extent.start.offset, c.extent.end.offset, t)]
            _apply(path, u.src, edit)
            if refused(path, u.src, flags, "vector_values"): edit = None; continue
            done += 1; break
        if edit is None: return done
    return done


def vector_results(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    src = u.src; fs, calls = _results(u)
    ok = {h for h in fs if all(_site(u, c) is not None and (_site(u, c)[0] != "ret" or u.fn(c) is not None) for c in calls[h])}
    while True:                                          # `return g(x);` needs its own function to change too
        bad = {h for h in ok if any(_site(u, c)[0] == "ret" and u.fn(c).canonical.hash not in ok for c in calls[h])}
        if not bad: break
        ok -= bad
    if not ok: return 0
    edits, out = [], {}
    def call(c, to):
        t = u.text(c).rstrip(); a = [x for x in c.get_arguments() if u.text(x)]
        return f"{t[:-1].rstrip()}{', ' if a else ''}{to})"
    for h in ok:
        f = fs[h]; T = _elem_text(f.result_type); body = _body(f)
        rs = [x for x, _ in _walk(body) if x.kind == K.RETURN_STMT and not _in_lambda(x)]
        val = {nid(r): _value(_kids(r)[0]) if _kids(r) else None for r in rs}
        loc = {v.referenced.hash: v.referenced for v in val.values() if v is not None and v.kind == K.DECL_REF_EXPR and v.referenced is not None and v.referenced.kind == K.VAR_DECL
               and u.fn(v.referenced) is not None and u.fn(v.referenced).canonical.hash == h}
        v = next(iter(loc.values())) if len(loc) == 1 else None
        # the one local it returns can be the caller's vector itself
        if v is not None:
            d = u.parent.get(nid(v)); q = u.parent.get(nid(d)) if d is not None else None
            names = [x for x, _ in _walk(f) if x.kind in (K.VAR_DECL, K.PARM_DECL) and x.spelling == v.spelling]
            init = src[v.location.offset + len(v.spelling):v.extent.end.offset].decode(errors="replace").strip()
            others = [r for r in rs if not (val[nid(r)] is not None and val[nid(r)].kind == K.DECL_REF_EXPR and val[nid(r)].referenced is not None and val[nid(r)].referenced.hash == v.hash)]
            fine = q is not None and q.kind == K.COMPOUND_STMT and nid(q) == nid(body) and len(_kids(d)) == 1 and len(names) == 1 and v.type.kind != TK.LVALUEREFERENCE and "static" not in u.text(d).split() \
                and all(u.text(r).replace(" ", "").rstrip(";") in ("return{}",) for r in others)
            now = None
            if fine:
                m = re.fullmatch(r"\((.*)\)", init, re.S)
                if init in ("", "()", "{}", "= {}", "={}"): now = ""
                elif m:
                    a = cr._split_top(m[1])
                    first = next((x for x, _ in _walk(v) if x.kind != K.VAR_DECL and u.text(x).strip() == a[0].strip()), None)
                    if len(a) == 1 and first is not None and _is_vec(first.type): now = f"{v.spelling} = {a[0]};"
                    elif len(a) == 1 and first is not None: now = f"{v.spelling}.assign({a[0]}, {T}());" if "*" not in T else f"{v.spelling}.assign({a[0]}, nullptr);"
                    elif len(a) == 2: now = f"{v.spelling}.assign({m[1]});"
                elif init.startswith("="): now = f"{v.spelling} {init};" if not any(x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.canonical.hash in ok for x, _ in _walk(v)) else None
                elif init.startswith("{"): now = f"{v.spelling} = {init};"
            if now is None: v = None
            else:
                from array_rewrites import _zero
                now = now.replace(f"{T}()", _zero(T)) if T in ("int", "long", "bool", "double", "float", "char", "long long", "unsigned int", "unsigned long", "short") else now
                edits.append((*_whole(u, d), now))
        name = v.spelling if v is not None else "topstack_out"
        out[h] = name
        for r in rs:
            e = val[nid(r)]; lo, hi = r.extent.start.offset, _semi_end(src, r.extent.end.offset); last = nid(r) == nid(_kids(body)[-1])
            own = u.parent[nid(r)].kind == K.COMPOUND_STMT; end = "" if last else " return;"
            if v is not None and e is not None and e.kind == K.DECL_REF_EXPR: t = "" if last else "return;"
            elif re.sub(r"\s", "", u.text(r)).rstrip(";") in ("return{}",) or e is not None and re.fullmatch(r"(?:std::)?vector<.*>(\(\)|\{\})", re.sub(r"\s", "", u.text(e))): t = (f"{name}.clear();" if v is not None else "") + end or ";"
            elif e is not None and e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.canonical.hash in ok: t = call(e, name) + ";" + end
            else: t = f"{name} = {re.sub(r'^return', '', u.text(r)).strip().rstrip(';')};" + end
            t = t.strip() or ("" if own else ";")
            edits.append((lo, hi, t if own or t in ("return;", ";") else "{ " + t + " }"))
    for c, _ in _walk(u.tu.cursor):                      # its declarations
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and _mine(c, path) and c.canonical.hash in ok:
            h = c.canonical.hash; toks = list(c.get_tokens()); T = _elem_text(c.result_type)
            i = next(i for i, t in enumerate(toks) if t.extent.start.offset == c.location.offset); j = i
            while j >= 2 and toks[j - 1].spelling == "::": j -= 2
            o = c.extent.start.offset; nm = toks[j].extent.start.offset
            pre = re.match(r"(?:\[\[[^\]]*\]\]\s*|(?:static|inline|constexpr)\s+)*", src[o:nm].decode()).group(0).replace("constexpr ", "").replace("[[nodiscard]]", "")
            edits.append((o, nm, pre.lstrip() + "void "))
            d, k = 0, i + 1
            while True:
                d += {"(": 1, ")": -1}.get(toks[k].spelling, 0)
                if d == 0: break
                k += 1
            p = toks[k].extent.start.offset; edits.append((p, p, (", " if list(c.get_arguments()) else "") + f"std::vector<{T}>& {out[h]}"))
    for h in ok:
        T = _elem_text(fs[h].result_type)
        for c in calls[h]:
            how, x, st = _site(u, c); ind = _indent_at(src, st.extent.start.offset); lo, hi = _whole(u, st)
            if how == "ret": continue
            if how == "init": edits.append((lo, hi, f"std::vector<{T}> {x.spelling};\n{ind}{call(c, x.spelling)};"))
            elif how == "set" and x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and u.fn(x.referenced) is not None and not re.search(rf"\b{x.spelling}\b", u.text(c)):
                edits.append((lo, hi, f"{x.spelling}.clear();\n{ind}{call(c, x.spelling)};"))
            else:
                t = fresh(src, "l"); edits.append((lo, hi, f"std::vector<{T}> {t};\n{ind}{call(c, t)};" + (f"\n{ind}{u.text(x)} = {t};" if how == "set" else "")))
    _apply(path, src, sorted(set(edits)))
    return 0 if refused(path, src, flags, "vector_results") else len(ok)


_SAME = """static bool {F}(const std::vector<{T}>& a, const std::vector<{T}>& b) {{
    int n = static_cast<int>(a.size());
    int m = static_cast<int>(b.size());
    if (n != m) return false;
    int i = 0;
    while (i < n) {{
        {T} x = a[i];
        {T} y = b[i];
        if (x != y) return false;
        i = i + 1;
    }}
    return true;
}}
"""


def vector_tests(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    edits, made = [], {}
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in ("operator==", "operator!=") or not _mine(c, path): continue
        a = list(c.get_arguments())
        if len(a) != 2 or not all(_is_vec(x.type) for x in a): continue
        e = a[0].type.get_canonical().get_template_argument_type(0)
        if not cr._scalar(e) or not all(_value(x).kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) for x in a): continue
        a.sort(key=lambda x: x.extent.start.offset); T = e.get_canonical().spelling; F = "topstack_same_" + T.replace(" ", "_")
        if F.encode() + b"(" in u.src and F not in made: return 0
        made[F] = _SAME.format(F=F, T=T)
        no = "!" if cr._cmp_op(u.src, c) == "operator!=" else ""
        edits.append((a[0].extent.start.offset, a[1].extent.end.offset, f"{no}{F}({u.text(a[0])}, {u.text(a[1])})"))
    if not edits: return 0
    first = min((f.extent.start.offset for f in u.fns if u.parent.get(nid(f)) is not None), default=0)
    at = max((m.end() for m in re.finditer(rb"^[ \t]*#[ \t]*include[^\n]*\n", u.src, re.M) if m.end() <= first), default=0)
    edits.append((at, at, "".join(made.values())))
    n = len(edits) - 1; _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "vector_tests") else n


def vector_copies(path, flags):
    """`a = b;` of two vectors of numbers copies b's elements one by one. A local of the function, or the vector a
    result goes to, is not the other one under another name; for any other pair the copy goes through a new one."""
    u = Unit(path, flags)
    if u.errs: return 0
    edits = []
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "operator=" or not _mine(c, path) or not u.is_stmt(c): continue
        a = list(c.get_arguments())
        if len(a) != 2 or not _is_vec(a[0].type) or not _is_vec(a[1].type): continue
        e = a[0].type.get_canonical().get_template_argument_type(0)
        if not cr._scalar(e): continue
        l, r = _strip(a[0]), _value(a[1])
        if "move" in u.text(a[1]) or l.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or r.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): continue
        T = e.get_canonical().spelling; A, B = u.text(l), u.text(r)
        if A == B: continue
        def own(x): return x.kind == K.DECL_REF_EXPR and x.referenced is not None and (x.referenced.kind == K.VAR_DECL and x.referenced.type.kind != TK.LVALUEREFERENCE or x.spelling == "topstack_out")
        lo, hi = _whole(u, c); ind = _indent_at(u.src, lo); t = fresh(u.src, "x")
        copy = lambda to, fro, t: f"for ({T} {t} : {fro}) {{\n{ind}    {to}.push_back({t});\n{ind}}}"
        if own(l) or own(r): edits.append((lo, hi, f"{A}.clear();\n{ind}{copy(A, B, t)}"))
        else:
            v, t2 = fresh(u.src, "l"), fresh(u.src, "x")
            edits.append((lo, hi, f"std::vector<{T}> {v};\n{ind}{copy(v, B, t)}\n{ind}{A}.clear();\n{ind}{copy(A, v, t2)}"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "vector_copies") else len(edits)

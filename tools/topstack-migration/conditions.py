"""V102: forms around classes and conditions, written with statements that the later rules know.

  if_decls          `if (T x = f()) A else B`: `{ T x = f(); if (x) A else B }`; `if (init; test)`, `switch (init; x)` and `while (T x = f())` in the same way
  cin_reads         `std::cin >> a >> n[i];` of numbers and letters: each read goes to a local that starts at the old value (what a failed read leaves), and then `a = in;`
  bounds_split      a loop's `i < std::max(a, b)`: `(i < a || i < b)`; `i < std::min(a, b)`: `(i < a && i < b)`; and the like (whole numbers read from variables and sizes)
  unused_names      `using X = ...;` and `typedef ... X;` whose name is nowhere else in the file any more: left out
"""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _mine, _indent_at
from array_rewrites import Unit, refused, fresh, _whole

TK = cl.TypeKind


def _close(src, i):
    """The place of the `)` that closes the `(` at i; strings and comments are passed over."""
    n, d = len(src), 0
    while i < n:
        c = src[i:i + 1]
        if c in (b'"', b"'"):
            j = i + 1
            while j < n and src[j:j + 1] != c: j += 2 if src[j:j + 1] == b"\\\\" else 1
            i = j + 1; continue
        if src[i:i + 2] == b"//": i = src.find(b"\n", i); i = n if i < 0 else i; continue
        if src[i:i + 2] == b"/*": i = src.find(b"*/", i) + 2; continue
        if c in (b"(", b"[", b"{"): d += 1
        elif c in (b")", b"]", b"}"):
            d -= 1
            if d == 0: return i
        i += 1
    return -1


def _semi(src, a, b):
    """The first `;` of src[a:b] that is not inside brackets or a string."""
    d = 0; i = a
    while i < b:
        c = src[i:i + 1]
        if c in (b'"', b"'"):
            j = i + 1
            while j < b and src[j:j + 1] != c: j += 2 if src[j:j + 1] == b"\\\\" else 1
            i = j + 1; continue
        if c in (b"(", b"[", b"{"): d += 1
        elif c in (b")", b"]", b"}"): d -= 1
        elif c == b";" and d == 0: return i
        i += 1
    return -1


def if_decls(path, flags):
    n = 0; skip = set()
    while n < 200:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind not in (K.IF_STMT, K.WHILE_STMT, K.SWITCH_STMT) or not _mine(c, path) or c.extent.start.offset in skip: continue
            a, b = c.extent.start.offset, c.extent.end.offset
            m = re.match(rb"(?:if|while|switch)\s*\(", u.src[a:b])
            if not m: continue
            o = a + m.end() - 1; e = _close(u.src, o)
            if e < 0: continue
            s = _semi(u.src, o + 1, e) if c.kind != K.WHILE_STMT else -1
            head = u.src[o + 1:e]; ind = _indent_at(u.src, a)
            if s >= 0: first, test = u.src[o + 1:s + 1].decode(errors="replace").strip(), u.src[s + 1:e].decode(errors="replace").strip()
            else:
                v = [k for k in _kids(c) if k.kind == K.VAR_DECL] or [k for d in _kids(c)[:1] if d.kind == K.DECL_STMT for k in _kids(d) if k.kind == K.VAR_DECL]
                v = [k for k in v if o < k.extent.start.offset < e]
                if len(v) != 1: continue
                first, test = head.decode(errors="replace").strip() + ";", v[0].spelling
            rest = u.src[e + 1:b].decode(errors="replace"); end = b
            if not rest.rstrip().endswith(("}", ";")):                          # (a statement's own `;` is not part of it)
                k = re.match(rb"\s*;", u.src[b:]);
                if not k: continue
                end = b + k.end(); rest = u.src[e + 1:end].decode(errors="replace")
            if c.kind == K.WHILE_STMT: new = f"while (true) {{\n{ind}    {first}\n{ind}    if (!({test})) {{ break; }}\n{ind}    {rest.strip()}\n{ind}}}"
            else: new = f"{{\n{ind}    {first}\n{ind}    {'switch' if c.kind == K.SWITCH_STMT else 'if'} ({test}){rest}\n{ind}}}"
            q = u.up(c)
            if q is not None and q.kind == K.COMPOUND_STMT and c.kind != K.WHILE_STMT:                    # no block around it is needed when nothing else has the names
                fn = q
                while u.up(fn) is not None and u.up(fn).kind != K.TRANSLATION_UNIT and fn.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.LAMBDA_EXPR): fn = u.up(fn)
                f0, f1 = fn.extent.start.offset, fn.extent.end.offset; outside = u.src[f0:a] + b" " + u.src[end:f1]
                held = [k for k, _ in _walk(c) if k.kind in (K.VAR_DECL, getattr(K, "BINDING_DECL", K.VAR_DECL)) and k.spelling and o < k.location.offset < (s if s >= 0 else e)]
                same = next((k for k in held if re.search(rb"\b" + k.spelling.encode() + rb"\b", outside)), None)
                if same is not None:
                    y = fresh(u.src, same.spelling); L = len(same.spelling)
                    at = {same.location.offset} | {k.location.offset for k, _ in _walk(c) if k.kind == K.DECL_REF_EXPR and k.referenced is not None and k.referenced.location.offset == same.location.offset}
                    if all(u.src[i:i + L] == same.spelling.encode() for i in at): hit = [(i, i + L, y) for i in sorted(at)]; break
                elif held: new = f"{first}\n{ind}{'switch' if c.kind == K.SWITCH_STMT else 'if'} ({test}){rest}"
            hit = [(a, end, new)]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "if_decls"): skip.add(a); continue
        n += 1
    return n


def unused_names(path, flags):
    n = 0
    while n < 100:
        u = Unit(path, flags); hit = None
        if u.errs: return n
        code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', b"", u.src, flags=re.S)
        for c, p in _walk(u.tu.cursor):
            if c.kind not in (K.TYPE_ALIAS_DECL, K.TYPEDEF_DECL) or not _mine(c, path) or p is None or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE, K.DECL_STMT, K.STRUCT_DECL, K.CLASS_DECL): continue
            if not re.match(r"(?:using|typedef)\b", u.text(c)) or any(k.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.ENUM_DECL) and k.is_definition() for k in _kids(c)) or "{" in u.text(c): continue
            if len(re.findall(rb"\b" + c.spelling.encode() + rb"\b", code)) != 1 or c.semantic_parent is not None and c.semantic_parent.spelling == "std": continue
            k = re.match(rb"[ \t]*;[ \t]*\n?", u.src[c.extent.end.offset:])
            if not k: continue
            a = c.extent.start.offset
            hit = [(a, c.extent.end.offset + k.end(), "")]; break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "unused_names"): return n
        n += 1
    return n


def cin_reads(path, flags):
    u = Unit(path, flags); edits = []; n = 0
    if u.errs or b"cin" not in u.src: return 0
    base = fresh(u.src, "in")
    for c, _ in _walk(u.tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling != "operator>>" or not _mine(c, path) or not u.is_stmt(c): continue
        xs, e = [], c
        while e.kind == K.CALL_EXPR and e.spelling == "operator>>" and len(list(e.get_arguments())) == 2 or e.kind == K.UNEXPOSED_EXPR and len(_kids(e)) == 1:
            if e.kind == K.UNEXPOSED_EXPR: e = _strip(_kids(e)[0]); continue
            a = list(e.get_arguments()); xs.append(_strip(a[1])); e = _strip(a[0])
        if re.sub(r"\s+", "", u.text(e)) not in ("std::cin", "cin") or not xs: continue
        xs.reverse()
        if not all(x.type.get_canonical().kind in READS and x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.ARRAY_SUBSCRIPT_EXPR, K.CALL_EXPR) and not re.search(r"\+\+|--|[^=!<>]=[^=]", u.text(x)) and (x.kind != K.CALL_EXPR or x.spelling == "operator[]") for x in xs): continue
        if all(re.match(r"topstack_in[\d_]*$", x.spelling) for x in xs): continue
        ind = _indent_at(u.src, c.extent.start.offset); out = []; C = u.text(e); n += 1
        for i, x in enumerate(xs):
            t = f"{base}{n}" + (f"_{i}" if len(xs) > 1 else ""); X = u.text(x)
            T = x.type.get_canonical().spelling; r = x.referenced
            own = x.kind == K.DECL_REF_EXPR and r is not None and r.kind in (K.VAR_DECL, K.PARM_DECL) and r.type.kind != TK.LVALUEREFERENCE and r.semantic_parent is not None and r.semantic_parent.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR)
            v = X if own else t + "_v"                                      # (a block of ordinary code: its variables are its own, and it may set a local variable)
            out.append(("" if own else f"{T} {v} = {X};\n{ind}") + f"{{\n{ind}    {T} {t} = {v};\n{ind}    {C} >> {t};\n{ind}    {v} = {t};\n{ind}}}" + ("" if own else f"\n{ind}{X} = {v};"))
        edits.append((*_whole(u, c), ("\n" + ind).join(out)))
    for c, p in _walk(u.tu.cursor):                                             # `int a = (std::cin >> x) ? 1 : 0;`, what a test of a read became
        if c.kind != K.DECL_STMT or not _mine(c, path) or not u.is_stmt(c): continue
        m = re.fullmatch(r"int (\w+) = \((std::cin|cin) >> (\w+)\) \? 1 : 0;", u.text(c).strip())
        x = next((k for k, _ in _walk(c) if k.kind == K.DECL_REF_EXPR and m and k.spelling == m[3]), None)
        if x is None or x.type.get_canonical().kind not in READS: continue
        n += 1; t = f"{base}{n}"; T = x.type.get_canonical().spelling; ind = _indent_at(u.src, c.extent.start.offset)
        edits.append((c.extent.start.offset, c.extent.end.offset, f"int {m[1]} = 0;\n{ind}{{\n{ind}    {T} {t} = {m[3]};\n{ind}    if ({m[2]} >> {t}) {{ {m[1]} = 1; }}\n{ind}    {m[3]} = {t};\n{ind}}}"))
    if not edits: return 0
    _apply(path, u.src, edits)
    return 0 if refused(path, u.src, flags, "cin_reads") else n


READS = {TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT, TK.FLOAT, TK.DOUBLE, TK.BOOL, TK.CHAR_S}


def bounds_split(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags); hit = None
        if u.errs or not re.search(rb"\b(?:max|min)\b", u.src): return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind not in (K.WHILE_STMT, K.FOR_STMT) or not _mine(c, path): continue
            for b, _ in _walk(c):
                if b.kind != K.BINARY_OPERATOR or u.op(b) not in ("<", "<=", ">", ">=") or b.extent.start.offset in skip: continue
                q = b                                                                    # in the loop's test, not in its body
                while q is not None and u.up(q) is not None and u.up(q).hash != c.hash: q = u.up(q)
                if q is None or q.kind == K.COMPOUND_STMT or q.kind.is_statement() or q.hash == _kids(c)[-1].hash: continue
                l, r = _kids(b); op = u.op(b)
                for me, x in ((r, l), (l, r)):
                    m = _strip(me)
                    while m.kind == K.UNEXPOSED_EXPR and len(_kids(m)) == 1: m = _strip(_kids(m)[0])
                    if m.kind != K.CALL_EXPR or m.spelling not in ("max", "min") or m.referenced is None or _mine(m.referenced, path) or len(list(m.get_arguments())) != 2: continue
                    a = [u.text(k).strip() for k in m.get_arguments()]; X = u.text(x).strip()
                    if any(k.type.get_canonical().kind in (TK.DOUBLE, TK.FLOAT, TK.LONGDOUBLE) for k in (m, x)) or not all(re.fullmatch(r"[\w.\s+\-*]*(?:\.size\(\))?[\w.\s+\-*]*(?:\.size\(\))?", t) and "++" not in t and "--" not in t for t in (*a, X)): continue
                    less = (op in ("<", "<=")) == (me is r)                              # x is below the bound
                    j = "||" if less == (m.spelling == "max") else "&&"
                    p = (lambda t: f"({X} {op} {t})") if me is r else (lambda t: f"({t} {op} {X})")
                    T = m.type.get_canonical(); T = T.get_pointee().get_canonical() if T.kind == TK.LVALUEREFERENCE else T; w = T.spelling.replace("const ", "")
                    y = [t if k.type.get_canonical().spelling.replace("const ", "").rstrip(" &") == w else f"static_cast<{w}>({t})" for t, k in zip(a, m.get_arguments())]
                    hit = [(b.extent.start.offset, b.extent.end.offset, f"({p(y[0])} {j} {p(y[1])})")]; at = b.extent.start.offset; break
                if hit: break
            if hit: break
        if not hit: return n
        _apply(path, u.src, hit)
        if refused(path, u.src, flags, "bounds_split"): skip.add(at); continue
        n += 1
    return n

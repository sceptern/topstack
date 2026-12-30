"""V85: code brought to a plainer layout before the other rules see it.

  one_per_line   each statement starts a line of its own: several of the older rules move whole lines
  vector_members a vector that a constructor's list makes (`Table(int n) : slots(n, -1) {}`) is filled at the start of its body: certified
                 constructors have loops, not other constructors. `vector<int> a, b;` in a class is two fields
  range_refs     `for (Item& i : items) i.qty += 1;` over structs is a loop over their places: `for (int k = 0; k < n; ++k) items[k].qty += 1;`
  accessors      a call of a function that only returns a reference to something (`double& at(int i, int j) { return d[i * c + j]; }`)
                 becomes what it refers to (`m.at(i, j) = x;` -> `m.d[(i) * m.c + (j)] = x;`): certified code has no reference results
"""
import re

import clang.cindex as cl
from certify_rewrites import _parse, _walk, _kids, _txt, _strip, _apply, _mine, _body, _indent_at, _semi_end

K, TK = cl.CursorKind, cl.TypeKind


def _from_macro(src, c):
    """What clang gives as the place of c is a macro's use."""
    a, b = c.extent.start.offset, c.extent.end.offset
    return a >= b or c.location.offset < a or c.location.offset > b


def early_braces(path, flags):
    """A body without braces gets them, so that what a rule adds beside a statement stays in the same body."""
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); starts, ends = [], []
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.IF_STMT, K.FOR_STMT, K.WHILE_STMT, K.CXX_FOR_RANGE_STMT) or not _mine(c, path) or _from_macro(src, c): continue
        ks = _kids(c); bodies = ks[1:] if c.kind == K.IF_STMT else ks[-1:]
        if c.kind == K.IF_STMT and (len(ks) > 3 or ks[0].kind in (K.DECL_STMT, K.VAR_DECL)): bodies = ks[2:] if ks[1].kind.is_expression() else ks[1:]
        for i, b in enumerate(bodies):
            if b.kind == K.COMPOUND_STMT or b.kind == K.IF_STMT and i == 1 or _from_macro(src, b): continue
            if b.kind == K.DECL_REF_EXPR and c.kind == K.IF_STMT: pass
            a, e = b.extent.start.offset, _semi_end(src, b.extent.end.offset)
            if src[e - 1:e] not in (b";", b"}"): continue
            starts.append((a, a, "{ ")); ends.append((e, e, " }"))
    if not starts: return 0
    out = src; ed = [(a, 1, t) for a, _, t in starts] + [(e, 0, t) for e, _, t in ends]
    for a, _, t in sorted(ed, reverse=True): out = out[:a] + t.encode() + out[a:]
    path.write_bytes(out)
    if _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(starts)


def one_per_line(path, flags):
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); cuts = {}
    def depth(c): return _indent_at(src, c.extent.start.offset)
    def visit(c, level):
        for k in _kids(c):
            if k.kind == K.LAMBDA_EXPR: continue
            if k.kind != K.COMPOUND_STMT: visit(k, level); continue
            a, b = k.extent.start.offset, k.extent.end.offset
            if src[a:a + 1] != b"{" or src[b - 1:b] != b"}": continue
            sts = _kids(k)
            line = src[src.rfind(b"\n", 0, a) + 1:a]
            lvl = level
            if sts and b"\n" in src[a:b] and src[src.rfind(b"\n", 0, sts[0].extent.start.offset) + 1:sts[0].extent.start.offset].strip() == b"":
                ind = depth(sts[0]); ind_ = None
            else: ind = lvl + "    "
            starts = [s.extent.start.offset for s in sts if s.extent.start.offset > a and not _from_macro(src, s)]
            close = depth(k) if b"\n" in src[a:b] and not starts else lvl
            if len(starts) >= 1 and b"\\\n" not in src[a:b]:
                for x in starts:
                    if src[src.rfind(b"\n", 0, x) + 1:x].strip(): cuts[x] = "\n" + ind
                last = src[src.rfind(b"\n", 0, b - 1) + 1:b - 1]
                if last.strip(): cuts[b - 1] = "\n" + lvl
            visit(k, ind)
    in_class = {}
    for c, _ in _walk(tu.cursor):                      # the members of a class
        if c.kind not in (K.CLASS_DECL, K.STRUCT_DECL, K.CLASS_TEMPLATE) or not c.is_definition() or not _mine(c, path): continue
        a, b = c.extent.start.offset, c.extent.end.offset; ks = [k for k in _kids(c) if k.extent.start.offset > c.location.offset and not _from_macro(src, k)]
        if src[b - 1:b] != b"}" or b"\\\n" in src[a:b] or not any(k.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.FUNCTION_TEMPLATE) for k in ks): continue
        lvl = in_class.get(c.lexical_parent.hash if c.lexical_parent else 0, depth(c)); ind = lvl + "    "; in_class[c.hash] = ind
        for x in sorted({k.extent.start.offset for k in ks}):
            if x > src.find(b"{", c.location.offset) > 0 and src[src.rfind(b"\n", 0, x) + 1:x].strip() and not src[:x].rstrip().endswith((b">", b"]]")): cuts[x] = "\n" + ind
        if src[src.rfind(b"\n", 0, b - 1) + 1:b - 1].strip(): cuts[b - 1] = "\n" + lvl
    for f, _ in _walk(tu.cursor):
        if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE) and f.is_definition() and _mine(f, path):
            visit(f, in_class.get(f.lexical_parent.hash if f.lexical_parent else 0, depth(f)))
    edits = []
    for x, t in cuts.items():
        y = x
        while src[y - 1:y] in (b" ", b"\t"): y -= 1
        edits.append((y, x, t))
    if edits: _apply(path, src, edits)
    return len(edits)


# ---------------------------------------------------------------- vector_members
def _vector(t):
    m = re.fullmatch(r"(?:const )?std::vector<(.*?)(?:, std::allocator<.*>)?\s*>", t.get_canonical().spelling)
    return m and m[1]


def vector_members(path, flags):
    from array_rewrites import fresh
    tu, errs = _parse(path, flags)
    if errs: return 0
    src = path.read_bytes(); edits = []
    for c, _ in _walk(tu.cursor):
        if c.kind not in (K.CLASS_DECL, K.STRUCT_DECL) or not c.is_definition() or not _mine(c, path): continue
        fields = {}
        for k in _kids(c):
            if k.kind == K.FIELD_DECL: fields.setdefault(k.extent.start.offset, []).append(k)
        for a, fs in fields.items():
            if len(fs) < 2 or any("*" in _txt(src, f) or "[" in _txt(src, f) or "&" in _txt(src, f) for f in fs): continue
            ty = src[a:fs[0].location.offset].decode().strip(); ind = _indent_at(src, a)
            edits.append((a, _semi_end(src, fs[-1].extent.end.offset), ("\n" + ind).join(f"{ty} {src[f.location.offset:f.extent.end.offset].decode()};" for f in fs)))
    if edits: _apply(path, src, edits); return len(edits) + vector_members(path, flags)
    for f, _ in _walk(tu.cursor):
        if f.kind != K.CONSTRUCTOR or not f.is_definition() or not _mine(f, path): continue
        b = _body(f)
        if b is None: continue
        head = f.location.offset; o = b.extent.start.offset; ks = _kids(f); inits = []
        for i, k in enumerate(ks[:-1]):
            if k.kind == K.MEMBER_REF and head < k.extent.start.offset < o and ks[i + 1].kind not in (K.MEMBER_REF, K.PARM_DECL):
                x = k.extent.start.offset + len(k.spelling); d = 0; y = x
                while y < o:                                          # to the end of its (...) or {...}
                    ch = src[y:y + 1]
                    if ch in b"({[": d += 1
                    elif ch in b")}]":
                        d -= 1
                        if d == 0: y += 1; break
                    y += 1
                inits.append((k, ks[i + 1], x, y))
        if not inits or b"\"" in src[head:o] or b"'" in src[head:o]: continue
        colon = src.rfind(b":", 0, inits[0][0].extent.start.offset); left, moved, bad = [], [], False
        if src[colon - 1:colon] == b":" or src[inits[-1][3]:o].strip(): continue
        for k, e, x, y in inits:
            T = _vector(k.referenced.type) if k.referenced is not None else None
            t = src[k.extent.start.offset:y].decode(); inner = src[x:y].decode().strip()
            if T is not None and re.match(r"std::vector<(?!std::vector)", T) and inner.startswith("(") and inner[1:-1].strip():      # V102: a matrix
                a = [x for x in _strip(e).get_arguments() if _txt(src, x)] if _strip(e).kind == K.CALL_EXPR else []; w = inner[1:-1].strip(); h = f"this->{k.spelling}" if any(q.spelling == k.spelling for q in f.get_arguments()) else k.spelling
                if len(a) == 2 and _vector(a[0].type) is None or len(a) == 1 and _vector(a[0].type) is not None: moved.append(f"{h}.assign({w});" if len(a) == 2 else f"{h} = {w};"); continue
            if T is None or T.startswith("std::vector<"): left.append(t); continue        # (rows have rules of their own)
            call = _strip(e); args = [a for a in call.get_arguments() if _txt(src, a)] if call.kind == K.CALL_EXPR else None
            el = {"int": "0", "bool": "false", "char": "'\\0'", "double": "0.0", "float": "0.0f", "long": "0L", "unsigned int": "0u", "unsigned long": "0ul", "unsigned char": "0"}.get(T)
            if el is None and T.endswith("*"): el = "nullptr"
            if el is None: el = T + "{}"
            if inner in ("()", "{}"): continue
            here = f"this->{k.spelling}" if any(q.spelling == k.spelling for q in f.get_arguments()) else k.spelling
            if call.kind == K.CALL_EXPR and call.referenced is not None and call.referenced.kind != K.CONSTRUCTOR:     # V100: `values(up_to(n, 1))` is what that function returns, not n ones
                if not re.fullmatch(r"\((.*)\)", inner, re.S): bad = True; break
                moved.append(f"{here} = {inner[1:-1].strip()};"); continue
            whole = inner[1:-1].strip()
            if inner.startswith("{") and (args is None or not args or _vector(args[0].type) is None or len(args) > 1) and whole:      # V102: `t{1, 2, 3}`, `t(v)`, `t(v.begin(), v.end())`: what `t = ..;` does in the body
                moved.append(f"{here} = {{{whole}}};"); continue
            if args is None or not inner.startswith(("(", "{")) or not 1 <= len(args) <= 2: bad = True; break
            if len(args) == 1 and _vector(args[0].type) is not None: moved.append(f"{here} = {whole};"); continue
            if not inner.startswith("("): bad = True; break
            if not re.fullmatch(r"(?:const )?(?:unsigned |signed )?(?:int|long|long long|short|char|unsigned|size_t)", _strip(args[0]).type.get_canonical().spelling):
                if len(args) == 2: moved.append(f"{here} = std::vector<{T}>({whole});"); continue
                bad = True; break
            v = _txt(src, args[1]) if len(args) == 2 else el; n = fresh(src, "n"); j = fresh(src, "k")
            moved += [f"int {n} = static_cast<int>({_txt(src, args[0])});", f"for (int {j} = 0; {j} < {n}; ++{j}) {{ {here}.push_back({v}); }}"]
        if bad or not moved: continue
        if any(re.search(rf"\b{re.escape(k.spelling)}\b", t.split('(', 1)[-1]) for k, e, x, y in inits if (_vector(k.referenced.type) or 'std::vector<').startswith('std::vector<') is False for t in left): continue      # one that reads the vector
        ind = _indent_at(src, f.extent.start.offset) + "    "
        at = colon
        while src[at - 1:at].isspace(): at -= 1
        edits = [(at, o, (" : " + ", ".join(left) if left else "") + " "), (o + 1, o + 1, "\n" + ind + ("\n" + ind).join(moved) + ("" if src[o + 1:].lstrip(b" \t").startswith((b"\n", b"}")) and not src[o + 1:].lstrip(b" \t").startswith(b"}") else "\n" + ind[4:]))]
        _apply(path, src, edits)
        if _parse(path, flags)[1]: path.write_bytes(src); return 0
        return 1 + vector_members(path, flags)
    return 0


# ---------------------------------------------------------------- accessors
PURE = {K.CXX_NULL_PTR_LITERAL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.INTEGER_LITERAL, K.CHARACTER_LITERAL, K.CXX_BOOL_LITERAL_EXPR, K.FLOATING_LITERAL, K.PAREN_EXPR, K.UNEXPOSED_EXPR,
        K.ARRAY_SUBSCRIPT_EXPR, K.CXX_THIS_EXPR, K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.TYPE_REF, K.NAMESPACE_REF, K.CXX_FUNCTIONAL_CAST_EXPR}


def _pure(c, src):
    """Reading c twice, or a little earlier, is the same as reading it once."""
    for x, _ in _walk(c):
        if x.kind in PURE: continue
        if x.kind == K.BINARY_OPERATOR and not re.search(r"(?<![=!<>])=(?!=)", _txt(src, x)): continue
        if x.kind == K.UNARY_OPERATOR and not re.search(r"\+\+|--", _txt(src, x)): continue
        if x.kind == K.CALL_EXPR and x.spelling in ("operator[]", "size", "empty") and x.referenced is not None and _library(x.referenced): continue
        return False
    return True


def _library(d):
    f = d.location.file
    return f is not None and ("/include/" in f.name or f.name.startswith("/usr"))


def _returned(fn, src):
    b = _body(fn)
    if b is None: return None
    ks = _kids(b)
    if len(ks) != 1 or ks[0].kind != K.RETURN_STMT or not _kids(ks[0]): return None
    return _kids(ks[0])[0]


def _written(fn, e, src, obj, args):
    """The text of e with the parameters and the object put in, or None."""
    base, end = e.extent.start.offset, e.extent.end.offset
    ps = {p.spelling: i for i, p in enumerate(fn.get_arguments())}; edits = []
    for x, _ in _walk(e):
        a, b = x.extent.start.offset, x.extent.end.offset
        if x.kind == K.DECL_REF_EXPR:
            d = x.referenced
            if d is not None and d.kind == K.PARM_DECL and d.spelling in ps: edits.append((a, b, args[ps[d.spelling]]))
            elif d is None or d.kind not in (K.ENUM_CONSTANT_DECL, K.CXX_METHOD, K.FUNCTION_DECL): return None
        elif x.kind == K.CXX_THIS_EXPR:
            t = src[a:a + 6]
            if t == b"this->": edits.append((a, a + 6, obj + "." if obj else "this->"))
            else: return None
        elif x.kind == K.MEMBER_REF_EXPR and not _kids(x) and obj: edits.append((a, a, obj + "."))
    out = src[base:end]
    for a, b, t in sorted(set(edits), reverse=True): out = out[:a - base] + t.encode() + out[b - base:]
    return out.decode()


def range_refs(path, flags):
    from array_rewrites import fresh
    done = 0; skip = set()
    while done < 200:
        tu, errs = _parse(path, flags); src = path.read_bytes(); edit = None
        if errs: return done
        for c, p in _walk(tu.cursor):
            if c.kind != K.CXX_FOR_RANGE_STMT or not _mine(c, path) or p is None or p.kind != K.COMPOUND_STMT or c.extent.start.offset in skip: continue
            ks = _kids(c); x = next((k for k in ks if k.kind == K.VAR_DECL), None); body = ks[-1]
            v = next((k for k in ks if k.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR)), None)
            if x is None or v is None or body.kind != K.COMPOUND_STMT: continue
            rows = v.type.get_canonical().kind == TK.CONSTANTARRAY and v.type.get_canonical().element_type.kind == TK.CONSTANTARRAY and re.search(r"&\s*\Z", src[x.extent.start.offset:x.location.offset].decode())
            if not rows and _vector(v.type) is None: continue
            if not re.fullmatch(r"(?:(?:\w+|this)(?:\.|->))*\w+", _txt(src, v)): continue
            ref = x.type.get_canonical().kind == TK.LVALUEREFERENCE; T = (x.type.get_canonical().get_pointee() if ref else x.type.get_canonical())
            if rows: pass
            elif T.kind != TK.RECORD or T.spelling.replace("const ", "").startswith("std::"): continue
            uses = []; ok = True; up = {y.hash: q for y, q in _walk(body)}
            for y, q in _walk(body):
                if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == x.hash:
                    if rows:
                        z = up.get(y.hash)
                        while z is not None and z.kind == K.UNEXPOSED_EXPR: z = up.get(z.hash)
                        if z is None or z.kind != K.ARRAY_SUBSCRIPT_EXPR: ok = False; break
                    elif q is None or q.kind != K.MEMBER_REF_EXPR or q.referenced is None or q.referenced.kind != K.FIELD_DECL: ok = False; break
                    elif not ref and q.type.get_canonical().kind == TK.RECORD and (up.get(q.hash) is None or up[q.hash].kind != K.UNEXPOSED_EXPR): ok = False; break      # V100: `e.name += "x"` changes the copy (a read converts to const first)
                    uses.append(y)
                if y.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and y.referenced is not None and v.referenced is not None and y.referenced.hash == v.referenced.hash: ok = False; break      # the vector itself
            if ok and not ref:                                # a copy: nothing may write to it, or to anything it could be a copy of
                ok = not any(y.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or y.kind == K.UNARY_OPERATOR and re.search(r"\+\+|--", _txt(src, y)) or y.kind == K.BINARY_OPERATOR and re.search(r"(?<![=!<>])=(?!=)", _txt(src, y))
                             and re.match(rf"{re.escape(x.spelling)}\.", _txt(src, y)) for y, _ in _walk(body))
            if not ok: skip.add(c.extent.start.offset); continue
            k, n = fresh(src, "e"), fresh(src, "n"); vt = _txt(src, v); ind = _indent_at(src, c.extent.start.offset)
            edit = [(c.extent.start.offset, body.extent.start.offset, f"int {n} = {v.type.get_canonical().element_count if rows else f'static_cast<int>({vt}.size())'};\n{ind}for (int {k} = 0; {k} < {n}; ++{k}) ")]
            edit += [(y.extent.start.offset, y.extent.end.offset, f"{vt}[{k}]") for y in uses]
            break
        if edit is None: return done
        _apply(path, src, edit)
        if _parse(path, flags)[1]: path.write_bytes(src); return done
        done += 1
    return done


def named_places(path, flags):
    """`Entry* e = b[key % b.size()].p;`: the place is worked out into a variable first, which is how certified code reads a pointer from a buffer."""
    from array_rewrites import fresh
    tu, errs = _parse(path, flags); src = path.read_bytes()
    if errs: return 0
    for c, p in _walk(tu.cursor):
        if c.kind != K.DECL_STMT and not (c.kind == K.BINARY_OPERATOR and p is not None and p.kind == K.COMPOUND_STMT) or not _mine(c, path): continue
        if p is None or p.kind != K.COMPOUND_STMT: continue
        for y, _ in _walk(c):
            if y.kind != K.CALL_EXPR or y.spelling != "operator[]" or "GrowBuf<topstack_" not in (a := list(y.get_arguments()))[0].type.get_canonical().spelling or len(a) != 2: continue
            i = a[1]; t = _txt(src, i)
            if re.fullmatch(r"\w+|\w+ [-+] \d+", t) or not _pure(i, src): continue
            k = fresh(src, "i"); ty = _strip(i).type.get_canonical().spelling.replace("const ", "")
            s0 = c.extent.start.offset
            _apply(path, src, [(s0, s0, f"{ty} {k} = {t};\n{_indent_at(src, s0)}"), (i.extent.start.offset, i.extent.end.offset, k)])
            if _parse(path, flags)[1]: path.write_bytes(src); return 0
            return 1 + named_places(path, flags)
    return 0


def accessors(path, flags):
    n = _accessors(path, flags)
    return n + _unused(path, flags) if n else 0


def _unused(path, flags):
    """An accessor that nothing calls any more goes: next to its const twin it would be a second method of the same parameters."""
    tu, errs = _parse(path, flags); src = path.read_bytes(); edits = []
    if errs: return 0
    used = {c.referenced.canonical.hash for c, _ in _walk(tu.cursor) if c.kind in (K.CALL_EXPR, K.MEMBER_REF_EXPR, K.DECL_REF_EXPR) and c.referenced is not None}
    for f, _ in _walk(tu.cursor):
        if f.kind != K.CXX_METHOD or not f.is_definition() or not _mine(f, path) or f.result_type.get_canonical().kind != TK.LVALUEREFERENCE or f.canonical.hash in used: continue
        if f.is_virtual_method() or f.semantic_parent.hash != f.lexical_parent.hash or f.semantic_parent.kind == K.CLASS_TEMPLATE or _returned(f, src) is None: continue
        edits.append((f.extent.start.offset, f.extent.end.offset, ""))
    if edits: _apply(path, src, edits)
    if edits and _parse(path, flags)[1]: path.write_bytes(src); return 0
    return len(edits)


def _asks(f, src):
    """V102: `bool empty() const { return v.empty(); }`: a number or an answer about a container of the class. Written where it is asked,
    so that what the answer means is known there: `while (!s.empty()) s.pop();`."""
    if f.is_virtual_method() or f.is_static_method() or f.semantic_parent.kind == K.CLASS_TEMPLATE or f.result_type.get_canonical().kind not in (TK.BOOL, TK.INT, TK.UINT, TK.LONG, TK.ULONG) or f.spelling.startswith("operator"): return False
    e = _returned(f, src)
    if e is None or len(_txt(src, e)) > 60 or not _pure(e, src): return False
    if f.result_type.get_canonical().kind == TK.BOOL and re.fullmatch(r"!\s*(?:this->)?\w+|(?:this->)?\w+\s*[!=]=\s*(?:nullptr|NULL)|(?:nullptr|NULL)\s*[!=]=\s*(?:this->)?\w+", _txt(src, e).strip()): return any(x.type.get_canonical().kind == TK.POINTER for x, _ in _walk(e) if x.kind == K.MEMBER_REF_EXPR)
    return any(x.kind == K.CALL_EXPR and x.spelling in ("size", "empty") for x, _ in _walk(e)) and not any(x.kind == K.CALL_EXPR and x.spelling == "operator[]" for x, _ in _walk(e)) \
        and _strip(e).type.get_canonical().kind == f.result_type.get_canonical().kind or f.result_type.get_canonical().kind == TK.INT and re.fullmatch(r"(?:static_cast<int>\(|\(int\)\s*)?\w+\.size\(\)\)?", _txt(src, e)) is not None


def _accessors(path, flags):
    done = 0
    while done < 300:
        tu, errs = _parse(path, flags); src = path.read_bytes()
        if errs: return done
        defs = {}
        for f, _ in _walk(tu.cursor):
            if f.kind in (K.CXX_METHOD, K.FUNCTION_DECL) and f.is_definition() and _mine(f, path) and f.result_type.get_canonical().kind == TK.LVALUEREFERENCE:
                e = _returned(f, src)
                if e is not None and _pure(e, src): defs[f.canonical.hash] = (f, e)
            elif f.kind == K.CXX_METHOD and f.is_definition() and _mine(f, path) and _asks(f, src): defs[f.canonical.hash] = (f, _returned(f, src))
        if not defs: return done
        spans = [(f.extent.start.offset, f.extent.end.offset, f.semantic_parent) for f, _ in _walk(tu.cursor)
                 if f.kind in (K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and f.is_definition() and _mine(f, path)]
        edit = None
        for c, _ in _walk(tu.cursor):
            if c.kind != K.CALL_EXPR or not _mine(c, path) or c.referenced is None or c.referenced.canonical.hash not in defs: continue
            f, e = defs[c.referenced.canonical.hash]; args = list(c.get_arguments()); obj = ""
            if f.kind == K.CXX_METHOD and f.is_static_method(): continue
            if f.kind == K.CXX_METHOD:
                if f.spelling.startswith("operator"):
                    if not args: continue
                    o, args = args[0], args[1:]
                    if not _pure(o, src): continue
                    obj = _txt(src, _strip(o))
                    if obj == "*this": obj = ""
                    elif obj.startswith("*"): obj = f"({obj})"
                else:
                    ks = _kids(c)
                    if not ks or ks[0].kind != K.MEMBER_REF_EXPR: continue
                    b = _kids(ks[0])
                    if b and _strip(b[0]).kind != K.CXX_THIS_EXPR:
                        if not _pure(b[0], src): continue
                        obj = _txt(src, b[0])
                        if b[0].type.get_canonical().kind == TK.POINTER: obj = f"(*{obj})"
            ps = list(f.get_arguments())
            if len(ps) != len(args) or not all(_pure(a, src) for a in args): continue
            texts = []
            for p, a in zip(ps, args):
                t, want, have = _txt(src, a), p.type.get_canonical(), _strip(a).type.get_canonical()
                plain = re.fullmatch(r"\w+", t)
                w, h = want.spelling.replace("const ", "").rstrip(" &"), have.spelling.replace("const ", "")
                texts.append(f"static_cast<{w}>({t})" if w != h else t if plain else f"({t})")
            t = _written(f, e, src, obj, texts)
            if t is None: continue
            a, b = c.extent.start.offset, c.extent.end.offset
            edit = [(a, b, t if re.fullmatch(r"[\w.]+(\[[^\[\]]*\])?", t) or _strip(e).kind not in (K.UNARY_OPERATOR, K.BINARY_OPERATOR, K.CONDITIONAL_OPERATOR) else f"({t})")]
            cls = f.semantic_parent if f.kind == K.CXX_METHOD else None
            if cls is not None and not any(s <= a < z and p.canonical == cls.canonical for s, z, p in spans):
                specs = [k for k in _kids(cls) if k.kind == K.CXX_ACCESS_SPEC_DECL]
                o = src.find(b"{", cls.location.offset)
                if src[cls.extent.start.offset:].startswith(b"class") and not src[o + 1:].lstrip().startswith(b"public:"): edit.append((o + 1, o + 1, " public:"))
                for k in specs:
                    if not src[k.extent.start.offset:].startswith(b"public"): edit.append((k.extent.start.offset, k.extent.end.offset, "public:"))
            break
        if edit is None: return done
        _apply(path, src, edit)
        if _parse(path, flags)[1]: path.write_bytes(src); return done
        done += 1
    return done

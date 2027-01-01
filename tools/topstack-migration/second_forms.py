"""V78: a second form for a function the verifier refused, chosen by the reason it gave, tried once and kept only if fewer places are refused.

The passes before the first verification use the form that suits most programs. What suits one function can be wrong for another (a call given a
statement of its own takes a loop's test apart, a constant that ordinary code names may not become certified), so these wait until a refusal asks for them."""
import os, re

FORMS = []


def form(pattern, said):
    def add(f): FORMS.append((pattern, said, f)); return f
    return add


@form(r"is not a variable of the TopStack code", "enumerators became constants: certified code names them")
def enumerators(out, flags, names):
    import c_rewrites, old_c
    decl = " ".join(re.findall(r"\benum\b[^{};]*\{([^}]*)\}", out.read_text(errors="replace")))
    if not any(re.search(rf"\b{re.escape(n)}\b", decl) for n in names): return 0
    had = list(old_c.brought); old_c.brought.append(str(out))
    try: return c_rewrites.enum_ints(out, flags)
    finally: old_c.brought[:] = had


@form(r"expression CALL_EXPR|cannot be called inside an expression|a conditional of type <dependent|a form could not be rewritten", "calls got statements of their own")
def calls(out, flags, names):
    import array_rewrites as ar
    ar.EVERY_FILE[0] = True
    try: return ar.write_instances(out, flags) + ar.open_conditions(out, flags) + ar.hoist_calls(out, flags)
    finally: ar.EVERY_FILE[0] = False


@form(r"has the name of a global or topstack library function|BuiltinAttr is not in the subset", "a function with a library name was renamed")
def library_names(out, flags, names, text=""):
    import clang.cindex as cl
    from certify_rewrites import _parse, _walk, _mine, _apply
    tu, errs = _parse(out, flags); src = out.read_bytes(); edits = []
    bad = set(re.findall(r"(\w+)\(\) has the name of a global", text)) | set(re.findall(r"(\w+): BuiltinAttr", text))
    if errs or not bad: return 0
    for c, _ in _walk(tu.cursor):
        d = c if c.kind == cl.CursorKind.FUNCTION_DECL else c.referenced if c.kind == cl.CursorKind.DECL_REF_EXPR else None
        if d is None or d.kind != cl.CursorKind.FUNCTION_DECL or d.spelling not in bad or not _mine(c, out) or not _mine(d, out): continue
        a = c.location.offset
        if src[a:a + len(d.spelling)] == d.spelling.encode(): edits.append((a, a + len(d.spelling), "my_" + d.spelling))
    _apply(out, src, sorted(set(edits)))
    return len(edits)


@form(r"heap_new without an open Scope", "what a constructor allocates moved to a function called right after it")
def constructor_nodes(out, flags, names):
    import objects
    return objects.constructor_nodes(out, flags)


@form(r"calls itself with a different variable for its reference|call(?: of `\w+` to itself|s? .*to `\w+`) do(?:es)? not check|calls itself while `\w+` \(a Scope, Scratch, GrowBuf", "a recursive function got its buffers from outside, and keeps what it needs on a stack while it calls itself")
def recursive_buffers(out, flags, names):
    import recursion
    return recursion.recursive_buffers(out, flags)


@form(r"calls itself, so a pointer made here .* a local object", "a struct that a recursive function keeps while it calls itself became a variable for each field")
def split_locals(out, flags, names):
    import recursion
    return recursion.split_locals(out, flags)


@form(r"a recursive function takes values, pointers, references and GrowBuf references only, and `\w+` is an object", "the struct that a recursive function shares with its callers lives on the heap and goes by pointer")
def object_pointers(out, flags, names, text=""):
    import recursion
    return recursion.object_pointers(out, flags, set(re.findall(r"GrowBuf references only, and `(\w+)` is an object", text)))


@form(r"is not confined: names certified \w+", "a constant that ordinary code names is written as its number there")
def named_constants(out, flags, names, text=""):
    """`std::uniform_int_distribution<int> dice{1, most};` with a `constexpr int most = 6;` of the file: 6."""
    import array_rewrites as ar
    from last_forms import NUMBERS
    want = set(re.findall(r"names certified (\w+)", text)); u = ar.Unit(out, flags); edits = []
    for v in u.tu.cursor.get_children() if not u.errs else ():
        t = v.type.get_canonical()
        if v.kind != ar.K.VAR_DECL or not ar._mine(v, out) or v.spelling not in want or not t.is_const_qualified() or t.kind not in NUMBERS: continue
        m = re.search(r"[={(]\s*(-?\d+(?:\.\d+)?)\s*[)}]?\s*$", u.text(v)); T = t.spelling.replace("const ", "")
        if not m or ("." in m[1]) != (T in ("double", "float")): continue
        for x, _ in ar._walk(u.tu.cursor):
            if x.kind == ar.K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash and u.text(x) == v.spelling: edits.append((x.extent.start.offset, x.extent.end.offset, m[1] if T in ("int", "double") else f"static_cast<{T}>({m[1]})"))
    if not edits: return 0
    ar._apply(out, u.src, edits)
    return 0 if ar.refused(out, u.src, flags, "named_constants") else len(edits)


@form(r"CXXDestructorDecl|destructor|: ~", "a destructor with nothing left to do went")
def idle_destructors(out, flags, names):
    import objects
    return objects.idle_destructors(out, flags)


@form(r"` cannot be called inside an expression|` does not return bool", "the calls the verifier named got variables of their own")
def named_calls(out, flags, names, text=""):
    from array_rewrites import Unit, fresh, _strip, _kids, _walk, _apply, _indent_at, _mine, K
    want = set(re.findall(r"`(\w+)` (?:cannot be called inside|does not return bool)", text)); n = 0
    while want and n < 200:
        u = Unit(out, flags); hit = None
        if u.errs: return n
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling not in want or not _mine(c, out) or c.referenced is None or c.referenced.canonical.hash not in u.defs: continue
            p = u.up(c); st = u.stmt(c)
            if p is None or st is None or p.kind in (K.COMPOUND_STMT, K.VAR_DECL) or p.kind == K.BINARY_OPERATOR and u.op(p) == "=" and u.is_stmt(p) and _strip(_kids(p)[0]).kind == K.DECL_REF_EXPR and _kids(p)[1].extent.start.offset == c.extent.start.offset or u.maybe(c, st): continue
            if any(y.kind == K.CALL_EXPR and y.spelling in want and y.extent.start.offset != c.extent.start.offset for y, _ in _walk(c)): continue
            t = fresh(u.src, "v"); a = st.extent.start.offset
            hit = [(a, a, f"{c.type.spelling.replace('(anonymous namespace)::', '')} {t} = {u.text(c)};\n{_indent_at(u.src, a)}"), (c.extent.start.offset, c.extent.end.offset, t)]; break
        if hit is None: return n
        was = u.src; _apply(out, u.src, hit)
        if Unit(out, flags).errs: out.write_bytes(was); return n
        n += 1
    return n


@form(r"C\+\+ does this at type unsigned (?:long )*(?:long|int) and converts", "comparisons with an unsigned number say the conversion")
def size_casts(out, flags, names, text=""):
    """`v.size() >= k` with an int k is `v.size() >= static_cast<std::size_t>(k)`: the number C++ compares, written out."""
    import array_rewrites as ar
    want = {(re.sub(r"\s+", "", m[1]), m[3]): m[2] for m in re.finditer(r"`([^`]*)`: C\+\+ does this at type (unsigned (?:long )*(?:long|int)) and converts `([^`]*)`", text)}
    u = ar.Unit(out, flags); edits = []
    if u.errs or not want: return 0
    for c, _ in ar._walk(u.tu.cursor):
        if c.kind != ar.K.BINARY_OPERATOR or not ar._mine(c, out): continue
        t = re.sub(r"\s+", "", u.text(c))
        for k in ar._kids(c):
            T = want.get((t, u.text(k).strip()))
            if T: a, b = k.extent.start.offset, k.extent.end.offset; edits += [(a, a, f"static_cast<{'std::size_t' if 'long' in T else 'unsigned'}>("), (b, b, ")")]
    if edits: ar._apply(out, u.src, edits)
    return len(edits) // 2


def attempt(out, flags, problems, tried, verify):
    from topstack_heap_convert import parse
    text = "\n".join(p[3] for p in problems)
    for pat, said, f in FORMS:
        if f in tried or not re.search(pat, text): continue
        tried.add(f); was = out.read_bytes()
        names = set(re.findall(r"`?\b(\w+)`? is not a variable of the TopStack code", text))
        try: k = f(out, flags, names, text) if f in (library_names, named_calls, size_casts, object_pointers, named_constants) else f(out, flags, names)
        except (IndexError, AttributeError, ValueError, StopIteration): k = 0
        if k and out.read_bytes() != was and not parse(out, flags)[1]:
            import certify_rewrites
            certify_rewrites.apply_all(out, flags)                       # what the new text gives the other rules to do
            # the braces the second round of passes put around what the first one wrote
            t = out.read_bytes(); out.write_bytes(re.sub(rb"(if \(![^;\n]*\)) \{\s*std::abort\(\);(?:\s*return;)?\s*\}", rb"\1 std::abort();", t))
            if parse(out, flags)[1]: out.write_bytes(t)
            now, ok = verify()
            if os.environ.get("TOPSTACK_SHOW_TRIES"): print(f"  tried `{f.__name__}`: {len(problems)} -> {len(now)}", *(p[3][:150] for p in now[:3]), sep="\n      "); print(out.read_text()) if os.environ["TOPSTACK_SHOW_TRIES"] == "2" else None
            seen = {(p[1], p[3]) for p in problems}
            hard = lambda ps: sum(p[2] != "NOT_PROVED" for p in ps)              # (a line that only wants a test is nearer than one that is not read)
            if (now or ok) and (hard(now) < hard(problems) or hard(now) == hard(problems) and len(now) < len(problems) or len(now) == len(problems) and any((p[1], p[3]) not in seen for p in now) and not any(re.search(pat, p[3]) for p in now)): return said
        out.write_bytes(was)
    return None

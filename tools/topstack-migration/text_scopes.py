"""V104: a Scope for the texts that a function or a loop makes for itself. topstack-scopes does not know topstack::Str, so without this every
text a program makes stays until main ends (a loop that writes ten million numbers as texts took over 5 GB).

    bool is_happy(int n) { topstack::Str t; t.append_int(n); ..; return n == 1; }     { topstack::Scope topstack_texts; topstack::Str t; ..; return n == 1; }

A block gets one only when no text it makes can be named after it: it returns numbers only (or structs of numbers); every text, buffer of texts or struct
with a text that was there before the block is only read in it, by the block and by what it calls (`s += c` on an empty text makes a new one, so that is a
change too); no pointer into a text is taken; and nothing in it makes objects that belong to a Scope (heap_new, make). A block from which the function calls
itself gets none either: every activation would keep its own open, and the verifier refuses that. Its texts then belong to a block of the caller. What the rule cannot follow counts
as a reason against. A mistake here would stop the program with a message (Str checks each use), never give wrong output."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _mine, _strip
from array_rewrites import Unit, refused

TK = cl.TypeKind
CONST = ("size", "length", "empty", "find", "alive", "write", "substr", "copy", "contains", "count", "compare", "starts_with", "ends_with", "view", "capacity", "pieces", "flat")
MAKES = re.compile(r"\b(?:heap_new|heap_delete|make|make_array|Escape|Scratch|SlotPool|parallel_for|parallel_sum|update_all|thread|async|new|setjmp|goto)\b")
LOOPS = (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT)


class Texts:
    def __init__(self, u):
        self.u, self.memo, self.fine, self.left, self.to = u, {}, {}, {}, {}

    def holds(self, t, depth=0):
        """A value of this type names a text, or something this rule cannot see into that might."""
        t = t.get_canonical()
        while t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE, TK.POINTER): t = t.get_pointee().get_canonical()
        if t.kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY): return self.holds(t.element_type, depth)
        s = t.spelling.replace("const ", "")
        if "topstack::Str" in s: return True
        if t.kind != TK.RECORD: return t.kind in (TK.INVALID, TK.UNEXPOSED, TK.DEPENDENT) or "std::function" in s
        if s not in self.memo:
            self.memo[s] = False
            d = t.get_declaration()
            args = [t.get_template_argument_type(i) for i in range(max(0, t.get_num_template_arguments()))]
            own = [f.type for f in t.get_fields()] if _mine(d, self.u.path) else []
            bases = [b.type for b in d.get_children() if b.kind == K.CXX_BASE_SPECIFIER] if _mine(d, self.u.path) else []
            self.memo[s] = depth > 8 or any(self.holds(x, depth + 1) for x in (*args, *own, *bases) if x.kind != TK.INVALID)
        return self.memo[s]

    def points(self, t, depth=0):
        """A pointer or a reference to something with a text is in this value."""
        t = t.get_canonical()
        while t.kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY): t = t.element_type.get_canonical()
        if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE, TK.POINTER): return self.holds(t)
        if t.kind != TK.RECORD: return False
        d = t.get_declaration()
        inner = [t.get_template_argument_type(i) for i in range(max(0, t.get_num_template_arguments()))]
        if _mine(d, self.u.path): inner += [f.type for f in t.get_fields()] + [b.type for b in d.get_children() if b.kind == K.CXX_BASE_SPECIFIER]
        return depth > 8 or any(self.points(x, depth + 1) for x in inner if x.kind != TK.INVALID)

    def plain(self, t, depth=0):
        """Numbers only: nothing that a Scope could take away is reached through a value of this type."""
        t = t.get_canonical()
        if t.kind in (TK.VOID, TK.BOOL, TK.ENUM) or TK.CHAR_U.value <= t.kind.value <= TK.LONGDOUBLE.value: return True
        if t.kind == TK.CONSTANTARRAY: return self.plain(t.element_type, depth + 1)
        d = t.get_declaration()
        if t.kind != TK.RECORD or depth > 5: return False
        if t.spelling.startswith("topstack::GrowBuf<"): return self.plain(t.get_template_argument_type(0), depth + 1)
        return _mine(d, self.u.path) and all(self.plain(f.type, depth + 1) for f in t.get_fields()) and not any(b.kind == K.CXX_BASE_SPECIFIER for b in d.get_children())

    def reads(self, x):
        """This use of a variable, field or `this` that is, or holds, a text from before the block only reads it."""
        u, c, p = self.u, x, self.u.up(x)
        inside = lambda a: a.extent.start.offset <= x.extent.start.offset and x.extent.end.offset <= a.extent.end.offset
        while p is not None:
            if not self.holds(c.type) and c.type.kind != TK.INVALID and not (c.kind == K.MEMBER_REF_EXPR and c.referenced is not None and c.referenced.kind == K.CXX_METHOD):
                return c.type.get_canonical().kind != TK.POINTER                      # a number in it
            r = p.referenced if p.kind in (K.MEMBER_REF_EXPR, K.CALL_EXPR) else None
            if p.kind == K.MEMBER_REF_EXPR:
                if r is not None and r.kind == K.CXX_METHOD:
                    q = u.up(p)
                    if r.spelling == "view":                                          # only to print or compare it
                        q = u.up(q) if q is not None else None
                        return q is not None and q.kind == K.CALL_EXPR and re.fullmatch(r"operator(?:<<|==|!=|<|>|<=|>=|\+=)", q.spelling or "") is not None
                    if not _mine(r, u.path): return r.spelling in CONST
                    return r.is_const_method()
                c, p = p, u.up(p); continue
            if p.kind == K.ARRAY_SUBSCRIPT_EXPR: c, p = p, u.up(p); continue
            if p.kind == K.CALL_EXPR:
                if r is None: return False
                a = list(p.get_arguments()); i = next((i for i, z in enumerate(a) if inside(z)), None)
                if p.spelling == "operator[]" and r.kind == K.CXX_METHOD:
                    if i != 0: return True
                    if not re.match(r"(?:const )?(?:topstack::(?:Str|GrowBuf<)|std::array<)", a[0].type.get_canonical().spelling): return False
                    c, p = p, u.up(p); continue
                if r.kind == K.CONSTRUCTOR and i is not None:                         # `Str t = s;`: another name, or a struct with one
                    c, p = p, u.up(p)
                    if p is None: return False
                    if p.kind == K.VAR_DECL: return True
                    continue
                ps = list(r.get_arguments()); j = i
                if j is None: return False
                if r.kind == K.CXX_METHOD and p.spelling.startswith("operator"):
                    if i == 0: return False                                           # `s = ..`, `s += ..`
                    j = i - 1
                if j >= len(ps): return False
                t = ps[j].type.get_canonical()
                if t.kind == TK.POINTER or t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) and not t.get_pointee().is_const_qualified(): return False
                if t.kind == TK.LVALUEREFERENCE and self.holds(r.result_type) and r.result_type.get_canonical().kind in (TK.LVALUEREFERENCE, TK.POINTER): return False
                return True
            if p.kind == K.VAR_DECL:
                t = p.type.get_canonical()
                return t.kind not in (TK.POINTER, TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) or t.kind == TK.LVALUEREFERENCE and t.get_pointee().is_const_qualified()
            if p.kind == K.DECL_STMT or p.kind in (K.CXX_STATIC_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.INIT_LIST_EXPR): c, p = p, u.up(p); continue
            return p.kind == K.COMPOUND_STMT
        return False

    def closed(self, b, params=(), this=False):
        """No text made in the block b, or by what it calls, is named after it. `params`, `this`: what else the block may change."""
        u, mine = self.u, {p.canonical.hash for p in params}
        lo, hi = b.extent.start.offset, b.extent.end.offset
        if MAKES.search(re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', "", u.text(b), flags=re.S)): return False
        for c, p in _walk(b):
            if c.kind in (K.CXX_THROW_EXPR, K.LAMBDA_EXPR, K.GOTO_STMT, K.LABEL_STMT, K.CXX_NEW_EXPR): return False
            if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.kind in (K.VAR_DECL, K.PARM_DECL):
                d = c.referenced
                own = d.canonical.hash in mine or lo <= d.extent.start.offset < hi and _mine(d, u.path) and d.storage_class != cl.StorageClass.STATIC
                if own and d.canonical.hash not in mine and self.points(d.type) and not (d.type.get_canonical().kind == TK.LVALUEREFERENCE and d.type.get_canonical().get_pointee().is_const_qualified()): own = False
                if not own and self.holds(d.type) and not self.reads(c): return False
            if c.kind == K.CXX_THIS_EXPR and not this and not self.reads(c) and self.holds(c.type): return False
            if c.kind == K.MEMBER_REF_EXPR and not _kids(c) and not this:                                 # a field, without `this->`
                if c.referenced is None: return False
                if c.referenced.kind == K.CXX_METHOD:
                    if not c.referenced.is_const_method(): return False
                elif self.holds(c.type) and not self.reads(c): return False
            if c.kind == K.CALL_EXPR and not self.known(c): return False
        return True

    def known(self, c):
        """What this call does with texts is known: a library function, or one of the file's that keeps none."""
        r = c.referenced
        if r is None: return False
        if r.kind == K.CONSTRUCTOR and not _mine(r, self.u.path): return True
        if r.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL): return False           # through a pointer, a std::function or a lambda
        if not _mine(r, self.u.path): return not re.search(r"\b(?:for_each|function|invoke|apply|bind)\b", r.spelling or "")
        if r.kind == K.CXX_METHOD and r.is_virtual_method(): return False
        f = self.u.defs.get(r.canonical.hash)
        return self.keeps_none(f) if f is not None else r.is_default_method() if r.kind in (K.CXX_METHOD, K.CONSTRUCTOR) else False

    def called(self, b): return {c.referenced.canonical.hash for c, _ in _walk(b) if c.kind == K.CALL_EXPR and c.referenced is not None} & self.u.defs.keys()

    def back(self, f, b):
        """b leads to a call of f, the function it is in."""
        todo, seen, h = list(self.called(b)), set(), f.canonical.hash
        while todo:
            g = todo.pop()
            if g == h: return True
            if g in seen: continue
            seen.add(g)
            if g not in self.to: self.to[g] = self.called(self.u.defs[g])
            todo += self.to[g]
        return False

    def body(self, f): return next((k for k in _kids(f) if k.kind == K.COMPOUND_STMT), None)

    def scoped(self, b): return any(v.type.get_canonical().spelling.startswith("topstack::BasicScope<") for s in _kids(b) if s.kind == K.DECL_STMT for v in _kids(s) if v.kind == K.VAR_DECL)

    def keeps_none(self, f):
        """f stores no text anywhere but in what it is given and what it returns."""
        h = f.canonical.hash
        if h not in self.fine:
            self.fine[h] = True                      # (a recursive call: decided by the rest)
            b = self.body(f)
            self.fine[h] = b is not None and self.closed_in(f, b)
        return self.fine[h]

    def closed_in(self, f, b):
        return self.closed(b, list(f.get_arguments()), this=True)           # (what f is given is its caller's to judge, `this` included)

    def makes(self, b):
        """The block leaves texts that it made, or that something it calls left."""
        for c, _ in _walk(b):
            if c.kind == K.VAR_DECL and c.type.get_canonical().spelling == "topstack::Str" and not any(k.kind.is_expression() and self.names(k) for k in _kids(c)): return True
            if c.kind == K.CALL_EXPR and c.referenced is not None:
                if c.type.get_canonical().spelling == "topstack::Str" and not self.names(c): return True
                f = self.u.defs.get(c.referenced.canonical.hash)
                if f is not None and self.leaves(f): return True
        return False

    def names(self, c):
        """The expression gives another name for a text that exists."""
        c = _strip(c)
        while c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.kind == K.CONSTRUCTOR and len(_kids(c)) == 1 and _kids(c)[0].type.get_canonical().spelling.replace("const ", "") == "topstack::Str": c = _strip(_kids(c)[0])
        return c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.ARRAY_SUBSCRIPT_EXPR) or c.kind == K.CALL_EXPR and c.spelling == "operator[]"

    def leaves(self, f):
        h = f.canonical.hash
        if h not in self.left:
            self.left[h] = False
            b = self.body(f)
            self.left[h] = b is not None and not self.scoped(b) and not self.gets(f) and self.makes(b)
        return self.left[h]

    def returns_plain(self, f, b):
        """What leaves b by return is numbers (b is in f)."""
        return self.plain(f.result_type) or b.hash != self.body(f).hash and not any(c.kind == K.RETURN_STMT for c, _ in _walk(b))

    def gets(self, f):
        """f gets a Scope at its start."""
        b = self.body(f)
        if b is None or f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling == "main" or self.scoped(b) or not self.returns_plain(f, b): return False
        ps = [p for p in f.get_arguments() if p.type.get_canonical().kind not in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE, TK.POINTER) and not self.points(p.type)]
        return self.makes(b) and not self.back(f, b) and self.closed(b, ps)


def _once(u):
    """The functions that run once: main, and those called only from such ones and not in a loop."""
    calls = {}
    for f in u.fns:
        for c, _ in _walk(f):
            if c.kind == K.CALL_EXPR and c.referenced is not None and c.referenced.canonical.hash in u.defs:
                p = u.up(c)
                while p is not None and p.kind not in LOOPS and p.canonical.hash != f.canonical.hash: p = u.up(p)
                calls.setdefault(c.referenced.canonical.hash, []).append(None if p is not None and p.kind in LOOPS else f.canonical.hash)
    once = {f.canonical.hash for f in u.fns if f.spelling == "main"}
    while True:
        more = {h for h, by in calls.items() if h not in once and all(b in once for b in by)}
        if not more: return once
        once |= more


def text_scopes(path, flags):
    src = path.read_bytes()
    if b"topstack::Str" not in src or b"topstack_texts" in src: return 0
    u = Unit(path, flags)
    if u.errs: return 0
    t, edits, once = Texts(u), [], _once(u)

    def put(b):
        at = b.extent.start.offset + 1; line = src[:at].rfind(b"\n") + 1
        ind = re.match(rb"[ \t]*", src[line:])[0].decode()
        edits.append((at, at, f"\n{ind}    topstack::Scope topstack_texts;"))

    def loops(f, b):
        for c in _kids(b):
            if c.kind in LOOPS:
                k = next((x for x in reversed(_kids(c)) if x.kind == K.COMPOUND_STMT), None) if c.kind != K.DO_STMT else _kids(c)[0]
                if k is not None and k.kind == K.COMPOUND_STMT and not t.scoped(k) and t.returns_plain(f, k) and t.makes(k) and not t.back(f, k) and t.closed(k): put(k); continue
            if c.kind != K.LAMBDA_EXPR: loops(f, c)

    for f in u.fns:
        b = t.body(f)
        if b is None: continue
        got = t.gets(f)
        if got: put(b)
        if not got or f.canonical.hash in once: loops(f, b)
    if not edits: return 0
    _apply(path, src, edits)
    if b"<topstack/stack.hpp>" not in src and b"<topstack/topstack.hpp>" not in src: path.write_bytes(b"#include <topstack/stack.hpp>\n" + path.read_bytes())
    return 0 if refused(path, src, flags, "text_scopes") else len(edits)

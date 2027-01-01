"""V98: ordinary C++ spellings. The user's file stays as it is; a copy of it in the checker's own words is certified.

TRUSTED. The claim: where the original faults, so does the copy; so if the copy never faults, neither does the original. Nothing is compiled from the copy.

    for (int i = n; i > 0; i -= 2) { ... }    int i = n; while (i > 0) { ... i -= 2; }           loops (a loop that the checker takes as it is stays)
    do { ... } while (c);                     while (true) { ... if (!(c)) { break; } }
    switch (k) { case 1: ... break; ... }     int k_1 = (k); if (k_1 == 1) { ... } else ...
    if (int x = f(); x > 0)                   int x = f(); if (x > 0)
    int a = 1, b = 2;                         int a = 1; int b = 2;
    const Node* p,  int get() const           Node* p,  int get()
    const topstack::Str& s                    topstack::Str s                                    (where nothing can change what s names)
    assert(c);                                if (!(c)) { std::abort(); }
    std::swap(a[i], a[j]);                    int t = a[i]; a[i] = a[j]; a[j] = t;
    std::max(x, y)                            ((x) < (y) ? (y) : (x))
    std::printf("%d", a[i]);                  int t = a[i]; std::printf("%d", t);                the same for std::cout
    b.push(t);                                b.push(T{t.x, t.y});                                a plain struct (V100)
    s.append_double(x, 6);                    double t = x; s.append_int(0);                      (V104: to the checker both only make s longer, by a length it doesn't know)
    enum class Color { red, blue };           int, and its value
    two variables named t in one function     t and t_1

What this rests on, and where it is checked:

- E1  Every rewrite stays in its place: no line moves, and what is evaluated is evaluated in the same order, except what printf leaves open (`prints`).
- E2  A variable gets a name that nothing else in the function has, where two share one or where a global or a field has it too (`names`): so what moves in or out of a block means the same. Every word with a
      renamed variable's spelling has to be a name that clang knows; if not, the file is left as it is.
- E3  An expression is written twice, or before others, only when it reads and changes nothing (`pure`).
- E4  `continue` does what stood in the loop's head; `break` ends the same loop: one that would end a switch in its middle is refused (`switch`).
- E5  Without `const` the same functions are called: it stays on a function that shares its name with another, and on operators and constructors (`consts`). The compiler has checked
      the original. A copy that doesn't compile is not used, and the file is judged as it is written.
- E6  A failed `assert` ends the program, so what the copy does after one matters to nobody.

Whatever `edits` doesn't know stays as it is, and the checker then judges it as before."""
from __future__ import annotations
import re
import tempfile
from pathlib import Path
from clang import cindex as cl

K, TK = cl.CursorKind, cl.TypeKind
INTS = {TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT, TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.BOOL}
NUMBERS = INTS | {TK.FLOAT, TK.DOUBLE}
CHARS = {TK.CHAR_S, TK.SCHAR, TK.UCHAR}
LOOPS = (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT)
FNS = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)
CLASS = (K.STRUCT_DECL, K.CLASS_DECL)
LITERALS = (K.INTEGER_LITERAL, K.FLOATING_LITERAL, K.CHARACTER_LITERAL, K.CXX_BOOL_LITERAL_EXPR, K.STRING_LITERAL, K.CXX_NULL_PTR_LITERAL_EXPR)
OPS = {"+", "-", "*", "/", "%", "<", ">", "<=", ">=", "==", "!=", "&&", "||", "&", "|", "^", "<<", ">>"}


class Leave(Exception):
    """This place stays as it is."""


def kids(c): return list(c.get_children())
def canon(t): return t.get_canonical()
def walk(c, parent=None):
    yield c, parent
    for x in c.get_children(): yield from walk(x, c)
def core(e):
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(e)) == 1: e = kids(e)[0]
    return e
def lo(c): return c.extent.start.offset
def hi(c): return c.extent.end.offset


class Copy:
    def __init__(self, tu, path, include, const, own):
        self.own = own                                           # the file's nodes, in the order of a walk: most of the tree is the compiler's headers
        self.tu, self.path, self.include, self.const = tu, path, str(include), const
        self.src = path.read_bytes(); self.edits, self.back, self.n = [], {}, 0
        self.open = set()                                        # what gets braces of its own in the copy: a loop's single statement, a case
        self.words = {}                                          # every word of the file, and where it stands
        for t in tu.get_tokens(extent=tu.cursor.extent):
            if t.kind in (cl.TokenKind.IDENTIFIER, cl.TokenKind.KEYWORD): self.words.setdefault(t.spelling, set()).add(t.extent.start.offset)
        self.macros = {c.spelling for c in tu.cursor.get_children() if c.kind == K.MACRO_DEFINITION and self.mine(c)}
        self.expanded = [(lo(c), hi(c), c.spelling) for c in tu.cursor.get_children() if c.kind == K.MACRO_INSTANTIATION and self.mine(c)]

    def mine(self, c): return c.location.file is not None and c.location.file.name == str(self.path)
    def text(self, a, b): return self.src[a:b].decode()
    def edit(self, a, b, t): self.edits.append((a, b, len(self.edits), t))          # (its number: of two for the same text, the first counts)
    def tail(self, at, t):
        """What ends something: of several at one place, what is inside ends first; and all of them before what begins there."""
        self.edits.append((at, at, -1 - len(self.edits), t))
    def macro(self, a, b, but=()): return any(s < b and a < e and n not in but for s, e, n in self.expanded)

    def render(self, a, b, but=None):
        """The text from a to b with what was decided inside it; [but]: without that one, which asks for the text it replaces."""
        out, at = [], a
        for s, e, _, t in sorted((x for x in self.edits if a <= x[0] and x[1] <= b and x[2] != but), key=lambda x: (x[0], x[1] != x[0], -x[1], x[2])):
            if s < at: continue                                 # inside another one, which asks for it itself
            out.append(self.src[at:s].decode()); out.append(t() if callable(t) else t); at = max(at, e)
        out.append(self.src[at:b].decode()); return "".join(out)

    def fresh(self, name):
        while True:
            self.n += 1; new = f"{name}_{self.n}"
            if new not in self.words and new not in self.macros: self.back[new] = name; return new

    # ---- what an expression does ----
    def ours(self, d):
        """A function of TopStack's own headers."""
        return d is not None and d.location.file is not None and str(Path(d.location.file.name).resolve()).startswith(str(Path(self.include).resolve()))

    def pure(self, e, calls=False):
        """E3. It only reads. [calls]: a call of a function of this file may be in it."""
        e = core(e); ks = kids(e)
        if e.kind in LITERALS: return True
        if e.kind == K.DECL_REF_EXPR: return e.referenced is not None and e.referenced.kind in (K.VAR_DECL, K.PARM_DECL, K.ENUM_CONSTANT_DECL)
        if e.kind == K.MEMBER_REF_EXPR: return e.referenced is not None and e.referenced.kind == K.FIELD_DECL and all(self.pure(x, calls) for x in ks if x.kind.is_expression())
        if e.kind == K.CXX_THIS_EXPR: return True
        if e.kind == K.ARRAY_SUBSCRIPT_EXPR: return all(self.pure(x, calls) for x in ks)
        if e.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR):
            return canon(e.type).kind in NUMBERS and all(self.pure(x, calls) for x in ks if x.kind.is_expression())
        if e.kind == K.UNARY_OPERATOR:
            t = self.text(lo(e), hi(e)).strip(); return t[:1] in "-+!~*" and t[:2] not in ("--", "++") and t[-2:] not in ("--", "++") and self.pure(ks[0], calls)
        if e.kind == K.BINARY_OPERATOR: return self.op(e) in OPS and all(self.pure(x, calls) for x in ks)
        if e.kind == K.CONDITIONAL_OPERATOR: return all(self.pure(x, calls) for x in ks)
        if e.kind == K.CALL_EXPR and e.referenced is not None:
            d, args = e.referenced, list(e.get_arguments())
            if self.ours(d):
                if d.spelling == "operator[]" and len(args) == 2: return all(self.pure(x, calls) for x in args)
                if d.spelling in ("size", "empty") and not args:
                    m = core(ks[0]); return m.kind == K.MEMBER_REF_EXPR and all(self.pure(x, calls) for x in kids(m) if x.kind.is_expression())
                return False
            if self.std(e) and d.spelling in ("max", "min") and len(args) == 2 and canon(e.type).kind in NUMBERS: return all(self.pure(x, calls) for x in args)
            return calls and d.kind == K.FUNCTION_DECL and self.mine(d) and canon(e.type).kind in NUMBERS and all(self.pure(x) for x in args)
        return False

    def op(self, e):
        a, b = kids(e)[:2]; return re.sub(r"/\*.*?\*/|//[^\n]*", "", self.text(hi(a), lo(b))).strip().strip("()").strip()

    def called(self, e): return any(c.kind == K.CALL_EXPR and c.referenced is not None and not self.ours(c.referenced) and not self.std(c) for c, _ in walk(e))

    def type_name(self, t):
        t = canon(t)
        if t.kind not in NUMBERS: raise Leave
        return re.sub(r"\b(const|volatile)\s+", "", t.spelling)

    def splits(self, a, b):
        """The offsets of the `;` of a loop's head."""
        out, depth = [], 0
        for t in self.tu.get_tokens(extent=cl.SourceRange.from_locations(*(cl.SourceLocation.from_offset(self.tu, self.tu.get_file(str(self.path)), x) for x in (a, b)))):
            if t.extent.start.offset >= b: break
            if t.spelling in ("(", "[", "{"): depth += 1
            elif t.spelling in (")", "]", "}"): depth -= 1
            elif t.spelling == ";" and depth == 1: out.append(t.extent.start.offset)
        return out

    def semi(self, at):
        """Just past the `;` that ends the statement whose last word ends at [at]."""
        m = re.match(rb"(?:\s|/\*.*?\*/)*;", self.src[at:], re.S)
        if not m: raise Leave
        return at + m.end()

    def newlines(self, a, b): return "\n" * self.src[a:b].count(b"\n")

    # ---- statements ----
    def head_decl(self, d, out):
        """A declaration in the head of a `for` or an `if`: numbers and pointers, which nothing destroys."""
        vs = kids(d)
        for v in vs:
            if v.kind != K.VAR_DECL or canon(v.type).kind not in NUMBERS | {TK.POINTER} or v.storage_class == cl.StorageClass.STATIC or not any(x.kind.is_expression() for x in kids(v)): raise Leave
        out += vs

    def split_decl(self, d):
        """`int a = 1, *b = p;`: one declaration each."""
        vs = kids(d)
        for v, w in zip(vs, vs[1:]):
            m = re.fullmatch(r"\s*,\s*\**\s*", self.text(hi(v), w.location.offset))
            if not m or w.kind != K.VAR_DECL or canon(w.type).kind not in NUMBERS | {TK.POINTER} or "(" in w.type.spelling: raise Leave
            self.edit(hi(v), w.location.offset, "; " + w.type.spelling + " " + self.newlines(hi(v), w.location.offset))

    def own_jumps(self, body, kind):
        """The `break`s or `continue`s of this loop."""
        for c in kids(body):
            if c.kind == kind: yield c
            elif c.kind not in LOOPS and c.kind != K.LAMBDA_EXPR: yield from self.own_jumps(c, kind)

    def block(self, p): return p.kind == K.COMPOUND_STMT or p.hash in self.open
    def continues(self, body, step):
        for c in [body] if body.kind == K.CONTINUE_STMT else list(self.own_jumps(body, K.CONTINUE_STMT)):
            e = self.semi(hi(c)); a, b = ("", "") if any(y == c for x, _ in walk(body) if x.kind == K.COMPOUND_STMT for y in kids(x)) else ("{", " }")
            self.edit(lo(c), e, lambda e=e, c=c, a=a, b=b: a + step() + " continue;" + b + self.newlines(lo(c), e))

    def plain_for(self, f, ks, changed):
        """Does the checker take this loop as it is? A counter from a number, up by one, to a variable or a number."""
        if len(ks) != 4 or ks[0].kind != K.DECL_STMT or len(kids(ks[0])) != 1: return False
        v = kids(ks[0])[0]; init = [x for x in kids(v) if x.kind.is_expression()]
        if canon(v.type).kind != TK.INT or not init: return False
        c = core(ks[1])
        if c.kind != K.BINARY_OPERATOR or self.op(c) != "<": return False
        a, b = map(core, kids(c))
        if a.kind != K.DECL_REF_EXPR or a.referenced != v: return False
        if b.kind == K.DECL_REF_EXPR: ok = b.referenced is not None and canon(b.referenced.type).kind == TK.INT and b.referenced.hash not in changed
        else: ok = b.kind == K.INTEGER_LITERAL
        s = core(init[-1])
        ok = ok and (s.kind == K.INTEGER_LITERAL or s.kind == K.DECL_REF_EXPR and s.referenced.kind != K.PARM_DECL or s.kind == K.BINARY_OPERATOR and self.op(s) == "+")
        i = re.sub(r"\s", "", self.text(lo(ks[2]), hi(ks[2]))); n = v.spelling
        return ok and i in (n + "++", "++" + n, n + "+=1", f"{n}={n}+1") and v.hash not in changed

    def changes(self, c):
        """The variables that something in [c] may change: assigned, stepped, or handed over by reference or address."""
        out = set()
        for x, _ in walk(c):
            if x.kind == K.BINARY_OPERATOR and re.fullmatch(r"(?:[-+*/%&|^]|<<|>>)?=", self.op(x)) or x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR \
               or x.kind == K.UNARY_OPERATOR and re.match(r"\+\+|--|&|.*(?:\+\+|--)$", self.text(lo(x), hi(x)).strip(), re.S): t = [kids(x)[0]]
            elif x.kind == K.CALL_EXPR:
                ts = [canon(p) for p in x.referenced.type.argument_types()] if x.referenced is not None and x.referenced.type.kind == TK.FUNCTIONPROTO else []
                t = [a for i, a in enumerate(x.get_arguments()) if a is not None and not (i < len(ts) and (ts[i].kind in NUMBERS | {TK.POINTER} or ts[i].kind == TK.LVALUEREFERENCE and ts[i].get_pointee().is_const_qualified()))]
            else: continue
            for e in t:
                e = core(e)
                if e.kind == K.DECL_REF_EXPR and e.referenced is not None: out.add(e.referenced.hash)
        return out

    def loop(self, f, parent, moved):
        toks = self.splits(lo(f), hi(f)); ks = kids(f); body = ks[-1]
        if len(toks) < 2 or not self.block(parent) and parent.kind not in (K.IF_STMT, *LOOPS): raise Leave
        s1, s2 = toks[0], toks[1]; paren = self.src.index(b"(", lo(f)) + 1
        end = self.src.rfind(b")", s2, lo(body))
        if end < 0 or not all(x == paren or x > 0 for x in (s1, s2)): raise Leave
        init = [x for x in ks[:-1] if hi(x) <= s1 + 1]; cond = [x for x in ks[:-1] if s1 < lo(x) and hi(x) <= s2]; inc = [x for x in ks[:-1] if s2 < lo(x)]
        if len(init) > 1 or len(cond) > 1 or len(inc) > 1 or len(init) + len(cond) + len(inc) != len(ks) - 1: raise Leave
        if cond and cond[0].kind == K.DECL_STMT: raise Leave
        steps = []
        def comma(e):
            if e.kind == K.BINARY_OPERATOR and self.op(e) == ",": comma(kids(e)[0]); comma(kids(e)[1])
            else: steps.append((lo(e), hi(e)))
        if inc: comma(inc[0])
        if init and init[0].kind == K.DECL_STMT:
            self.head_decl(init[0], moved); self.split_decl(init[0])
        elif init and init[0].kind not in (K.BINARY_OPERATOR, K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR): raise Leave
        elif init and self.op(init[0]) == ",": raise Leave
        step = lambda: "".join(" " + self.render(a, b) + ";" for a, b in steps)
        braces = body.kind == K.COMPOUND_STMT; own = not self.block(parent)
        if not braces: self.open.add(f.hash)
        self.edit(lo(f), lo(init[0]) if init else s1 + 1, ("{ " if own else "") + self.newlines(lo(f), lo(init[0]) if init else s1 + 1))
        at = lo(cond[0]) if cond else s2
        self.edit(at, at, "while (" + ("" if cond else "true"))
        self.edit(s2, end + 1, self.newlines(s2, end + 1) + ")" + ("" if braces else " {"))
        self.continues(body, step)
        last = kids(body)[-1] if braces and kids(body) else body
        ends = last.kind in (K.BREAK_STMT, K.RETURN_STMT, K.CONTINUE_STMT) and (braces or last.kind != K.CONTINUE_STMT)
        if braces: at = hi(body) - 1
        else: at = hi(body) if self.src[hi(body) - 1:hi(body)] in (b"}", b";") else self.semi(hi(body))
        if own: self.tail(hi(body) if braces else at, " }")
        self.tail(at, lambda: ("" if ends else step() + " ") + ("" if braces else "}"))

    def do(self, d):
        body, c = kids(d)[0], kids(d)[-1]
        if body.kind != K.COMPOUND_STMT: raise Leave
        inside = {v.spelling for v, _ in walk(body) if v.kind == K.VAR_DECL}
        if any(x.kind == K.DECL_REF_EXPR and x.spelling in inside for x, _ in walk(c)): raise Leave
        test = lambda: f" if (!({self.render(lo(c), hi(c))})) {{ break; }} "
        self.edit(lo(d), lo(body), "while (true) " + self.newlines(lo(d), lo(body)))
        self.continues(body, test)
        self.tail(hi(body) - 1, test)
        self.edit(hi(body), self.semi(self.src.index(b")", hi(c)) + 1), self.newlines(hi(body), self.semi(self.src.index(b")", hi(c)) + 1)))

    def switch(self, s):
        ks = kids(s); e, body = ks[0], ks[-1]
        if len(ks) != 2 or body.kind != K.COMPOUND_STMT or canon(core(e).type).kind not in INTS | {TK.ENUM}: raise Leave
        groups = []                                             # [labels, statements]
        def put(c, first):
            if c.kind in (K.CASE_STMT, K.DEFAULT_STMT):
                if first or groups[-1][1]: groups.append([[], []])
                v = kids(c)
                if c.kind == K.CASE_STMT:
                    if len(v) != 2: raise Leave                     # a range of values
                    groups[-1][0].append((lo(c), lo(v[1]), v[0]))
                else: groups[-1][0].append((lo(c), lo(v[0]), None))
                put(v[-1], False)
            else: groups[-1][1].append(c)
        for c in kids(body):
            if c.kind not in (K.CASE_STMT, K.DEFAULT_STMT) and not groups: raise Leave
            put(c, not groups)
        if not groups: raise Leave
        for i, (labels, stmts) in enumerate(groups):
            last = stmts[-1]
            if any(v is None for *_, v in labels) and i != len(groups) - 1: raise Leave
            if last.kind == K.COMPOUND_STMT and len(stmts) == 1 and kids(last): last = kids(last)[-1]
            if i != len(groups) - 1 and last.kind not in (K.BREAK_STMT, K.RETURN_STMT, K.CONTINUE_STMT): raise Leave         # falls into the next
            for b in self.own_jumps(s, K.BREAK_STMT):
                if not any(b == (kids(g[-1])[-1] if g[-1].kind == K.COMPOUND_STMT and len(g) == 1 and kids(g[-1]) else g[-1]) for _, g in groups) and not self.inner_switch(s, b): raise Leave
            if len(stmts) > 1 and any(x.kind == K.COMPOUND_STMT for x in stmts): raise Leave
        self.open |= {c.hash for c, _ in walk(body) if c.kind in (K.CASE_STMT, K.DEFAULT_STMT) and any(lo(c) == a for labels, _ in groups for a, *_ in labels)}
        t = self.fresh("choice"); self.back[t] = self.text(lo(e), hi(e))
        q = canon(core(e).type); q = q.spelling.replace("const ", "") if q.kind in (TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG) else "int"          # (as `switch` promotes it)
        self.edit(lo(s), lo(e), q + " " + t + " = (" + self.newlines(lo(s), lo(e)))
        self.edit(hi(e), lo(body) + 1, ");" + self.newlines(hi(e), lo(body) + 1))
        for i, (labels, stmts) in enumerate(groups):
            a, b = labels[0][0], labels[-1][1]; one = stmts[0].kind == K.COMPOUND_STMT and len(stmts) == 1
            c = lambda labels=labels: " || ".join(f"{t} == ({self.render(lo(v), hi(v))})" for *_, v in labels)
            other = any(v is None for *_, v in labels)
            open_ = "" if one else " {"
            self.edit(a, b, lambda i=i, c=c, other=other, open_=open_, a=a, b=b: ("" if i == 0 else "else ") + ("" if other and i else "if (true)" if other else f"if ({c()})") + open_ + " " + self.newlines(a, b))
            if not one: at = groups[i + 1][0][0][0] if i + 1 < len(groups) else hi(body) - 1; self.tail(at, "} ")
            last = kids(stmts[-1])[-1] if one and kids(stmts[-1]) else stmts[-1]
            if last.kind == K.BREAK_STMT: self.edit(lo(last), self.semi(hi(last)), "")
        self.edit(hi(body) - 1, hi(body), "")

    def inner_switch(self, s, b): return any(c.kind == K.SWITCH_STMT and c != s and lo(c) <= lo(b) and hi(b) <= hi(c) for c, _ in walk(s))

    def if_head(self, i, moved):
        d = kids(i)[0]; self.head_decl(d, moved); self.split_decl(d)
        self.edit(lo(i), lo(d), self.newlines(lo(i), lo(d))); e = self.semi(hi(d)) if self.src[hi(d) - 1:hi(d)] != b";" else hi(d)
        self.edit(e, e, " if (")

    def swap(self, c):
        x, y = c.get_arguments()
        if not self.pure(x) or not self.pure(y): raise Leave
        x, y = core(x), core(y); t = canon(x.type)
        if t.kind not in NUMBERS or canon(y.type).spelling.replace("const ", "") != t.spelling.replace("const ", ""): raise Leave
        def parts(e):                                           # the variable that is changed, and what its place depends on
            if e.kind == K.DECL_REF_EXPR: return e.referenced.hash, set()
            if self.text(lo(e), hi(e)).count("->") > 1 or e.kind == K.UNARY_OPERATOR: raise Leave
            rs = [r.referenced.hash for r, _ in walk(e) if r.kind == K.DECL_REF_EXPR and r.referenced is not None and r.referenced.kind in (K.VAR_DECL, K.PARM_DECL)]
            if not rs: raise Leave
            return rs[0], (set(rs) if e.kind == K.MEMBER_REF_EXPR else set(rs[1:]))
        (a, da), (b, db) = parts(x), parts(y)
        if a in db or b in da or a in da or b in db: raise Leave
        n = self.fresh("held"); X, Y = (lambda: self.render(lo(x), hi(x))), (lambda: self.render(lo(y), hi(y)))
        self.edit(lo(c), hi(c), lambda: f"{self.type_name(t)} {n} = {X()}; {X()} = {Y()}; {Y()} = {n}")

    def largest(self, c, name):
        a = list(c.get_arguments())
        if len(a) != 2 or not all(self.pure(x) for x in a) or not self.inside(c): raise Leave
        x, y = map(core, a)
        if self.called(x) or self.called(y): raise Leave
        if canon(x.type).kind not in NUMBERS or len({canon(z.type).spelling.replace("const ", "").replace(" &", "") for z in (x, y, c)}) != 1: raise Leave          # `std::max<long long>(i, j)`
        X, Y = (lambda: "(" + self.render(lo(x), hi(x)) + ")"), (lambda: "(" + self.render(lo(y), hi(y)) + ")")
        self.edit(lo(c), hi(c), (lambda: f"({X()} < {Y()} ? {Y()} : {X()})") if name == "max" else (lambda: f"({Y()} < {X()} ? {Y()} : {X()})"))

    def push(self, c):
        """`b.push(t)` where t is a plain struct: its fields one by one, which is what copying it does."""
        a = list(c.get_arguments())
        if len(a) != 1 or not self.inside(c) or not self.pure(a[0]): raise Leave
        x = core(a[0]); t = canon(x.type); d = t.get_declaration()
        if t.kind != TK.RECORD or not self.mine(d) or d.kind not in CLASS or d.semantic_parent.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE): raise Leave
        ks = kids(d); fs = [k for k in ks if k.kind == K.FIELD_DECL]
        if not fs or any(k.kind not in (K.FIELD_DECL, K.CXX_METHOD, K.CXX_ACCESS_SPEC_DECL) or k.kind == K.CXX_METHOD and k.spelling == "operator=" for k in ks): raise Leave
        if any(canon(f.type).kind not in NUMBERS | {TK.POINTER} and canon(f.type).spelling != "topstack::Str" or f.type.is_const_qualified() for f in fs): raise Leave
        me = len(self.edits); X = lambda: self.render(lo(x), hi(x), me)
        self.edit(lo(x), hi(x), lambda: f"{d.spelling}{{{', '.join(f'{X()}.{f.spelling}' for f in fs)}}}")

    def grown(self, c):
        """V104: `s.append_double(x, digits, fixed);` as a statement. What the text holds, and how much longer it is, is in no proof: for the checker it is the `append_int` it knows
        (`st_grow` in Surface.v). All its arguments are evaluated in front of it, once each, as before: what is not safe in one of them is still there to be found."""
        a = list(c.get_arguments()); m = core(kids(c)[0])
        if not a or canon(a[0].type).kind not in (TK.DOUBLE, TK.FLOAT) or not self.inside(c) or not self.pure(a[0]) or m.kind != K.MEMBER_REF_EXPR or not kids(m): raise Leave
        given = [(T, x) for T, x in zip(("double", "int", "bool"), a) if lo(c) <= lo(x) and self.text(lo(x), hi(x)).strip()]
        if len(a) > 3 or any(not self.pure(x) for _, x in given): raise Leave
        s = kids(m)[0]; me = len(self.edits); given = [(T, self.fresh("text"), x) for T, x in given]
        self.edit(lo(c), hi(c), lambda: "".join(f"{T} {t} = {self.render(lo(x), hi(x), me)}; " for T, t, x in given) + f"{self.render(lo(s), hi(s), me)}.append_int(0)")

    def inside(self, c): return not self.macro(lo(c), hi(c))

    def prints(self, c):
        """What is printed gets a variable first. E1: `<<` evaluates from left to right (C++17), and so do the variables. printf may evaluate its values in any
        order, so with a call among them that call is the only one that is moved, and the others are plain."""
        def chain(e):
            e = core(e)
            if e.kind == K.CALL_EXPR and e.spelling == "operator<<" and len(list(e.get_arguments())) == 2:
                a, b = e.get_arguments(); r = chain(a); return None if r is None else r + [b]
            return [] if e.kind == K.DECL_REF_EXPR and e.spelling in ("cout", "cerr") else None
        printf = c.kind == K.CALL_EXPR and c.spelling == "printf"
        args = list(c.get_arguments())[1:] if printf else chain(c)
        if not args: return
        move = []; plain = not any(self.called(a) for a in args)          # (`<< x << f(x)`: x too, before f changes it)
        for a in args:
            e = core(a)
            if e.kind in LITERALS or e.kind == K.DECL_REF_EXPR and (plain or printf or e.referenced.kind not in (K.VAR_DECL, K.PARM_DECL)) or canon(e.type).kind not in NUMBERS: continue
            if self.pure(e, True) and self.inside(e): move.append(e)
        if printf and any(self.called(e) for e in move) and len(move) > 1: return
        if any((self.called(a) or self.changes(a)) and core(a) not in move for a in args): return          # `<< i++ << a[i]`
        for e in move:
            n = self.fresh("shown"); self.back[n] = self.text(lo(e), hi(e)); t = self.type_name(e.type)
            me = len(self.edits) + 1; self.edit(lo(c), lo(c), lambda t=t, n=n, e=e, me=me: f"{t} {n} = {self.render(lo(e), hi(e), me)}; "); self.edit(lo(e), hi(e), n)

    def asserts(self, c, parent, stop):
        parent_block = self.block(parent)
        a = lo(c)
        m = next(((s, e) for s, e, n in self.expanded if n == "assert" and s == a), None)
        if m is None or "assert" in self.macros or core(c).kind != K.CONDITIONAL_OPERATOR: return False                # (with NDEBUG there is no test)
        e = m[1]; p = self.src.index(b"(", a) + 1
        if self.macro(p, e - 1, ("assert",)): return False
        t = re.sub(r"""&&\s*"(?:[^"\\]|\\.)*"\s*$""", "", self.text(p, e - 1)); own = not parent_block
        self.edit(a, self.semi(e), ("{ " if own else "") + f"if (!({t})) {stop}" + (" }" if own else "") + self.newlines(e, self.semi(e)))
        return True

    # ---- const ----
    def unconst(self, a, b):
        """The words `const` between a and b, outside of <...>."""
        depth = 0
        for m in re.finditer(rb"[<>()]|\bconst\b\s*", self.src[a:b]):
            t = m[0].strip()
            if t in (b"<", b"("): depth += 1
            elif t in (b">", b")"): depth -= 1
            elif depth == 0: self.edit(a + m.start(), a + m.end(), self.newlines(a + m.start(), a + m.end()))

    def drops(self, t):
        """Is this a type whose const goes? Pointers and references to structs, buffers and numbers; not to characters."""
        p = t.get_pointee() if t.kind in (TK.POINTER, TK.LVALUEREFERENCE) else None
        if p is None or p.kind == TK.INVALID: return False
        return p.is_const_qualified() and (t.kind != TK.POINTER or canon(p).kind not in CHARS) or p.kind == TK.POINTER and self.drops(p)

    def overloaded(self, f):
        if not hasattr(self, "called_so"):
            self.called_so = {}
            for c in self.own:
                if c.kind in (*FNS, K.FUNCTION_TEMPLATE) and self.mine(c): self.called_so.setdefault(c.spelling, set()).add(c.canonical.get_usr())
        return len(self.called_so.get(f.spelling, ())) > 1

    def by_value(self, f, p):
        """`const topstack::Str& s`, `const int& n`: a copy is as good where nothing that this function reaches can change what it names."""
        t = canon(p.type)
        if t.kind != TK.LVALUEREFERENCE or not t.get_pointee().is_const_qualified(): return False
        q = canon(t.get_pointee()); name = q.spelling.replace("const ", "")
        if q.kind not in NUMBERS and name != "topstack::Str" or f.kind != K.FUNCTION_DECL: return False
        for o in f.get_arguments():
            u = canon(o.type)
            if o == p or u.kind in NUMBERS or u.spelling == "topstack::Str": continue
            if u.kind == TK.LVALUEREFERENCE and u.get_pointee().is_const_qualified() and (canon(u.get_pointee()).kind in NUMBERS or "topstack::Str" == canon(u.get_pointee()).spelling.replace("const ", "")): continue
            return False
        body = kids(f)[-1]
        if any(c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.kind == K.VAR_DECL and c.referenced.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)
               and self.mine(c.referenced) and not c.referenced.type.is_const_qualified() for c, _ in walk(body)): return False
        # what it calls can reach only what is outside of all functions, or static
        return not any(c.kind == K.CALL_EXPR and (c.referenced is None or self.mine(c.referenced)) or c.kind == K.LAMBDA_EXPR for c, _ in walk(body)) or not self.lasting()

    def lasting(self):
        """Has the file a variable that outlives calls and may change?"""
        return any(c.kind == K.VAR_DECL and self.mine(c) and not c.type.is_const_qualified() and (c.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE, *CLASS) or c.storage_class == cl.StorageClass.STATIC)
                   for c in self.own)

    def consts(self, f):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or f.spelling.startswith("operator") or self.overloaded(f): return        # E5: another one might be called
        body = kids(f)[-1]; ps = [p for p in kids(f) if p.kind == K.PARM_DECL]
        for p in ps:
            end = p.location.offset
            if self.by_value(f, p):
                self.unconst(lo(p), end); m = re.search(rb"&\s*$", self.src[lo(p):end])
                if m: self.edit(lo(p) + m.start(), end, " ")
            elif canon(p.type).kind == TK.LVALUEREFERENCE and (canon(canon(p.type).get_pointee()).kind in NUMBERS or canon(p.type).get_pointee().spelling == "const topstack::Str"): continue
            elif self.drops(canon(p.type)) or p.type.is_const_qualified(): self.unconst(lo(p), end)
        if self.drops(canon(f.result_type)): self.unconst(lo(f), f.location.offset)
        a = hi(ps[-1]) if ps else f.location.offset + len(f.spelling)
        m = re.search(rb"\)\s*(const)\b\s*(?:noexcept\s*)?$", self.src[a:lo(body)]) if f.kind == K.CXX_METHOD else None
        if m: self.edit(a + m.start(1), a + m.end(1), "")

    # ---- names ----
    def names(self, f, plain):
        """E2. One name for one variable in the function, and none that something else has; [plain]: the counters of loops that stay."""
        by, at = {}, {}
        for c, _ in walk(f):
            if c.kind in (K.VAR_DECL, K.PARM_DECL) and c.spelling: by.setdefault(c.spelling, []).append(c)
            r = c if c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) else c.referenced if c.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.VARIABLE_REF, K.MEMBER_REF, K.OVERLOADED_DECL_REF, K.TYPE_REF, K.TEMPLATE_REF) else None
            if r is not None and c.kind != K.MEMBER_REF_EXPR: at.setdefault(c.location.offset, r)
            elif r is not None:
                o = c.location.offset; at.setdefault(o, r)
        for name, ds in by.items():
            ds = list({d.hash: d for d in ds}.values()); mine = {d.hash for d in ds}
            used = [o for o in self.words.get(name, ()) if lo(f) <= o < hi(f)]
            # something else of that name is used here (a global, a field of this object): a step or a test that moves into the block must not meet the local one
            others = [o for o in used if o in at and at[o].hash not in mine and not re.search(rb"(?:\.|->)\s*$", self.src[max(0, o - 40):o])]
            change = [d for i, d in enumerate(ds) if i or others]
            if not change or not others and all(d.hash in plain for d in ds): continue
            if any(o not in at for o in used) or self.macro(lo(f), hi(f), ("assert",)) and name in self.macros: raise Leave
            for d in change:
                new = self.fresh(name)
                for o in used:
                    if at[o].hash == d.hash:
                        if self.src[o:o + len(name)].decode() != name: raise Leave
                        self.edit(o, o + len(name), new)

    # ---- all of it ----
    def function(self, f):
        body = kids(f)[-1]
        if body.kind != K.COMPOUND_STMT: return
        if any(n in self.macros and lo(f) <= s < hi(f) for s, _, n in self.expanded): return          # clang gives places in the text, not in what it stands for
        mark = len(self.edits), dict(self.back)
        try:
            moved, plain, changed = [], set(), self.changes(body)
            if self.const: self.consts(f)
            returns = [c for c, _ in walk(body) if c.kind == K.RETURN_STMT]
            stop = "{ return; }" if canon(f.result_type).kind == TK.VOID and any(not kids(r) for r in returns) else "{ std::abort(); }"
            for c, p in list(walk(body)):
                if p is None: continue
                here = p.kind == K.COMPOUND_STMT or p.hash in self.open and c == kids(p)[-1]          # a statement with a block around it
                before = len(self.edits), len(moved), set(self.open)
                try:
                    if c.kind == K.FOR_STMT:
                        ks = kids(c)
                        if self.plain_for(c, ks, self.changes(ks[-1]) if ks else set()): plain.add(kids(ks[0])[0].hash)
                        else:
                            if self.macro(lo(c), lo(ks[-1])): raise Leave
                            self.loop(c, p, moved)
                    elif c.kind == K.DO_STMT and here: self.do(c)
                    elif c.kind == K.SWITCH_STMT and here: self.switch(c)
                    elif c.kind == K.IF_STMT and kids(c)[0].kind == K.DECL_STMT and here: self.if_head(c, moved)
                    elif c.kind == K.DECL_STMT and here:
                        if len(kids(c)) > 1: self.split_decl(c)
                        for v in kids(c):
                            if self.const and v.kind == K.VAR_DECL and v.storage_class != cl.StorageClass.STATIC and self.drops(canon(v.type)): self.unconst(lo(v), v.location.offset)
                    elif c.kind == K.CALL_EXPR and c.spelling == "swap" and here and self.std(c) and len(list(c.get_arguments())) == 2: self.swap(c)
                    elif c.kind == K.CALL_EXPR and c.spelling == "append_double" and here and self.ours(c.referenced): self.grown(c)
                    elif c.kind == K.CALL_EXPR and c.spelling in ("max", "min") and self.std(c): self.largest(c, c.spelling)
                    elif c.kind == K.CALL_EXPR and c.spelling == "push" and self.ours(c.referenced): self.push(c)
                    elif here and c.kind.is_expression() or p.kind in (K.IF_STMT, *LOOPS) and c.kind.is_expression():
                        if self.asserts(c, p, stop) or not here: continue
                        self.prints(core(c))
                except Leave: del self.edits[before[0]:]; del moved[before[1]:]; self.open = before[2]
            self.names(f, plain)
        except Leave: del self.edits[mark[0]:]; self.back = mark[1]

    def std(self, c):
        d = c.referenced; return d is not None and d.location.file is not None and d.location.file.name != str(self.path) and not self.ours(d) and d.semantic_parent.spelling in ("std", "__1", "_V2")

    def enums(self):
        """`enum class Color { red, blue };`: int, everywhere in the file."""
        es = [c for c in self.own if c.kind == K.ENUM_DECL and c.is_definition() and self.mine(c) and c.spelling and canon(c.enum_type).kind in (TK.INT, TK.UINT)
              and re.fullmatch(r"enum\s+(?:class\s+|struct\s+)?\w+\s*(?::\s*int\s*)?", self.text(lo(c), self.src.index(b"{", lo(c)))) and all(-2**31 <= v.enum_value < 2**31 for v in kids(c) if v.kind == K.ENUM_CONSTANT_DECL)]
        if not es or "is_enum" in self.words or "underlying_type" in self.words: return
        hs = {e.hash for e in es}; seen = set()
        for c in self.own:
            if not self.mine(c) or c.referenced is None: continue
            if c.kind == K.TYPE_REF and c.referenced.hash in hs:
                a, b = lo(c), hi(c); m = re.search(rb"(?:\w+\s*::\s*)+$", self.src[max(0, a - 80):a])
                if m: a -= len(m[0])
                if self.src[b:b + 2] == b"::" or (a, b) in seen: continue
                seen.add((a, b)); self.edit(a, b, "int")
            elif c.kind == K.DECL_REF_EXPR and c.referenced.kind == K.ENUM_CONSTANT_DECL and c.referenced.semantic_parent.hash in hs and (lo(c), hi(c)) not in seen:
                seen.add((lo(c), hi(c))); self.edit(lo(c), hi(c), f"({c.referenced.enum_value})")

    def make(self, code):
        for c in code:
            for f in [c] if c.kind in FNS else [x for x, _ in walk(c) if x.kind in FNS]:
                if f.is_definition() and self.mine(f) and kids(f): self.function(f)
            if self.const and c.kind in (K.STRUCT_DECL, K.CLASS_DECL):
                for v in kids(c):
                    if v.kind == K.FIELD_DECL and self.drops(canon(v.type)): self.unconst(lo(v), v.location.offset)
        if any(True for _ in code): self.enums()
        return self.render(0, len(self.src)) if self.edits else None


def compiles(path, text, args):
    """E5."""
    tu = cl.Index.create().parse(str(path), args=args, unsaved_files=[(str(path), text)])
    return not any(d.severity >= cl.Diagnostic.Error for d in tu.diagnostics)


def respelled(tu, path, include, certified, args, own):
    """The copy's text and what its new names stand for; None if there is nothing to write differently, or nothing that compiles."""
    code = [c for c in certified() if c.location.file is not None and c.location.file.name == str(path)]
    for const in (True, False) if code else ():                 # (a struct made on the spot can be bound to `const T&` only)
        w = Copy(tu, path, include, const, own); text = w.make(code)
        if text is None or text.encode() == w.src or text.count("\n") != w.src.count(b"\n"): continue
        if compiles(path, text, args): return text, w.back
    return None


def certify_respelled(certify, path: Path, include: Path, goose, cxx, flags, keep, found, **more):
    """certify() of the copy, told in the words of the original."""
    text, back = found
    with tempfile.TemporaryDirectory(prefix="topstack-words-") as d:
        copy = Path(d) / path.name; copy.write_text(text)
        r = certify(copy, include, goose, cxx, [*flags, "-iquote" + str(path.parent)], keep, respell=False, **more)
    old = re.compile(r"\b(" + "|".join(sorted(map(re.escape, back), key=len, reverse=True)) + r")\b") if back else None
    def say(s): s = s.replace(str(copy), str(path)); return old.sub(lambda m: back[m[1]], s) if old else s
    r["file"] = str(path); r["problems"] = list(dict.fromkeys(say(x) for x in r["problems"]))
    for x in r["roots"]:
        if x.get("detail"): x["detail"] = say(x["detail"])
    for x in r.get("open", ()): x.update({k: say(x[k]) for k in ("expr", "test", "detail") if x.get(k)})
    return r

"""V85: `#pragma omp parallel for` becomes topstack::parallel_for or parallel_sum, where the verifier agrees that the tasks keep apart.

  mark      first, before anything else: the pragma becomes a comment, `//topstack_loop 12 private(j)`, that the other rewrites carry along
  attempt   last, on the finished program: the loop after each comment is rewritten, and the caller's `judge` (the verifier) decides

A loop fits when each step writes one element of a buffer (or of several: one parallel_for each), and which one follows from the counters:
`a[i]`, `a[i + 1]`, `a[i * cols + j]` in two loops, one in the other. What it reads can be anything the loop doesn't write. A reduction with + of whole
numbers becomes parallel_sum. The steps are the ordinary loop's: the converted program prints what the program prints without -fopenmp.

Every other loop stays an ordinary one, and the reason is printed. A reason can be a race that the program always had."""
from __future__ import annotations
import re

import certify_rewrites as cr
from certify_rewrites import K, _apply, _body, _indent_at, _kids, _mine, _scalar, _strip, _walk
from array_rewrites import TK, LOOPS, Unit, nid

MARK = re.compile(r"[ \t]*//topstack_loop (\d+)([^\n]*)\n?")
CLAUSE = re.compile(r"(\w+)\s*(?:\(((?:[^()]|\([^()]*\))*)\))?")
SAFE_CALL = re.compile(r"(sqrt|fabs|abs|sin|cos|tan|exp|log|log2|log10|pow|floor|ceil|fmod|atan|atan2|asin|acos)f?$")


class No(Exception): pass


# ---------------------------------------------------------------- mark
def mark(t):
    """(the text with each `parallel for` as a comment, how many). one_thread then drops what is left of OpenMP."""
    n = 0
    def one(m):
        nonlocal n
        text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", m[0][:len(m[0]) - len(m[1])].replace("\\\n", " "), flags=re.S)
        c = re.sub(r"\s+", " ", re.sub(r"^\s*#\s*pragma\s+omp\s+parallel\s+for\b", "", text)).strip()
        n += 1
        return f"{m[1]}//topstack_loop {t.count(chr(10), 0, m.start()) + 1} {c}\n"
    # only a pragma that stands right before its `for`, or has an `#endif` between (the mark goes after it)
    t2 = re.sub(r"^[ \t]*#[ \t]*pragma[ \t]+omp[ \t]+parallel[ \t]+for\b(?:[^\n]*\\\n)*[^\n]*\n((?:(?:\s|/\*.*?\*/|//[^\n]*\n)*#[ \t]*endif[^\n]*\n)*)(?=(?:\s|/\*.*?\*/|//[^\n]*\n)*for\b)", one, t, flags=re.M | re.S)
    return t2, n


def clauses(s):
    out = {}
    for m in CLAUSE.finditer(s): out.setdefault(m[1], []).append((m[2] or "").strip())
    return out


# ---------------------------------------------------------------- expressions
class Poly(dict):
    """A sum of products of names: {("i",): 1, ("cols", "i"): 1, (): 3}."""
    def __add__(self, o):
        r = Poly(self)
        for k, v in o.items():
            r[k] = r.get(k, 0) + v
            if not r[k]: del r[k]
        return r
    def __mul__(self, o):
        r = Poly()
        for a, x in self.items():
            for b, y in o.items(): r = r + Poly({tuple(sorted(a + b)): x * y})
        return r
    def scaled(self, n): return Poly({k: v * n for k, v in self.items() if v * n})
    def number(self): return self.get((), 0) if not set(self) - {()} else None


class Loop:
    """One counted loop: its counter, start and end (exclusive), and what runs in it."""
    def __init__(self, var, start, end, body, first, node, declared): self.var, self.start, self.end, self.body, self.first, self.node, self.declared = var, start, end, body, first, node, declared


class Finder:
    def __init__(self, path, flags):
        self.u = Unit(path, flags)
        if self.u.errs: raise No("the program does not compile")
        self.src = self.u.src
        self.written = {}                     # declaration -> how often it is written, or handed on by address or reference
        for c, p in _walk(self.u.tu.cursor):
            d = self.target(c)
            if d is not None and d.kind in (K.VAR_DECL, K.PARM_DECL): self.written[d.hash] = self.written.get(d.hash, 0) + 1
            if c.kind == K.CALL_EXPR and c.referenced is not None:
                for a, q in zip(c.get_arguments(), c.referenced.get_arguments()):
                    r = _strip(a)
                    if q.type.kind == TK.LVALUEREFERENCE and not q.type.get_pointee().is_const_qualified() and r.kind == K.DECL_REF_EXPR and r.referenced is not None: self.written[r.referenced.hash] = self.written.get(r.referenced.hash, 0) + 1

    def text(self, c): return self.u.text(c)

    def lhs(self, c):
        """What an assignment, ++ or & works on, else None."""
        if c.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or c.kind == K.BINARY_OPERATOR and self.u.op(c) == "=": return _kids(c)[0]
        if c.kind == K.UNARY_OPERATOR:
            ts = [t.spelling for t in c.get_tokens()]
            if ts and (ts[0] in ("++", "--", "&") or ts[-1] in ("++", "--")): return _kids(c)[0]
        if c.kind == K.CALL_EXPR and re.fullmatch(r"operator([-+*/%&|^]|<<|>>)?=|operator(\+\+|--)", c.spelling or "") and list(c.get_arguments()): return list(c.get_arguments())[0]
        return None

    def target(self, c):
        l = self.lhs(c)
        if l is None: return None
        l = _strip(l)
        return l.referenced if l.kind == K.DECL_REF_EXPR else None

    def constant(self, d):
        """The value of a whole number that is set once, where it is declared."""
        if d is None or d.kind != K.VAR_DECL or self.written.get(d.hash) or not _scalar(d.type): return None
        ks = [k for k in _kids(d) if k.kind not in (K.TYPE_REF, K.NAMESPACE_REF)]
        if not ks: return None
        p = self.poly(ks[-1], {})
        return p.number() if p is not None else None

    def poly(self, c, env):
        """env: names that stand for another expression (`int k = i * cols + j;`)."""
        c = _strip(c)
        while c.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) and _kids(c) and _scalar(c.type) and "float" not in c.type.spelling and "double" not in c.type.spelling:
            inner = _strip(_kids(c)[-1])
            if inner.type.get_canonical().kind in (TK.DOUBLE, TK.FLOAT): return None
            c = inner
        if c.kind == K.INTEGER_LITERAL:
            m = re.fullmatch(r"(0[xX][\da-fA-F]+|\d+)[uUlL]*", self.text(c).strip()); return Poly({(): int(m[1], 0)} if int(m[1], 0) else {}) if m else None
        if c.kind == K.DECL_REF_EXPR and c.referenced is not None:
            d = c.referenced
            if d.hash in env: return env[d.hash]
            n = self.constant(d)
            if n is not None: return Poly({(): n} if n else {})
            return Poly({(self.name(d),): 1}) if d.kind in (K.VAR_DECL, K.PARM_DECL) and _scalar(d.type) and d.type.get_canonical().kind not in (TK.DOUBLE, TK.FLOAT) else None
        if c.kind == K.CALL_EXPR and re.fullmatch(r"\w+(\.\w+)*\.size\(\)", self.text(c)) and "GrowBuf<" in _strip(_kids(_kids(c)[0])[0]).type.get_canonical().spelling: return Poly({(self.text(c),): 1})
        if c.kind == K.MEMBER_REF_EXPR and re.fullmatch(r"\w+(\.\w+)+", self.text(c)) and _scalar(c.type): return Poly({(self.text(c),): 1})
        if c.kind == K.UNARY_OPERATOR and self.text(c).lstrip().startswith("-") and not self.text(c).lstrip().startswith("--"):
            a = self.poly(_kids(c)[0], env); return a.scaled(-1) if a is not None else None
        if c.kind == K.BINARY_OPERATOR and self.u.op(c) in ("+", "-", "*"):
            a, b = (self.poly(k, env) for k in _kids(c))
            if a is None or b is None: return None
            return a + b if self.u.op(c) == "+" else a + b.scaled(-1) if self.u.op(c) == "-" else a * b
        return None

    def name(self, d): return f"{d.spelling}"

    # -------------------------------------------------------------- loops
    def loop(self, stmts, i, env):
        """The counted loop that starts at stmts[i]: `for (...)`, or `v = a; while (v < b) { ...; v++; }`. None if there is none."""
        s = stmts[i]
        if s.kind == K.FOR_STMT:
            m = re.match(r"for\s*\(\s*(?:(?:const\s+)?((?:unsigned |long |std::|signed )*\w+)\s+)?(\w+)\s*=\s*(.*?);\s*(\w+)\s*(<=?)\s*(.*?);\s*(?:\+\+\s*(\w+)|(\w+)\s*\+\+|(\w+)\s*\+=\s*1)\s*\)", self.text(s), re.S)
            if not m or m[2] != m[4] or m[2] != (m[7] or m[8] or m[9]): return None
            ks = _kids(s); body = ks[-1]
            init, cond = ks[0], ks[1]
            if init.kind == K.DECL_STMT: v = _kids(init)[0]; a = _kids(v)[-1] if _kids(v) else None
            else: v = self.target(init); a = _kids(init)[1] if v is not None else None
            inner = [k for k in _kids(body)] if body.kind == K.COMPOUND_STMT else [body]
            return self.made(v, a, cond, inner, s, s, env, init.kind == K.DECL_STMT)
        if s.kind == K.DECL_STMT and len(_kids(s)) == 1 and _kids(s)[0].kind == K.VAR_DECL: v = _kids(s)[0]; a = _kids(v)[-1] if _kids(v) else None
        else:
            v = self.target(s) if s.kind == K.BINARY_OPERATOR else None
            if v is None: return None
            a = _kids(s)[1]
        if i + 1 >= len(stmts) or stmts[i + 1].kind != K.WHILE_STMT: return None
        w = stmts[i + 1]; ks = _kids(w); body = ks[-1]
        inner = _kids(body) if body.kind == K.COMPOUND_STMT else []
        if not inner: return None
        last = inner[-1]; t = re.sub(r"\s+", "", self.text(last))
        n = re.escape(v.spelling)
        if not re.fullmatch(rf"{n}\+\+|\+\+{n}|{n}\+=1|{n}={n}\+1", t): return None
        return self.made(v, a, ks[0], inner[:-1], s, w, env, s.kind == K.DECL_STMT)

    def made(self, v, a, cond, inner, first, node, env, declared):
        cond = _strip(cond)
        if v is None or a is None or v.kind not in (K.VAR_DECL, K.PARM_DECL) or cond.kind != K.BINARY_OPERATOR or self.u.op(cond) not in ("<", "<="): return None
        l, r = _kids(cond)
        if _strip(l).kind != K.DECL_REF_EXPR or _strip(l).referenced is None or _strip(l).referenced.hash != v.hash: return None
        if v.type.get_canonical().kind not in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG): return None
        start, end = self.poly(a, env), self.poly(r, env)
        if start is None or end is None: return None
        x = Loop(v, start, end + Poly({(): 1}) if self.u.op(cond) == "<=" else end, inner, first, node, declared)
        x.end_text = self.text(r) + (" + 1" if self.u.op(cond) == "<=" else ""); x.start_text = self.text(a)
        return x


def _place(t):
    """How a type is written for a new variable."""
    return re.sub(r"^const\s+", "", t.get_canonical().spelling)


def _plain(n): return re.sub(r"^topstack_|(?:_\d+|_loop)?_?\d*$", "", n)


def _show(p):
    return " + ".join("*".join([str(v)] * (v != 1 or not k) + list(k)) for k, v in p.items()) or "0"


class Attempt:
    """The rewrite of one loop. Raises No with the reason it stays."""
    def __init__(self, path, flags, at, notes, certified):
        self.f = f = Finder(path, flags); self.u, self.src, self.path = f.u, f.src, path
        self.c, self.certified = clauses(notes), certified
        for w in ("ordered", "lastprivate", "linear", "copyin", "if", "firstprivate"):
            if w in self.c and w != "firstprivate": raise No(f"`{w}` has no equal")
        self.private = {x.strip() for l in self.c.get("private", []) for x in l.split(",")}
        self.sums = {}
        for r in self.c.get("reduction", []):
            m = re.fullmatch(r"\s*([^:\s]+)\s*:\s*(.*)", r, re.S)
            for x in (m[2].split(",") if m else []): self.sums[x.strip()] = m[1]
        self.find(at)

    # the loops, one in the other
    def find(self, at):
        best = None
        for c, _ in _walk(self.u.tu.cursor):
            if c.kind != K.COMPOUND_STMT or not _mine(c, self.path) or not (c.extent.start.offset < at < c.extent.end.offset): continue
            if best is None or c.extent.start.offset > best.extent.start.offset: best = c
        if best is None: raise No("the loop is not there any more")
        self.block = best; ks = _kids(best)
        i = next((n for n, k in enumerate(ks) if k.extent.start.offset >= at), None)
        lo = None
        while i is not None and i < len(ks):
            lo = self.f.loop(ks, i, {})
            if lo is not None or ks[i].kind in LOOPS: break
            i += 1
        if lo is None: raise No("its steps aren't counted as `i = a; i < b; i++`")
        self.fn = self.u.fn(best); here = {y.spelling for k in (lo.first, lo.node) for y, _ in _walk(k) if y.kind == K.DECL_REF_EXPR} | {lo.var.spelling}
        def now(p):              # `all`, now `multiply_all`
            q = [h for h in here if h.endswith("_" + p)]; return q[0] if p not in here and len(q) == 1 else p
        self.private = {now(p) for p in self.private}; self.sums = {now(p): k for p, k in self.sums.items()}
        self.nest = [lo]
        while True:
            b = self.nest[-1].body
            nxt = self.f.loop(b, 0, {}) if b else None
            used = 1 if nxt is not None and nxt.first.kind == K.FOR_STMT and nxt.node.extent == nxt.first.extent else 2
            if nxt is None or len(b) != used: break
            self.nest.append(nxt)
        m = re.search(r"\d+", (self.c.get("collapse") or [""])[0])           # collapse(2): the second counter is each step's own as well
        self.private |= {x.var.spelling for x in self.nest[1:int(m[0]) if m else 1]}

    def inside(self, d, body): return body[0].extent.start.offset <= d.extent.start.offset < body[-1].extent.end.offset

    # what a body does
    def study(self, depth):
        nest = self.nest[:depth]; body = nest[-1].body
        if not body: raise No("it does nothing")
        self.body, self.vars = body, {x.var.hash: x for x in nest}
        env, changed = {}, {}
        nodes = [(x, p) for s in body for x, p in _walk(s, )]
        for x, _ in nodes:
            if x.kind in (K.BREAK_STMT, K.CONTINUE_STMT) and not self.in_inner_loop(x, body): raise No("it leaves a step early (`break` or `continue`)")
            if x.kind in (K.RETURN_STMT, K.GOTO_STMT): raise No("it leaves the loop from inside")
        for x, _ in nodes:
            d = self.f.target(x)
            if d is not None: changed.setdefault(d.hash, []).append(x)
        # `int k = i * cols + j;`, or a variable set once at the start
        for x, _ in nodes:
            if x.kind == K.VAR_DECL and x.hash not in changed and _scalar(x.type) and _kids(x) and x.type.get_canonical().kind not in (TK.DOUBLE, TK.FLOAT):
                p = self.f.poly(_kids(x)[-1], env)
                if p is not None: env[x.hash] = p
            if x.kind == K.BINARY_OPERATOR and any(x.extent == s.extent for s in body):
                d = self.f.target(x)
                if d is not None and len(changed.get(d.hash, [])) == 1 and d.hash not in self.vars and d.type.get_canonical().kind not in (TK.DOUBLE, TK.FLOAT):
                    p = self.f.poly(_kids(x)[1], env)
                    if p is not None: env[d.hash] = p
        self.env = env
        self.outs, self.own, self.total = {}, {}, []       # buffer text -> [(the element, the statement)];  private variables;  sum += e
        for x, _ in nodes:
            l = self.f.lhs(x)
            if l is None: continue
            l = _strip(l); e = l
            while e.kind == K.MEMBER_REF_EXPR and _kids(e) and _strip(_kids(e)[0]).type.get_canonical().kind != TK.POINTER: e = _strip(_kids(e)[0])
            if e.kind == K.DECL_REF_EXPR and e.referenced is not None:
                d = e.referenced
                if self.inside(d, body): continue
                if d.hash in self.vars: raise No(f"it changes its counter `{d.spelling}`")
                n = d.spelling
                if n in self.sums: self.total.append((x, d)); continue
                if self.u.fn(d) is None or not (_plain(n) in {_plain(p) for p in self.private} or n in self.private):
                    raise No(f"its steps share `{n}` and write it (if each should have its own, declare `{n}` inside the loop)")
                self.own.setdefault(d.hash, d); continue
            if e.kind == K.ARRAY_SUBSCRIPT_EXPR or e.kind == K.CALL_EXPR and e.spelling == "operator[]":
                base = _strip(_kids(e)[0] if e.kind == K.ARRAY_SUBSCRIPT_EXPR else list(e.get_arguments())[0])
                root = base
                while root.kind == K.MEMBER_REF_EXPR and _kids(root): root = _strip(_kids(root)[0])
                if root.kind == K.DECL_REF_EXPR and root.referenced is not None and self.inside(root.referenced, body): continue
                if base.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR): raise No(f"`{self.u.text(e)}` is not an element of one buffer")
                if self.u.text(x).lstrip().startswith("&"): raise No(f"it takes the address of `{self.u.text(e)}`")
                self.outs.setdefault(self.u.text(base), []).append((e, base, x)); continue
            raise No(f"it writes `{self.u.text(l)}`, which other steps may reach too")

    def in_inner_loop(self, x, body):
        p = self.u.parent.get(nid(x)); lo, hi = body[0].extent.start.offset, body[-1].extent.end.offset
        while p is not None and lo <= p.extent.start.offset and p.extent.end.offset <= hi:
            if p.kind in LOOPS or p.kind == K.SWITCH_STMT and x.kind == K.BREAK_STMT: return True
            p = self.u.parent.get(nid(p))
        return False

    def index_of(self, e): return _kids(e)[1] if e.kind == K.ARRAY_SUBSCRIPT_EXPR else list(e.get_arguments())[1]

    def run(self):
        """[(from, to, text)], and what the loop became."""
        self.study(1)
        if self.sums:
            if self.outs or not self.total: raise No("it has a reduction and writes a buffer too" if self.outs else "the reduction's variable is not a plain `x += ...`")
            return self.summed()
        if not self.outs: raise No("it writes no buffer" + (", so each step only prints or calls something" if any(x.kind == K.CALL_EXPR for s in self.body for x, _ in _walk(s)) else ""))
        depth = 1
        names = [self.f.name(x.var) for x in self.nest]
        if len(self.nest) > 1:                    # `k = i * cols + j;` in the inner loop: what k is, only the inner loop's body says
            try: self.study(len(self.nest))
            except No: self.study(1)
        for es in self.outs.values():
            for e, _, _ in es:
                p = self.f.poly(self.index_of(e), self.env)
                if p is None: raise No(f"which element it writes is not plain from the counters: `{self.u.text(e)}`")
                for n, v in enumerate(names):
                    if any(v in k for k in p): depth = max(depth, n + 1)
        if depth > 1 or len(self.nest) > 1: self.study(depth)
        self.names = names[:depth]
        self.shape()
        return self.spread()

    # which element belongs to which step
    def shape(self):
        want = None
        for t, es in self.outs.items():
            for e, _, _ in es:
                p = self.f.poly(self.index_of(e), self.env)
                if p is None: raise No(f"which element it writes is not plain from the counters: `{self.u.text(e)}`")
                if any(n not in self.names and self.changes(n) for k in p for n in k): raise No(f"which element it writes depends on something the loop changes: `{self.u.text(e)}`")
                if want is None: want, first = p, e
                elif p != want: raise No(f"a step writes more than one place: `{self.u.text(first)}` and `{self.u.text(e)}`")
        co = []
        rest = Poly(want)
        for v in self.names:
            c = Poly()
            for k in list(rest):
                if v in k:
                    q = list(k); q.remove(v)
                    if v in q or any(n in q for n in self.names): raise No(f"which element it writes is not plain from the counters: `{self.u.text(first)}`")
                    c[tuple(q)] = rest.pop(k)
            co.append(c)
        if any(not c for c in co):
            if co[0]: raise No(f"it comes back to the same element in an inner loop, `{self.u.text(first)}`: add up in a local, and write the element once")
            if rest.number() is None: raise No(f"two steps could write the same element, `{self.u.text(first)}`: which one depends on the data")
            raise No(f"several steps write the same element, `{self.u.text(first)}`: a race")
        if co[-1].number() != 1: raise No(f"it doesn't write every element: `{self.u.text(first)}`")
        self.offset = rest
        if len(self.names) == 1 and rest and rest.number() is None: raise No(f"it writes one part of a buffer, `{self.u.text(first)}`: parallel_for goes over all of it")
        if len(self.names) > 1 and rest: raise No(f"which element it writes is not plain from the counters: `{self.u.text(first)}`")
        # the length of a row at each level: how far the counter before it steps
        self.row = []
        for a, b in zip(co, co[1:]):
            na, nb = a.number(), b.number()
            if na is not None and nb:
                if na % nb: raise No("the rows overlap")
                self.row.append(Poly({(): na // nb}))
            elif nb == 1 and len(a) == 1 and len(next(iter(a))) == 1 and next(iter(a.values())) == 1 and len(self.names) == 2: self.row.append(a)
            else: raise No(f"which element it writes is not plain from the counters: `{self.u.text(first)}`")
        for lo, r in zip(self.nest[1:], self.row):
            s, gap = lo.start.number(), r + lo.end.scaled(-1)
            if s is None or s < 0 or gap.number() is None or gap.number() < 0:
                raise No(f"it isn't plain that `{lo.var.spelling}` stays inside a row: it goes up to {_show(lo.end)}, and a row has {_show(r)}")
        for lo in self.nest[:len(self.names)]:
            for k in [*lo.start, *lo.end]:
                for n in k:
                    if n in names_of(self.nest[:len(self.names)]) or self.changes(n): raise No(f"its bounds change while it runs (`{n}`)")

    def changes(self, n):
        """The body writes a variable called n."""
        return any(d.spelling == n for d in self.own.values()) or n in self.sums or any(self.f.target(x) is not None and self.f.target(x).spelling == n for s in self.body for x, _ in _walk(s))

    # variables from outside that each step has for itself
    def own_ones(self):
        lines = []; lo, hi = self.body[0].extent.start.offset, self.body[-1].extent.end.offset
        a, b = self.nest[0].first.extent.start.offset, self.nest[0].node.extent.end.offset
        for d in self.own.values():
            uses = [x for x, _ in _walk(self.fn) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
            mine = [x for x in uses if lo <= x.extent.start.offset < hi]
            w = self.u.up(mine[0]); st = self.u.stmt(mine[0])
            if w is None or w.kind != K.BINARY_OPERATOR or self.u.op(w) != "=" or nid(_strip(_kids(w)[0])) != nid(mine[0]) or st is None or st.extent != w.extent: raise No(f"a step can read `{d.spelling}` before it sets it")
            blk = self.u.parent.get(nid(st))
            if blk.extent.start.offset >= lo and any(not (blk.extent.start.offset <= x.extent.start.offset < blk.extent.end.offset) for x in mine): raise No(f"a step can read `{d.spelling}` before it sets it")
            if self.read_later(uses, a, b): raise No(f"`{d.spelling}` is read after the loop, and no step is the last one")
            lines.append(f"{_place(d.type)} {d.spelling} = {'0.0' if d.type.get_canonical().kind in (TK.DOUBLE, TK.FLOAT) else 'false' if d.type.get_canonical().kind == TK.BOOL else '0' if _scalar(d.type) else '{}'};")
            if d.type.get_canonical().kind in (TK.FLOAT,): lines[-1] = lines[-1].replace("0.0", "0.0f")
        return lines

    def read_later(self, uses, a, b):
        """The first use after a..b, or in the next round of a loop around it, isn't one that sets it."""
        def sets(x):
            w = self.u.up(x); return w is not None and w.kind == K.BINARY_OPERATOR and self.u.op(w) == "=" and nid(_strip(_kids(w)[0])) == nid(x)
        after = [x for x in uses if x.extent.start.offset >= b]
        if after and not sets(after[0]): return True
        p = self.u.parent.get(nid(self.nest[0].node))
        while p is not None and p.kind not in cr_functions:
            if p.kind in LOOPS:
                r = [x for x in uses if p.extent.start.offset <= x.extent.start.offset < a]
                if r and not sets(r[0]): return True
            p = self.u.parent.get(nid(p))
        return False

    # what the task needs from outside
    def outside(self, skip):
        """[(text in the body, name, type, node)] of the variables and buffers from outside, and whether any is a global."""
        found, glob = {}, False
        for s in self.body:
            for x, p in _walk(s):
                if x.kind != K.DECL_REF_EXPR or x.referenced is None or x.referenced.kind not in (K.VAR_DECL, K.PARM_DECL): continue
                d = x.referenced
                if self.inside(d, self.body) or d.hash in self.vars or d.hash in self.own or any(a <= x.extent.start.offset < b for a, b in skip): continue
                top, t = x, d.type.get_canonical()
                q = self.u.up(x)
                while q is not None and q.kind == K.MEMBER_REF_EXPR and t.kind != TK.POINTER and q.referenced is not None and q.referenced.kind == K.FIELD_DECL:
                    top = q; t = q.type.get_canonical(); q = self.u.up(q)
                if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
                g = self.u.fn(d) is None
                if g and self.f.constant(d) is not None and d.type.is_const_qualified(): continue
                glob = glob or g
                txt = self.u.text(top)
                if t.kind == TK.CONSTANTARRAY: raise No(f"`{txt}` is a plain array, not a GrowBuf")
                found.setdefault(txt, []).append((top, t, d))
        return found, glob

    def pieces(self, edits, a, b):
        out = self.src[a:b]
        for x, y, t in sorted(set(edits), reverse=True):
            if a <= x and y <= b: out = out[:x - a] + t.encode() + out[y - a:]
        return out.decode(errors="replace")

    def spread(self):
        f, u = self.f, self.u
        own = self.own_ones()
        for x in self.nest[1:len(self.names)]:
            if not x.declared and not (x.var.spelling in self.private or _plain(x.var.spelling) in {_plain(p) for p in self.private} or "collapse" in self.c): raise No(f"every step writes the same `{x.var.spelling}`: a race, unless each step should have its own (then declare `{x.var.spelling}` inside the loop)")
        a, b = self.nest[0].first.extent.start.offset, self.nest[0].node.extent.end.offset
        order = list(self.outs)
        if len(order) > 3: raise No(f"it writes {len(order)} buffers, and would go over its data once for each: with their elements in one struct, one loop would do")
        made, heads = [], []
        ind = _indent_at(self.src, a)
        for t in order:
            drop, skip, self.now = [], [], t
            for o in order:
                for e, base, x in self.outs[o]:
                    if o != t:
                        st = u.stmt(x)
                        if st is None or st.extent != x.extent: raise No(f"it writes {len(order)} buffers in a way that can't be taken apart")
                        if any(y.kind == K.CALL_EXPR and y.spelling != "operator[]" and not SAFE_CALL.match(y.spelling or "") for y, _ in _walk(x)): raise No(f"it writes {len(order)} buffers and calls a function: taken apart, it would do the work twice")
                        drop.append((*whole(self.src, st), "")); skip.append((st.extent.start.offset, st.extent.end.offset))
            if len(order) > 1 and any(y.kind == K.CALL_EXPR and y.referenced is not None and _mine(y.referenced, self.path) for s in self.body for y, _ in _walk(s)): raise No(f"it writes {len(order)} buffers and calls a function: taken apart, it would do the work twice")
            if len(order) > 1: drop = self.empty_ifs(drop); drop += self.unneeded(drop); skip += [(p, q) for p, q, _ in drop]
            ed = list(drop)
            for s in self.body:                                  # every use of this step's element
                for x, _ in _walk(s):
                    if x.kind == K.ARRAY_SUBSCRIPT_EXPR or x.kind == K.CALL_EXPR and x.spelling == "operator[]" and len(list(x.get_arguments())) == 2:
                        base = _strip(_kids(x)[0] if x.kind == K.ARRAY_SUBSCRIPT_EXPR else list(x.get_arguments())[0]); bt = u.text(base)
                        if bt not in self.outs or any(p <= x.extent.start.offset < q for p, q in skip): continue
                        p = f.poly(self.index_of(x), self.env)
                        same = p == self.want_of(t)
                        if bt == t and same: ed.append((x.extent.start.offset, x.extent.end.offset, "topstack_slot")); skip.append((x.extent.start.offset, x.extent.end.offset))
                        elif bt == t:
                            gap = p + self.want_of(t).scaled(-1) if p is not None else None
                            if len(self.nest) == 1 and gap is not None and gap.number(): raise No(f"it reads `{u.text(x)}`, an element another step writes: a race")
                            raise No(f"it reads `{u.text(x)}` in the buffer it writes: a task can only see the element it is handed")
                        elif not (p == self.want_of(bt) and self.in_order(x, bt, order.index(bt) < order.index(t))): raise No(f"it reads `{u.text(x)}`, which it also writes, in a step that writes `{t}`")
            base = self.outs[t][0][1]; bt = base.type.get_canonical()
            if "topstack::GrowBuf<" not in bt.spelling: raise No(f"`{t}` is " + ("still a std::vector" if "vector<" in bt.spelling else "a plain array") + ", not a GrowBuf")
            ed += self.inside_tests(t, skip)
            found, glob = self.outside(skip)
            if t in found: raise No(f"it uses `{t}` as a whole while it writes it")
            T = re.search(r"GrowBuf<(.*)>", bt.spelling)[1]
            helper = glob or base.kind != K.DECL_REF_EXPR or u.fn(base.referenced) is None
            if not helper and base.referenced.type.kind == TK.LVALUEREFERENCE and not self.certified and any("GrowBuf<" + T + ">" in tt.spelling and dd.type.kind == TK.LVALUEREFERENCE for v in found.values() for _, tt, dd in v):
                raise No(f"`{t}` could be the same buffer as another one it reads: only a program that is certified rules that out")
            out, args, params = t, [], []
            if helper:
                out = "topstack_out"; args, params = [t], [f"topstack::GrowBuf<{T}>& topstack_out"]
                for txt, us in found.items():
                    n = self.param(txt)
                    top, tt, d = us[0]
                    if n != txt: ed += [(y.extent.start.offset, y.extent.end.offset, n) for y, _, _ in us]
                    ty = re.sub(r"^const\s+", "", tt.spelling)
                    params.append(f"const {ty}& {n}" if tt.kind == TK.RECORD else f"{ty}{'' if ty.endswith('*') else ' '}{n}"); args.append(txt)
                for lo in self.nest[:len(self.names)]:           # names in the bounds that the body itself doesn't use
                    for k in [*lo.start, *lo.end]:
                        for n in k:
                            if n != t + ".size()": self.bound(n, params, args)
                for r in self.row:
                    for k in r:
                        for n in k: self.bound(n, params, args)
            code = self.pieces(ed, *self.span())
            task = self.task(out, T, [l for l in own if re.search(rf"\b{re.escape(l.split(' = ')[0].split()[-1])}\b", code)], code, ind)
            if helper:
                name = self.new("topstack_loop")
                heads.append(f"static void {name}({', '.join(params)}) {{\n    {task.replace(chr(10) + ind, chr(10) + '    ')}\n}}\n\n"); made.append(f"{name}({', '.join(args)});")
            else: made.append(task)
        text = f"\n{ind}".join(made)
        ed = []
        keep = self.after()
        ed.append((a, b, (keep[0] + text + keep[1])))
        if heads: ed.append((self.fn.extent.start.offset, self.fn.extent.start.offset, "".join(heads)))
        return ed, f"parallel_for over {', '.join('`' + t + '`' for t in order)}"

    def inside_tests(self, t, skip):
        """`if (i < out.size())` around `out[i]`: a task is only handed elements that are there."""
        ed, want = [], self.want_of(t)
        for s in self.body:
            for x, _ in _walk(s):
                if x.kind != K.BINARY_OPERATOR or self.u.op(x) != "<" or any(p <= x.extent.start.offset < q for p, q in skip): continue
                l, z = _kids(x)
                if self.f.poly(z, self.env) != Poly({(t + ".size()",): 1}) or self.f.poly(l, self.env) != want: continue
                a, b = x.extent.start.offset, x.extent.end.offset; skip.append((a, b))
                q = self.u.up(x); st = q if q is not None and q.kind == K.IF_STMT else self.u.parent.get(nid(x))
                while st is not None and st.kind in (K.PAREN_EXPR, K.UNEXPOSED_EXPR): st = self.u.parent.get(nid(st))
                ks = _kids(st) if st is not None and st.kind == K.IF_STMT else []
                if len(ks) == 2 and _strip(ks[0]).extent == x.extent and ks[1].kind == K.COMPOUND_STMT:
                    c, d = ks[1].extent.start.offset, ks[1].extent.end.offset
                    m = re.compile(rb"\s*").match(self.src, c + 1); e = len(self.src[:d - 1].rstrip())
                    ed += [(st.extent.start.offset, max(c + 1, min(m.end(), e)), ""), (e, d, "")]
                    if not re.search(rb"[;}]$", self.src[:e]): ed.append((e, e, ";"))
                elif q is not None and q.kind == K.BINARY_OPERATOR and self.u.op(q) == "&&":
                    y, z = _kids(q); left = x.extent.end.offset <= z.extent.start.offset
                    ed.append((q.extent.start.offset, z.extent.start.offset, "") if left else (y.extent.end.offset, q.extent.end.offset, ""))
                else: ed.append((a, b, "true"))
        return ed

    def in_order(self, x, o, first):
        """x reads this step's element of o, and o has a parallel_for of its own, before this one (first) or after it: so all the writes must come before x, or after it."""
        a, b = x.extent.start.offset, x.extent.end.offset
        for e, _, w in self.outs[o]:
            p, q = w.extent.start.offset, w.extent.end.offset
            if not (q <= a if first else b <= p): return False
            up = self.u.parent.get(nid(w))
            while up is not None and up.extent.start.offset >= self.body[0].extent.start.offset and up.extent.end.offset <= self.body[-1].extent.end.offset:
                if up.kind in LOOPS and up.extent.start.offset <= a < up.extent.end.offset: return False
                up = self.u.parent.get(nid(up))
        return True

    def empty_ifs(self, drop):
        """An `if` with nothing left in it, and its else."""
        def dead(x):
            if any(p <= x.extent.start.offset and x.extent.end.offset <= q for p, q, _ in drop): return True
            if x.kind == K.COMPOUND_STMT: return all(dead(y) for y in _kids(x))
            if x.kind != K.IF_STMT: return False
            ks = _kids(x)
            return not any(y.kind == K.CALL_EXPR and not re.match(r"operator\[\]|size$", y.spelling or "") for y, _ in _walk(ks[0])) and self.f.target(_strip(ks[0])) is None and all(dead(y) for y in ks[1:])
        for s in self.body:
            for x, _ in _walk(s):
                a, b = x.extent.start.offset, x.extent.end.offset
                if x.kind == K.IF_STMT and not any(p <= a and b <= q for p, q, _ in drop) and dead(x): drop = [d for d in drop if not (a <= d[0] < b)] + [(a, b, "")]
        return drop

    def unneeded(self, drop):
        """Assignments to the step's own variables that nothing left in the step uses."""
        gone = [(p, q) for p, q, _ in drop]
        def live(o): return not any(p <= o < q for p, q in gone)
        sets, used = [], set()                    # [(from, to, the variable, what it reads)], and what the other statements read
        for s in self.body:
            if not live(s.extent.start.offset): continue
            x = _strip(s); d = self.f.target(x) if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) else _kids(s)[0] if s.kind == K.DECL_STMT and len(_kids(s)) == 1 else None
            reads = {y.referenced.hash for y, _ in _walk(s) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and live(y.extent.start.offset)}
            if d is not None and (d.hash in self.own or self.inside(d, self.body)) and not any(y.kind == K.CALL_EXPR and y.spelling != "operator[]" and not SAFE_CALL.match(y.spelling or "") for y, _ in _walk(s)): sets.append((*whole(self.src, s), d.hash, reads))
            else: used |= reads
        more = True
        while more:
            more = False
            for _, _, d, reads in sets:
                if d in used and not reads <= used: used |= reads; more = True
        return [(a, b, "") for a, b, d, _ in sets if d not in used]

    def want_of(self, t): return self.f.poly(self.index_of(self.outs[t][0][0]), self.env)

    def param(self, n):
        """The parameter's name; the verifier wants another one than a global's."""
        if n.endswith(".size()"): return self.param(n[:-7]) + ".size()"
        m = n.replace(".", "_"); tops = {c.spelling for c in _kids(self.u.tu.cursor) if c.kind == K.VAR_DECL and _mine(c, self.path)}
        while m in tops: m += "_in"
        return m

    def bound(self, n, params, args):
        n = n.removesuffix(".size()"); m = self.param(n)
        if any(re.search(rf"[ &*]{re.escape(m)}$", p) for p in params): return
        for x, _ in _walk(self.fn):
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and self.u.text(x) == n: params.append(f"const {_place(x.type)}& {m}" if x.type.get_canonical().kind == TK.RECORD else f"{_place(x.type)} {m}"); args.append(n); return
        raise No(f"`{n}` in its bounds was not found")

    def new(self, base):
        n = 1
        while f"{base}{n}".encode() in self.src or f"{base}{n}" in self.taken: n += 1
        self.taken.add(f"{base}{n}"); return f"{base}{n}"
    taken = set()

    def span(self):
        """The text of the body, from its first statement to where the counter's step begins."""
        a = self.body[0].extent.start.offset; b = self.body[-1].extent.end.offset
        m = re.compile(rb"\s*;").match(self.src, b); return a, m.end() if m else b

    def atom(self, n):
        t = self.param(n) if self.dotted else n; T = _place(self.nest[0].var.type)
        return f"static_cast<{T}>({t})" if n.endswith(".size()") and T != "unsigned long" else t

    def bounds_text(self, p): return re.sub(r"\+ -", "- ", " + ".join(" * ".join(([str(v)] if v != 1 or not k else []) + [self.atom(n) for n in k]) for k, v in sorted(p.items(), key=lambda q: not q[0])) or "0")
    dotted = False

    def counters(self):
        """The lines that say which step the element belongs to, and the test that there is one."""
        ls, tests = [], []
        lo = self.nest[0]; T = _place(lo.var.type)
        if len(self.names) == 1:
            off = self.bounds_text(self.offset.scaled(-1))
            at = "topstack_at" if T in ("unsigned long",) else f"static_cast<{T}>(topstack_at)"
            ls.append(f"{T} {lo.var.spelling} = {at}{'' if not self.offset else (' + ' if not off.startswith('-') else ' ') + off};".replace(" -", " - ") if self.offset else f"{T} {lo.var.spelling} = {at};")
        else:
            ts = {_place(x.var.type) for x in self.nest[:len(self.names)]}; W = ts.pop() if len(ts) == 1 else "int"       # (a buffer holds 2 GB at most: an int counts it)
            if ts and any("long" in _place(x.var.type) for x in self.nest[:len(self.names)]): raise No("its counters are of different sizes")
            ls.append("std::size_t topstack_t = topstack_at;" if W == "unsigned long" else f"{W} topstack_t = static_cast<{W}>(topstack_at);")
            rs = [self.bounds_text(r) for r in self.row]
            vs = self.nest[:len(self.names)]
            for r, p in zip(rs, self.row):
                if p.number() is None: tests.append(f"{r} > 0")
            inner = []
            for n in range(len(vs) - 1, 0, -1):
                inner.append(f"{_place(vs[n].var.type)} {vs[n].var.spelling} = topstack_t % {rs[n - 1]};"); inner.append(f"topstack_t = topstack_t / {rs[n - 1]};" if n > 1 else f"{_place(vs[0].var.type)} {vs[0].var.spelling} = topstack_t / {rs[0]};")
            self.zero = list(tests); tests = []; ls += inner
        for x in self.nest[:len(self.names)]:
            s = x.start.number()
            n = x.var.spelling
            if s is None or s > 0 or self.offset and x is lo: tests.append(f"{n} >= {self.bounds_text(x.start)}")
            if len(self.names) == 1 and not self.offset and x.end == Poly({(self.now + ".size()",): 1}): continue      # as many steps as elements
            tests.append(f"{n} < {self.bounds_text(x.end)}")
        return ls, tests
    zero, now = [], ""

    def task(self, out, T, own, code, ind):
        self.dotted = out == "topstack_out"
        self.zero = []
        ls, tests = self.counters()
        i1, i2 = ind + "    ", ind + "        "
        def body(i): return "".join(f"{i}{l}\n" for l in own) + self.tidy(code, i)
        t = f"topstack::parallel_for({out}, [&](std::size_t topstack_at, {T}& topstack_slot) {{\n"
        if self.zero:
            t += f"{i1}if ({' && '.join(self.zero)}) {{\n" + "".join(f"{i2}{l}\n" for l in ls) + f"{i2}if ({' && '.join(tests)}) {{\n{body(i2 + '    ')}{i2}}}\n{i1}}}\n"
        elif not tests:
            if len(ls) == 1 and not re.search(rf"\b{re.escape(self.names[0])}\b", code + " ".join(own)): ls = []
            t += "".join(f"{i1}{l}\n" for l in ls) + body(i1)
        else: t += "".join(f"{i1}{l}\n" for l in ls) + f"{i1}if ({' && '.join(tests)}) {{\n{body(i2)}{i1}}}\n"
        return t + f"{ind}}});"

    def tidy(self, code, ind):
        """The body's lines, moved to their new place."""
        old = _indent_at(self.src, self.body[0].extent.start.offset); ls = [l.rstrip() for l in code.strip().split("\n")]
        out = [ls[0]] + [l[len(old):] if l.startswith(old) else l.lstrip() for l in ls[1:]]
        return "".join(ind + l + "\n" for l in out if l.strip())

    def after(self):
        """The counters keep the values the ordinary loop leaves, where something reads them later."""
        before, tail = "", ""; ind = _indent_at(self.src, self.nest[0].first.extent.start.offset)
        a, b = self.nest[0].first.extent.start.offset, self.nest[0].node.extent.end.offset
        for n, x in enumerate(self.nest[:max(1, len(self.names))]):
            if x.declared and self.nest[0].first.kind == K.FOR_STMT: continue
            uses = [y for y, _ in _walk(self.fn) if y.kind == K.DECL_REF_EXPR and y.referenced is not None and y.referenced.hash == x.var.hash]
            out = [y for y in uses if not (a <= y.extent.start.offset < b)]
            if not out or not self.read_later(uses, a, b): continue
            if n: raise No(f"`{x.var.spelling}` is read after the loop, and no step is the last one")
            tail += f"\n{ind}{x.var.spelling} = {x.start_text};\n{ind}if ({x.var.spelling} < {x.end_text}) {{ {x.var.spelling} = {x.end_text}; }}"
            if x.declared: tail = tail.replace(f"\n{ind}{x.var.spelling} = {x.start_text};", ""); before = f"{_place(x.var.type)} {x.var.spelling} = {x.start_text};\n{ind}"
        return before, tail

    # reduction(+: total)
    def summed(self):
        lo = self.nest[0]; ds = {d.hash: d for _, d in self.total}
        self.names = [self.f.name(lo.var)]; self.offset, self.row = Poly(), []
        if len(ds) != 1: raise No("it adds up more than one total")
        d = next(iter(ds.values())); n = d.spelling
        if self.sums[n] != "+": raise No(f"a reduction with `{self.sums[n]}` has no equal")
        t = d.type.get_canonical()
        if t.kind in (TK.DOUBLE, TK.FLOAT): raise No(f"`{n}` is a sum of {t.spelling}s: added in another order, its last digits change")
        for x, _ in self.total:
            s = re.sub(r"\s+", "", self.u.text(x)); st = self.u.stmt(x)
            if not re.match(rf"{re.escape(n)}\+=|{re.escape(n)}={re.escape(n)}\+(?!\+)|{re.escape(n)}\+\+$|\+\+{re.escape(n)}$", s) or st is None or st.extent != x.extent: raise No(f"`{self.u.text(x)}` is not a plain `{n} += ...`")
        uses = [x for s in self.body for x, _ in _walk(s) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == d.hash]
        if len(uses) > sum(2 if re.match(rf"{re.escape(n)}={re.escape(n)}\+", re.sub(r"\s+", "", self.u.text(x))) else 1 for x, _ in self.total): raise No(f"it reads `{n}` while it is being added up")
        for k in [*lo.start, *lo.end]:
            for q in k:
                if self.changes(q): raise No(f"its bounds change while it runs (`{q}`)")
        own = self.own_ones(); s0 = lo.start.number()
        if s0 is None or s0 < 0: raise No(f"it starts at `{lo.start_text}`")
        found, glob = self.outside([(x.extent.start.offset, x.extent.end.offset) for x in uses])
        a, b = lo.first.extent.start.offset, lo.node.extent.end.offset; ind = _indent_at(self.src, a); T = _place(d.type); V = _place(lo.var.type)
        ed = [(x.extent.start.offset, x.extent.end.offset, "topstack_part") for x in uses]
        params, args = [], []
        if glob:
            self.dotted = True
            for txt, us in found.items():
                m = self.param(txt); tt = us[0][1]
                if m != txt: ed += [(y.extent.start.offset, y.extent.end.offset, m) for y, _, _ in us]
                ty = re.sub(r"^const\s+", "", tt.spelling); params.append(f"const {ty}& {m}" if tt.kind == TK.RECORD else f"{ty}{'' if ty.endswith('*') else ' '}{m}"); args.append(txt)
            for k in lo.end:
                for q in k: self.bound(q, params, args)
        code = self.pieces(ed, *self.span()); end = self.bounds_text(lo.end); i0 = "    " if glob else ind
        test = [f"{lo.var.spelling} >= {s0}"] if s0 else []
        name = self.new("topstack_sum"); size = self.new("topstack_count")
        def inner(i): return "".join(f"{i}{l}\n" for l in own) + self.tidy(code, i)
        n0 = lo.end.number()
        if n0 is not None and n0 >= 0: size = f"{n0}"
        call = (("" if n0 is not None and n0 >= 0 else f"std::size_t {size} = {end};\n{i0}" if V == "unsigned long" else f"int {size} = {end};\n{i0}if ({size} < 0) {{ {size} = 0; }}\n{i0}") + f"{T} {name} = topstack::parallel_sum({size if V == 'unsigned long' or size.isdigit() else f'static_cast<std::size_t>({size})'}, [&](std::size_t topstack_at) {{\n{i0}    {V} {lo.var.spelling} = {'topstack_at' if V == 'unsigned long' else f'static_cast<{V}>(topstack_at)'};\n"
                f"{i0}    {T} topstack_part = 0;\n" + (f"{i0}    if ({' && '.join(test)}) {{\n{inner(i0 + '        ')}{i0}    }}\n" if test else inner(i0 + "    ")) + f"{i0}    return topstack_part;\n{i0}}});")
        keep = self.after(); out = []
        if glob:
            fnn = self.new("topstack_loop")
            out.append((self.fn.extent.start.offset, self.fn.extent.start.offset, f"static {T} {fnn}({', '.join(params)}) {{\n    {call}\n    return {name};\n}}\n\n"))
            out.append((a, b, f"{keep[0]}{T} {name} = {fnn}({', '.join(args)});\n{ind}{n} = {n} + {name};{keep[1]}"))
        else: out.append((a, b, f"{keep[0]}{call}\n{ind}{n} = {n} + {name};{keep[1]}"))
        return out, f"parallel_sum into `{n}`"


cr_functions = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)
def names_of(nest): return {x.var.spelling for x in nest}


def whole(src, st):
    """The statement with its `;`."""
    a, b = st.extent.start.offset, st.extent.end.offset
    m = re.compile(rb"\s*;").match(src, b); return a, m.end() if m else b


# ---------------------------------------------------------------- local arrays the loops use
def local_buffers(path, flags, at):
    """`int a[1000];` in the function around the loop, only ever used as `a[i]`, becomes a GrowBuf of zeros: parallel_for writes buffers."""
    from array_rewrites import _uses, key, _zero
    u = Unit(path, flags)
    if u.errs: return 0
    src, ed = u.src, []
    fn = next((f for f in u.fns if f.extent.start.offset < at < f.extent.end.offset), None)
    if fn is None: return 0
    loop = next((x for x, _ in sorted(_walk(fn), key=lambda q: q[0].extent.start.offset) if x.kind in LOOPS and x.extent.start.offset > at), None)
    if loop is None: return 0
    used = {x.referenced.hash for x, _ in _walk(loop) if x.kind == K.DECL_REF_EXPR and x.referenced is not None}
    for v, p in _walk(fn):
        t = v.type.get_canonical() if v.kind == K.VAR_DECL else None
        if t is None or v.hash not in used or t.kind != TK.CONSTANTARRAY or not _scalar(t.element_type) or t.is_const_qualified() or p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: continue
        il = next((x for x in _kids(v) if x.kind == K.INIT_LIST_EXPR), None)
        vals = [u.text(x) for x in _kids(il)] if il is not None else []
        if any(x.kind == K.STRING_LITERAL for x in _kids(v)) or any(x.strip() not in ("0", "0.0", "false") for x in vals): continue
        ok = True
        for c, _ in _uses(u, {key(v)}):
            q = u.up(c); ok = ok and q is not None and q.kind == K.ARRAY_SUBSCRIPT_EXPR and nid(_strip(_kids(q)[0])) == nid(c)
        if not ok: continue
        T = re.sub(r"^const ", "", t.element_type.get_canonical().spelling); a, b = whole(src, p); ind = _indent_at(src, a); n = v.spelling
        k = f"topstack_k{at % 100000}_{len(ed)}"; r = cr._return_for(fn)
        ed.append((a, b, f"topstack::GrowBuf<{T}> {n};\n{ind}for (int {k} = 0; {k} < {t.element_count}; ++{k}) {{\n{ind}    if (!{n}.push({_zero(T)})) std::abort();\n{ind}}}"))
    if not ed: return 0
    for h in (b"<topstack/grow_buf.hpp>", b"<cstdlib>"):
        if b"#include " + h not in src: ed.append((0, 0, f"#include {h.decode()}\n"))
    _apply(path, src, ed)
    from array_rewrites import refused
    return 0 if refused(path, src, flags, "local_buffers") else len(ed)


# ---------------------------------------------------------------- the last step
def attempt(path, flags, certified, judge):
    """Rewrites the marked loops. judge(): None if the program as it stands is at least as good as it was (and its tasks keep apart), else the reason.
    [(line of the original, True or False, what)]."""
    text = path.read_text(errors="replace")
    marks = [(int(m[1]), m[2]) for m in MARK.finditer(text)]
    if not marks: return []
    out = []
    def place(line):
        t = path.read_text(errors="replace"); m = next((m for m in MARK.finditer(t) if int(m[1]) == line), None)
        return None if m is None else (len(t[:m.start()].encode()), len(t[:m.end()].encode()), m[2])
    def rewrite(line):
        at = place(line)
        if at is None: raise No("the loop is not there any more")
        local_buffers(path, flags, at[1] - 1); at = place(line)
        a = Attempt(path, flags, at[1] - 1, at[2], certified); ed, what = a.run()
        src = path.read_bytes(); ed.append((at[0], at[1], ""))
        for h in ("topstack/parallel.hpp",):
            if f"#include <{h}>".encode() not in src: ed.append((0, 0, f"#include <{h}>\n"))
        _apply(path, src, ed)
        # verifier/parallel.py checks a copy of the file with names like topstack_n5 of its own
        path.write_bytes(re.sub(rb"\b(topstack_[a-z]\d+)\b", rb"\1_", path.read_bytes()))
        e = cr._parse(path, flags)[1]
        if e: raise No(f"the rewritten loop does not compile ({e[0].spelling})")
        return what
    start = path.read_bytes(); first = []
    for line, _ in marks:
        was = path.read_bytes()
        try: first.append((line, rewrite(line)))
        except No as r: path.write_bytes(was); out.append((line, False, str(r)))
        except (AttributeError, IndexError, KeyError, StopIteration, TypeError, ValueError) as r: path.write_bytes(was); out.append((line, False, f"the tool could not follow it ({type(r).__name__})"))
    if first:
        why = judge()
        if why is None: out += [(l, True, w) for l, w in first]
        elif len(first) == 1: path.write_bytes(start); out.append((first[0][0], False, why))
        else:                                       # one at a time
            path.write_bytes(start)
            for line, _ in first:
                was = path.read_bytes()
                try: w = rewrite(line); why = judge()
                except No as r: why = str(r)
                if why is None: out.append((line, True, w))
                else: path.write_bytes(was); out.append((line, False, why))
    t = path.read_text(errors="replace"); path.write_text(MARK.sub("", t))
    return sorted(out)

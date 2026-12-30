"""V101: std::map and std::set never move what they hold; the vector that takes their place does,
whenever something is added or taken out. Two questions about a program, for any such container:
does a reference, an iterator or a loop into it outlive a change (`kept`), and which reads stand in
one expression with a change, so that they must read a copy (`reads_beside_a_change`).
"""
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _mine
from array_rewrites import nid, LOOPS

TK = cl.TypeKind
CHANGES = ("insert", "emplace", "try_emplace", "insert_or_assign", "emplace_hint", "erase", "swap", "extract", "merge")
ASSIGN = ("=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=")


def _peel(c):
    c = _strip(c)
    while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(c)) == 1: c = _strip(_kids(c)[0])
    return c


class Moves:
    """is_table(type): one of the containers that become a vector; is_place(type): an iterator into one."""
    def __init__(self, u, path, is_table, is_place):
        self.u, self.is_table, self.is_place = u, is_table, is_place
        self.nodes = [c for c, _ in _walk(u.tu.cursor) if _mine(c, path)]
        self.changers = set()                             # the program's own functions that change one
        while True:
            more = {h for h, f in u.defs.items() if h not in self.changers and any(self.table_of(c) is not None for c, _ in _walk(f))}
            if not more: break
            self.changers |= more
        self.changes = [c for c in self.nodes if self.table_of(c) is not None]

    def table_of(self, c):
        """What c changes: the container's text, "" when it cannot be told, None when c changes none."""
        if c.kind != K.CALL_EXPR: return None
        a = list(c.get_arguments())
        if c.spelling == "operator[]" and a and self.is_table(a[0].type):
            i = _peel(a[1])                               # m[p.first], with p an entry of m, adds nothing
            if i.kind == K.MEMBER_REF_EXPR and i.spelling == "first" and self.root(i) is not None and self.root(i)[1] == self.u.text(a[0]): return None
            return self.u.text(a[0])
        k = _kids(c)
        if k and _strip(k[0]).kind == K.MEMBER_REF_EXPR and _strip(k[0]).spelling in CHANGES:
            b = _kids(_strip(k[0]))
            if b and self.is_table(b[0].type): return self.u.text(b[0])
        if c.referenced is not None and c.referenced.canonical.hash in self.changers: return ""
        return None

    def root(self, c):
        """(the variable, the container it looks into) of an expression that reads through a kept place."""
        for x, _ in _walk(c):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL:
                t = self.looks_into(x.referenced)
                if t is not None: return x.referenced, t
        return None

    def looks_into(self, v):
        """The container that the variable v points or refers into, or None."""
        t = v.type.get_canonical(); par = self.u.parent.get(nid(v))
        while par is not None and par.kind == K.DECL_STMT: par = self.u.parent.get(nid(par))
        if par is not None and par.kind == K.CXX_FOR_RANGE_STMT:
            r = next((x for x in _kids(par)[:-1] if x.kind != K.VAR_DECL and self.is_table(x.type)), None)
            if r is not None and any(x.hash == v.hash for x in _kids(par)): return self.u.text(r)
        place = self.is_place(v.type)
        if not place and t.kind not in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE, TK.POINTER): return None
        for x, _ in _walk(v):
            if x.kind == K.CALL_EXPR:
                a = list(x.get_arguments())
                if x.spelling == "operator[]" and a and self.is_table(a[0].type): return self.u.text(a[0])
                k = _kids(x)
                if k and _strip(k[0]).kind == K.MEMBER_REF_EXPR and _kids(_strip(k[0])) and self.is_table(_kids(_strip(k[0]))[0].type):
                    if place or _strip(k[0]).spelling == "at": return self.u.text(_kids(_strip(k[0]))[0])
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL and x.referenced.hash != v.hash and (self.is_place(x.referenced.type) or x.referenced.type.kind == TK.LVALUEREFERENCE):
                r = self.looks_into(x.referenced)
                if r is not None: return r
        return "" if place else None

    def up_to(self, c, kinds):
        while c is not None and c.kind not in kinds: c = self.u.parent.get(nid(c))
        return c

    def whole(self, c):
        """The full expression c is part of."""
        while True:
            p = self.u.parent.get(nid(c))
            if p is None or not (p.kind.is_expression() or p.kind == K.VAR_DECL) or p.kind == K.LAMBDA_EXPR: return c
            if p.kind == K.VAR_DECL: return p
            c = p

    def apart(self, a, b):
        """a and b are in two branches of one if: never both, without a loop around it."""
        seen = {}; x = a
        while x is not None: seen[nid(x)] = x; x = self.u.parent.get(nid(x))
        prev, x = None, b
        while x is not None and nid(x) not in seen: prev, x = x, self.u.parent.get(nid(x))
        if x is None or x.kind != K.IF_STMT or prev is None: return False
        ks = _kids(x); inside = lambda k, y: k.extent.start.offset <= y.extent.start.offset and y.extent.end.offset <= k.extent.end.offset
        ia, ib = (next((i for i, k in enumerate(ks) if inside(k, y)), None) for y in (a, b))
        return None not in (ia, ib) and ia != ib and {ia, ib} <= {len(ks) - 1, len(ks) - 2} and len(ks) >= 3

    def leaves(self, g, end):
        """After g, the block it is in returns (or leaves the loop) before the offset `end`."""
        b = self.up_to(g, (K.COMPOUND_STMT,))
        return b is not None and b.extent.end.offset <= end and bool(_kids(b)) and _kids(b)[-1].kind in (K.RETURN_STMT,)

    def kept(self):
        """The first place kept over a change, in words, or None."""
        for v in (c for c in self.nodes if c.kind == K.VAR_DECL):
            t = self.looks_into(v)
            if t is None: continue
            home = self.u.parent.get(nid(v))
            while home is not None and home.kind == K.DECL_STMT: home = self.u.parent.get(nid(home))
            if home is None: continue
            f = self.u.fn(v); lo, hi = v.extent.end.offset, (f or home).extent.end.offset
            near = [g for g in self.changes if lo <= g.extent.start.offset < hi and (self.table_of(g) in ("", t) or not t)]
            if not near: continue
            if home.kind == K.CXX_FOR_RANGE_STMT:         # the loop itself goes on after the change, unless it is left
                b = _kids(home)[-1]
                if any(b.extent.start.offset <= g.extent.start.offset < b.extent.end.offset and not self.leaves(g, b.extent.end.offset) for g in near): return f"`{t}` changes inside a loop over it"
                continue
            uses, sets = [], []
            for x in self.nodes:
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == v.hash:
                    p = self.u.up(x); a = list(p.get_arguments()) if p is not None and p.kind == K.CALL_EXPR else []
                    if self.is_place(v.type) and (p is not None and p.kind == K.CALL_EXPR and p.spelling == "operator=" and a and _peel(a[0]).hash == x.hash): sets.append((p.extent.start.offset, p.extent.end.offset))
                    else: uses.append((x, self.whole(x)))
            for g in near:
                g0, g1 = g.extent.start.offset, g.extent.end.offset
                lp, loops = self.u.parent.get(nid(g)), []
                while lp is not None and lp.extent.start.offset > v.extent.start.offset or lp is not None and lp.kind in LOOPS and lp.extent.start.offset <= v.extent.start.offset and nid(lp) == nid(home):
                    if lp.kind in LOOPS: loops.append(lp)
                    lp = self.u.parent.get(nid(lp))
                for x, w in uses:
                    x0 = x.extent.start.offset
                    if g0 <= x0 < g1 and self.is_scalar_key(g, x): continue             # read before the change is made
                    after = w.extent.end.offset > g0 and (x0 > g0 or w.extent.start.offset <= g0 < w.extent.end.offset) and not self.apart(g, x) and not (x0 > g1 and self.leaves(g, x0))
                    if after and not any(g1 <= s1 <= x0 or s0 <= g0 < s1 for s0, s1 in sets): return f"`{v.spelling}` looks into `{t}` while it changes"
                    if any(l.extent.start.offset <= x0 < l.extent.end.offset for l in loops) and not self.leaves(g, max(l.extent.end.offset for l in loops)):
                        if not any(s1 <= x0 and any(l.extent.start.offset <= s0 for l in loops) for s0, s1 in sets) and not any(g1 <= s0 and s1 <= max(l.extent.end.offset for l in loops) and not self.apart(g, x) for s0, s1 in sets): return f"`{v.spelling}` looks into `{t}` while it changes"
        return None

    def is_scalar_key(self, g, x):
        p = x
        while p is not None and nid(p) != nid(g):
            if p.type.get_canonical().kind in (TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.SHORT, TK.USHORT, TK.BOOL, TK.FLOAT, TK.DOUBLE, TK.ENUM): return True
            p = self.u.parent.get(nid(p))
        return False

    def reads_beside_a_change(self):
        """The nids of the `m[k]` to read as a copy, and None; or the reason why that cannot be done."""
        out, groups = set(), {}
        for g in self.changes: groups.setdefault(nid(self.whole(g)), []).append(g)
        for gs in groups.values():
            w = self.whole(gs[0])
            for g in gs:
                if g.spelling != "operator[]": continue
                t = self.table_of(g)
                if not any(h is not g and self.table_of(h) in ("", t) for h in gs): continue
                how = self.use_of(g)
                if how == "read" and not (w.kind == K.VAR_DECL and w.type.get_canonical().kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE, TK.POINTER)): out.add(nid(g))
                elif how != "put": return out, f"`{self.u.text(g)}` is changed in an expression that changes `{t}` again"
        return out, None

    def use_of(self, g):
        """put: `m[k] = v;`, whose helper takes both first. read: only the value is wanted. None: anything else."""
        x, p = g, self.u.parent.get(nid(g))
        while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): x, p = p, self.u.parent.get(nid(p))
        if p is None: return None
        first = lambda ks: bool(ks) and ks[0].extent.start.offset <= g.extent.start.offset < ks[0].extent.end.offset
        if p.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR):
            op = self.u.op(p)
            if op not in ASSIGN and p.kind == K.BINARY_OPERATOR or not first(_kids(p)): return "read"
            return "put" if op == "=" and self.u.is_stmt(p) else None
        if p.kind == K.CALL_EXPR and p.spelling.startswith("operator"):
            a = list(p.get_arguments()); op = p.spelling[8:]
            if op in ASSIGN and not (op in ("<<=", ">>=") and False):
                if not first(a): return "read"
                return "put" if op == "=" and self.u.is_stmt(p) else None
            return "read" if op in ("+", "-", "==", "!=", "<", ">", "<=", ">=", "<=>") or op == "<<" and not first(a) or op == "[]" and not first(a) else None
        if p.kind == K.CALL_EXPR and p.referenced is not None:
            if p.spelling in ("max", "min", "printf", "snprintf", "to_string", "make_pair", "emplace", "emplace_back", "push_back", "insert", "abs") and p.referenced.canonical.hash not in self.u.defs: return "read"
            for a, q in zip(p.get_arguments(), p.referenced.get_arguments() if p.referenced.kind != K.CXX_CONVERSION else []):
                if a.extent.start.offset <= g.extent.start.offset and g.extent.end.offset <= a.extent.end.offset:
                    t = q.type.get_canonical()
                    return "read" if t.kind != TK.LVALUEREFERENCE and t.kind != TK.RVALUEREFERENCE or t.get_pointee().is_const_qualified() else None
            return "read" if p.type.get_canonical().kind != TK.LVALUEREFERENCE and g.type.get_canonical().kind != TK.RECORD else None
        if p.kind in (K.RETURN_STMT,):
            f = self.u.fn(p); return "read" if f is not None and f.result_type.get_canonical().kind not in (TK.LVALUEREFERENCE, TK.POINTER) else None
        if p.kind in (K.VAR_DECL, K.ARRAY_SUBSCRIPT_EXPR, K.CONDITIONAL_OPERATOR, K.INIT_LIST_EXPR, K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.IF_STMT, K.WHILE_STMT, K.MEMBER_REF_EXPR): 
            return "read" if p.kind != K.MEMBER_REF_EXPR or self.member_read(p) else None
        if p.kind == K.UNARY_OPERATOR: return "read" if self.u.text(p).strip()[:1] in "-!~+" and not self.u.text(p).strip()[:2] in ("++", "--") and not self.u.text(p).strip()[-2:] in ("++", "--") else None
        return None

    def member_read(self, m):
        """`m[k].x`, read; not a call of a member and not assigned."""
        if m.referenced is None or m.referenced.kind != K.FIELD_DECL: return False
        p = self.u.up(m)
        if p is None: return False
        if p.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or p.kind == K.BINARY_OPERATOR and self.u.op(p) == "=" or p.kind == K.CALL_EXPR and p.spelling[8:] in ASSIGN and p.spelling.startswith("operator"):
            k = _kids(p)[0]
            if p.kind == K.CALL_EXPR: k = list(p.get_arguments())[0]
            return not (k.extent.start.offset <= m.extent.start.offset < k.extent.end.offset)
        return p.kind in (K.BINARY_OPERATOR, K.VAR_DECL, K.RETURN_STMT, K.CONDITIONAL_OPERATOR)

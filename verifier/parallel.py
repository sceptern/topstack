"""V80: certifies topstack::parallel_for, parallel_sum and update_all (topstack/parallel.hpp).

TRUSTED. Two things make a parallel loop safe, and each is checked where it is easy:

1. **The ordinary loop is safe.** The file is certified with every parallel call replaced by the loop it stands for, and its body by a
   function (rewrite). The checker, the provers and the comparator see nothing new, and the copy is not compiled: the original is.
2. **The tasks can't tell that they run at once.** What a task may touch is one line through memory. Older than the call: read only.
   Made by the task itself: its own. The one exception is the piece it was handed. Rules below refuse everything else.

With 2, no step of one task writes what a step of another reads or writes, so any interleaving of the tasks does what running them one
after another does, and faults only if that does: proofs/Parallel.v (`interleaving_is_sequential`, `never_faults`). So 1 is enough.

The rules, for the body and every function of the file it can call:

- R1  A variable from outside the body is only read, and so is the index. `out` itself can't be named in the body of parallel_for, or
      `items` in update_all's second function: other tasks are writing them.
- R2  An object reached through a pointer is only read if anything from outside, or a slot, can lead to an object of its type: the walk
      follows fields, links and buffers. If nothing outside leads to a Node, every Node a task sees is one it made. V84: an object may
      also be written through a variable that only ever holds what this task made (Fresh).
- R3  Reading is recognized, everything else counts as writing: an expression for a shared object must end in a copy of its value, a
      const reference or a const method.
      A slot is written, so nothing from outside may lead to its type, or to a struct that lies inside it (parts).
- R4  Only the file's own functions, TopStack's containers and Scopes, std::abort and <cmath> can be called; no globals that can
      change, no function pointers, no fail, no Escape, no Str.
- R5  What a task makes with `make` outside a Scope of its own is the caller's Scope's, as in the loop (V84). heap_new's objects end with
      the task, so they need a Scope opened first in the body.
- R6  `out` is not also reachable under another name: see `aliases`.
- R7  A Ref, Ref16 or Link8 is only pointed at an object this task made (V84): a worker makes things on another stack than the caller, and
      such a link can't leave its stack. In the loop of step 1 both would be on one stack, so step 1 can't see it. For the same reason,
      ordinary code can't point such a link of a type whose objects tasks keep: see `keeps`.
- R8  An object that stays has no destructor: in the loop they would run in another order.
"""
from __future__ import annotations
import bisect
import re
import tempfile
from pathlib import Path
from clang import cindex as cl
import slot_arrays
from clangutil import is_scope, system_includes

K, TK = cl.CursorKind, cl.TypeKind
CALLS = ("parallel_for", "parallel_sum", "update_all")
WORD = re.compile(r"\b(parallel_for|parallel_sum|update_all)\b|topstack/parallel\.hpp")
INTS = {TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT, TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.BOOL}
SCALARS = INTS | {TK.FLOAT, TK.DOUBLE}
LINKS = ("BasicRef", "BasicRef16", "BasicLink8")
MATH = {"sqrt", "sqrtf", "fabs", "fabsf", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "exp", "log", "log2", "log10", "pow", "floor", "ceil",
        "fmod", "sinf", "cosf", "expf", "logf", "powf", "floorf", "ceilf", "abort"}
BUFFER_READ, BUFFER_WRITE = {"size", "operator[]"}, {"push", "truncate", "clear"}


class Refused(Exception):
    def __init__(self, node, why): super().__init__(why); self.line = node.location.line; self.why = why


def kids(c): return list(c.get_children())


def walk(c, parents=()):
    yield c, parents
    for k in c.get_children(): yield from walk(k, (*parents, c))


def canon(t): return t.get_canonical()


def bare(t):
    """The type without references and const, spelled so that it can be written in the file."""
    t = canon(t)
    if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): t = canon(t.get_pointee())
    s = t.spelling.replace("(anonymous namespace)::", "").replace("(anonymous)::", "")
    return re.sub(r"^const\s+", "", s).strip()


def noref(t):
    t = canon(t)
    return canon(t.get_pointee()) if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t


def is_ref(t): return canon(t).kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE)


def topstack_name(t):
    """`GrowBuf` for a topstack::GrowBuf<..>, and so on; None for any other type."""
    d = noref(t).get_declaration()
    p = d.semantic_parent if d is not None else None
    return owner_name(d) if p is not None and p.kind == K.NAMESPACE and p.spelling == "topstack" else None


def owner_name(d):
    """V102 (TRUSTED): a class's name; BasicScope<Stack> is what the rules call `Scope`, any other BasicScope is not."""
    return "Scope" if d.spelling == "BasicScope" and is_scope(d.type) else d.spelling


def in_topstack(c):
    p = c.semantic_parent
    while p is not None and p.kind != K.TRANSLATION_UNIT:
        if p.kind == K.NAMESPACE and p.spelling == "topstack": return True
        p = p.semantic_parent
    return False


def parts(t):
    """The struct type t and the struct types held in it by value: fields, arrays and base structs, and theirs."""
    t = noref(t)
    if t.kind == TK.CONSTANTARRAY: return parts(t.element_type)
    if t.kind != TK.RECORD or topstack_name(t): return set()
    held = {t.spelling}
    for f in t.get_fields(): held |= parts(f.type)
    for k in kids(t.get_declaration()):
        if k.kind == K.CXX_BASE_SPECIFIER: held |= parts(k.type)
    return held


class Reach:
    """The struct types a value of some type can lead to: through fields, elements, links and pointers. R2."""
    def __init__(self): self.types: set[str] = set()

    def add(self, t, node):
        t = noref(t)
        if t.kind in SCALARS: return
        if t.kind == TK.POINTER:
            to = canon(t.get_pointee())
            if to.kind != TK.RECORD: raise Refused(node, f"a task can't share a `{t.spelling}`: only pointers to structs")
            return self.object(to, node)
        if t.kind == TK.CONSTANTARRAY: return self.add(t.element_type, node)
        if t.kind != TK.RECORD: raise Refused(node, f"a task can't share a value of type `{t.spelling}`")
        name = topstack_name(t)
        if name == "GrowBuf": return self.add(t.get_template_argument_type(0), node)
        if name in LINKS: return self.object(canon(t.get_template_argument_type(0)), node)
        if name is not None or t.get_declaration().location.is_in_system_header: raise Refused(node, f"a task can't share a `{bare(t)}`")
        self.fields(t, node)

    def object(self, t, node):
        if topstack_name(t): raise Refused(node, f"a task can't share a pointer to a `{bare(t)}`")
        if t.spelling in self.types: return
        self.types.add(t.spelling); self.fields(t, node)

    def fields(self, t, node):
        d = t.get_declaration()
        if any(k.kind == K.CXX_BASE_SPECIFIER for k in kids(d)): raise Refused(node, f"a task can't share a `{bare(t)}`: it has a base struct")
        for f in t.get_fields(): self.add(f.type, node)


class Fresh:
    """The pointer variables, and the functions, of a task that only ever give objects the task made itself (or null). Everything starts
    as fresh and is taken away until nothing changes: a value is fresh if it is make's or heap_new's, null, a fresh variable's, or what a
    fresh function returns. A field's never is: a new node can point to an old one."""
    def __init__(self, body):
        self.regions, self.vars, self.fns, self.values, self.returns = [(None, body.block)], {}, {}, {}, {}
        i = 0
        while i < len(self.regions):
            for x, _ in walk(self.regions[i][1]):
                f = x.referenced if x.kind == K.CALL_EXPR else None
                d = f.get_definition() if f is not None and not in_topstack(f) and body.mine(f) else None
                if d is not None and d.hash not in self.fns: self.fns[d.hash] = d; self.regions.append((d, d))
            i += 1
        def pointer(t): t = canon(t); return t.kind == TK.POINTER and canon(t.get_pointee()).kind == TK.RECORD
        for fn, c in self.regions:
            for x, ps in walk(c):
                if x.kind in (K.VAR_DECL, K.PARM_DECL) and pointer(x.type): self.vars[x.hash] = x; self.values.setdefault(x.hash, [])
        lost = set()
        for fn, c in self.regions:
            for x, ps in walk(c):
                up = ps[-1] if ps else None
                if x.kind == K.VAR_DECL and x.hash in self.vars:
                    init = [k for k in kids(x) if k.kind.is_expression()]
                    if init: self.values[x.hash].append(init[-1])
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in self.vars:
                    if up is None: lost.add(x.referenced.hash)
                    elif up.kind == K.BINARY_OPERATOR and kids(up)[0] == x and binary(up) == "=": self.values[x.referenced.hash].append(kids(up)[1])
                    elif up.kind == K.CALL_EXPR and up.referenced is not None and in_topstack(up.referenced) and up.referenced.spelling in ("make", "heap_new", "push"): pass     # they copy it
                    elif not (up.kind == K.UNEXPOSED_EXPR and not is_lvalue_cast(up)): lost.add(x.referenced.hash)      # its address, or a reference to it
                if x.kind == K.CALL_EXPR and x.referenced is not None:
                    d = x.referenced.get_definition() or x.referenced
                    if d.hash in self.fns:
                        ps_, args = [q for q in kids(d) if q.kind == K.PARM_DECL], list(x.get_arguments())
                        for n, q in enumerate(ps_):
                            if q.hash not in self.vars: continue
                            if n < len(args): self.values[q.hash].append(args[n])
                            else: lost.add(q.hash)
                if x.kind == K.RETURN_STMT and fn is not None and kids(x): self.returns.setdefault(fn.hash, []).append(kids(x)[0])
        self.lost = lost
        self.stale = set()                       # functions
        while True:
            a = {v for v in self.vars if v not in self.lost and not all(self.value(e) for e in self.values[v])}
            b = {f for f, d in self.fns.items() if f not in self.stale and not (pointer(d.result_type) and all(self.value(e) for e in self.returns.get(f, [])))}
            if not a and not b: break
            self.lost |= a; self.stale |= b

    def variable(self, d): return d is not None and d.hash in self.vars and d.hash not in self.lost

    def value(self, e):
        while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(e)) == 1: e = kids(e)[0]
        if e.kind == K.CXX_NULL_PTR_LITERAL_EXPR: return True
        if e.kind == K.DECL_REF_EXPR: return self.variable(e.referenced)
        if e.kind == K.CONDITIONAL_OPERATOR: return all(self.value(k) for k in kids(e)[1:])
        if e.kind == K.CALL_EXPR and e.referenced is not None:
            f = e.referenced
            if in_topstack(f): return f.spelling in ("make", "heap_new")
            d = f.get_definition()
            return d is not None and d.hash in self.fns and d.hash not in self.stale
        return False


def binary(x):
    """The operator of a binary expression: the first token after its left side."""
    a = kids(x)
    if len(a) != 2: return ""
    end = a[0].extent.end.offset
    return next((t.spelling for t in x.get_tokens() if t.extent.start.offset >= end), "")


def is_lvalue_cast(x):
    """An UNEXPOSED_EXPR that still names the variable itself (it doesn't read its value): its type is a reference, or const was added."""
    a = kids(x)
    return is_ref(x.type) or len(a) == 1 and canon(a[0].type).spelling != canon(x.type).spelling and canon(x.type).is_const_qualified()


def has_link(t, seen=None):
    seen = seen if seen is not None else set(); t = noref(t)
    if t.kind == TK.CONSTANTARRAY: return has_link(t.element_type, seen)
    if t.kind != TK.RECORD or t.spelling in seen: return False
    seen.add(t.spelling)
    return topstack_name(t) in LINKS or topstack_name(t) is None and any(has_link(f.type, seen) for f in t.get_fields())


def has_destructor(t, seen=None):
    seen = seen if seen is not None else set(); t = noref(t)
    if t.kind == TK.CONSTANTARRAY: return has_destructor(t.element_type, seen)
    if t.kind != TK.RECORD or t.spelling in seen: return False
    seen.add(t.spelling)
    if topstack_name(t) in LINKS: return False
    d = t.get_declaration()
    return topstack_name(t) is not None or any(k.kind == K.DESTRUCTOR for k in kids(d)) or any(k.kind == K.CXX_BASE_SPECIFIER and has_destructor(k.type, seen) for k in kids(d)) or any(has_destructor(f.type, seen) for f in t.get_fields())


def link_targets(t, seen=None):
    """The types that small links inside a t lead to."""
    seen = seen if seen is not None else set(); t = noref(t)
    if t.kind == TK.CONSTANTARRAY: return link_targets(t.element_type, seen)
    if t.kind != TK.RECORD or t.spelling in seen: return set()
    seen.add(t.spelling)
    if topstack_name(t) in LINKS: return {canon(t.get_template_argument_type(0)).spelling}
    return set().union(*(link_targets(f.type, seen) for f in t.get_fields())) if topstack_name(t) is None else set()


def null(e):
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(e)) == 1: e = kids(e)[0]
    return e.kind == K.CXX_NULL_PTR_LITERAL_EXPR


def keeps(tu, path, bodies):
    """R7 for ordinary code: two objects that tasks kept may be on different stacks, and on another than the caller's, so no small link of
    their type may be pointed at anything outside the tasks."""
    linked = {t for b in bodies for t in b.kept} | {t for b in bodies for x in b.kept.values() for t in link_targets(canon(canon(x.type).get_pointee()))}
    if not linked: return
    inside = [(b.a, b.b) for b in bodies]
    mine = lambda c: c.location.file is not None and c.location.file.name == str(path)
    fns = {d.hash: d for d, _ in walk(tu.cursor) if d.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE, K.CONVERSION_FUNCTION) and d.is_definition() and mine(d)}
    def outside(d): return [(x, ps) for x, ps in walk(d) if not any(a <= x.extent.start.offset < b for a, b in inside)]
    used = {}                                    # by code outside tasks: function -> functions it names
    for h, d in fns.items(): used[h] = {(x.referenced.get_definition() or x.referenced).hash for x, _ in outside(d) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.CALL_EXPR) and x.referenced is not None} & fns.keys()
    in_tasks = {h for b in bodies for h in b.fresh.fns}
    go = [h for h in fns if h not in in_tasks or fns[h].spelling in ("main", "topstack_main")]
    seen = set(go)
    while go:
        for f in used[go.pop()] - seen: seen.add(f); go.append(f)
    for h in seen:
        for x, _ in outside(fns[h]):
            if x.kind != K.CALL_EXPR or x.referenced is None: continue
            f, args = x.referenced, list(x.get_arguments())
            copied = [a for a in args if link_targets(a.type) & linked] if f.kind == K.CONSTRUCTOR or f.spelling in ("operator=", "make", "heap_new", "push") else []
            if any(noref(a.type).kind == TK.RECORD and topstack_name(a.type) is None for a in copied):
                raise Refused(x, "tasks keep objects that a Ref, Ref16 or Link8 in this struct can lead to, each on its worker's own stack, so the struct can't be copied")
            if not in_topstack(f): continue
            owner = owner_name(f.semantic_parent) if f.semantic_parent is not None else ""
            if owner in LINKS and (f.kind == K.CONSTRUCTOR or f.spelling == "operator="): to = args[0 if f.kind == K.CONSTRUCTOR else 1:]
            elif f.spelling in ("make", "heap_new") and canon(x.type).kind == TK.POINTER and canon(canon(x.type).get_pointee()).kind == TK.RECORD:
                to, ts = [], set()
                for q, a in zip(canon(canon(x.type).get_pointee()).get_fields(), args):
                    if topstack_name(q.type) in LINKS: to.append(a); ts.add(canon(noref(q.type).get_template_argument_type(0)).spelling)
                if ts & linked and not all(null(a) for a in to): target = min(ts & linked)
                else: continue
            else: continue
            if owner in LINKS: target = canon(noref(args[0].type if f.spelling == "operator=" else x.type).get_template_argument_type(0)).spelling
            if target in linked and not all(null(a) for a in to):
                raise Refused(x, f"tasks keep objects of type `{target}`, each on its worker's own stack, so a Ref, Ref16 or Link8 to one can't be set here: use a plain pointer for this link, or build the whole structure in one place")


class Body:
    """One lambda of a parallel call, checked against R1 to R5."""
    def __init__(self, tu, path, lam, own, banned, changes=None):
        self.tu, self.path, self.lam, self.changes = tu, path, lam, changes
        self.params = [c for c in kids(lam) if c.kind == K.PARM_DECL]
        self.block = next((c for c in kids(lam) if c.kind == K.COMPOUND_STMT), None)
        self.own = {p.hash for p in own}                             # the slot: written freely
        self.a, self.b = lam.extent.start.offset, lam.extent.end.offset
        self.captured, self.makes = {}, False
        head = next(iter(lam.get_tokens()), None)
        intro = "".join(t.spelling for t in lam.get_tokens())[:3]
        if self.block is None or head is None or not intro.startswith(("[&]", "[]")): raise Refused(lam, "write the function in place, with `[&]`: `[&](std::size_t i, int& slot) { ... }`")
        for m in kids(tu.cursor):
            if m.kind == K.MACRO_INSTANTIATION and self.mine(m) and self.a <= m.extent.start.offset < self.b: raise Refused(m, f"the macro `{m.spelling}` isn't supported inside a task")
        self.reach = Reach()
        for x, _ in walk(self.block):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL):
                d = x.referenced
                if self.inside(d) or d.hash in (p.hash for p in self.params): continue
                if d.hash == (banned.hash if banned is not None else None):
                    raise Refused(x, f"`{d.spelling}` can't be used here: other tasks are changing it at the same time" + ("" if changes or not own else f" (this task's own element is `{own[0].spelling}`)"))
                if d.semantic_parent is None or d.semantic_parent.kind in (K.NAMESPACE, K.TRANSLATION_UNIT): continue       # a global: R4
                self.captured.setdefault(d.hash, d)
            if x.kind == K.CXX_THIS_EXPR: raise Refused(x, "a task can't use the fields of `this`: give what it needs a name before the call")
        for d in self.captured.values(): self.reach.add(d.type, d)
        for p in own: self.slot(p)

    def slot(self, p):
        """What a slot holds from before leads to objects another slot may lead to as well."""
        r = Reach(); r.add(p.type, p); self.reach.types |= r.types
        t = noref(p.type)
        if t.kind == TK.RECORD:
            if topstack_name(t): raise Refused(p, f"an element that is a `{bare(t)}` can't be a slot: use numbers and plain structs")
            held = parts(t)                                          # the element, and the structs inside it: a pointer can lead to those too
            if (shared := sorted(held & self.reach.types)):
                raise Refused(p, f"something the tasks share can point at " + (f"an element of type `{bare(t)}`" if t.spelling in shared else f"a `{shared[0]}` inside an element of type `{bare(t)}`") + ", which another task may be changing")

    def inside(self, d): return d.extent.start.offset >= self.a and d.extent.end.offset <= self.b and self.mine(d)
    def mine(self, c): return c.location.file is not None and c.location.file.name == str(self.path)

    def check(self):
        self.seen, self.fresh = set(), Fresh(self)
        self.kept = {}                                               # types made that may stay, and where
        self.scoped = bool(kids(self.block)) and kids(self.block)[0].kind == K.DECL_STMT and topstack_name(kids(kids(self.block)[0])[0].type) == "Scope"
        self.region(self.block, True)
        if self.makes:
            top = kids(self.block)
            scope = next((s for s in top if s.kind == K.DECL_STMT and kids(s) and topstack_name(kids(s)[0].type) == "Scope"), None)
            if scope is None or scope.extent.start.offset > self.makes_at:
                raise Refused(self.block, "this task calls heap_new: open a `topstack::Scope` first in it, because its objects end with the task (what `make` makes can stay)")

    def region(self, block, top):
        for x, ps in walk(block):
            if x.kind == K.LAMBDA_EXPR: raise Refused(x, "a lambda inside a task isn't supported")
            if x.kind in (K.GOTO_STMT, K.CXX_THROW_EXPR, K.CXX_TRY_STMT, K.ASM_STMT, K.CXX_CONST_CAST_EXPR, K.CXX_REINTERPRET_CAST_EXPR, K.CXX_NEW_EXPR, K.CXX_DELETE_EXPR): raise Refused(x, "not supported inside a task")
            if x.kind == K.VAR_DECL:
                if x.storage_class in (cl.StorageClass.STATIC, cl.StorageClass.EXTERN) or x.tls_kind != cl.TLSKind.NONE: raise Refused(x, f"`{x.spelling}` is shared by every task: a variable of a task is an ordinary local one")
                if topstack_name(x.type) in ("Escape", "Str", "Scratch", "SafePtr", "Changes"): raise Refused(x, f"a `{bare(x.type)}` isn't supported inside a task")
            if x.kind == K.DECL_REF_EXPR: self.name(x, ps)
            if x.kind == K.CALL_EXPR: self.call(x, top)
            if self.through_pointer(x): self.only_read(x, ps, "other tasks can see this object")

    # R1 and R4: names
    def name(self, x, ps):
        d = x.referenced
        if d is None: raise Refused(x, "not understood inside a task")
        if d.kind == K.VAR_DECL and (d.semantic_parent is None or d.semantic_parent.kind in (K.NAMESPACE, K.TRANSLATION_UNIT, K.STRUCT_DECL, K.CLASS_DECL)):
            if not (d.type.is_const_qualified() and canon(d.type).kind in SCALARS): raise Refused(x, f"a task can't use the global `{d.spelling}`: only constants")
        elif d.hash in self.captured or (d.kind == K.PARM_DECL and d.hash in {p.hash for p in self.params} and d.hash not in self.own and not self.is_changes(d)):
            self.only_read(x, ps, f"`{d.spelling}` is from outside the task")

    def is_changes(self, d): return self.changes is not None and d.hash == self.changes.hash

    # R2: an object of a type that something shared can lead to
    def through_pointer(self, x):
        if x.kind == K.MEMBER_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.FIELD_DECL, K.CXX_METHOD, K.CONVERSION_FUNCTION):
            base = kids(x)
            if not base or self.made_here(base[0]): return False
            t = noref(base[0].type)
            if t.kind == TK.POINTER: t = canon(t.get_pointee())
            elif not self.by_reference(base[0]): return False
            return t.spelling.replace("const ", "") in self.reach.types
        if x.kind == K.UNARY_OPERATOR and self.op(x) == "*" and canon(x.type).kind == TK.RECORD: return not self.made_here(kids(x)[0]) and canon(x.type).spelling.replace("const ", "") in self.reach.types
        return False

    def made_here(self, b):
        """b is a pointer variable that only holds objects this task made."""
        while b.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(b)) == 1: b = kids(b)[0]
        return b.kind == K.DECL_REF_EXPR and self.fresh.variable(b.referenced)

    def by_reference(self, b):
        """b isn't plainly a local object of the task: a reference, an element, or what a link gives."""
        while b.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.MEMBER_REF_EXPR) and kids(b): b = kids(b)[0]
        if b.kind == K.DECL_REF_EXPR and b.referenced is not None: return is_ref(b.referenced.type) and b.referenced.hash not in self.own
        return True

    def op(self, x):
        ts = list(x.get_tokens())
        return ts[0].spelling if ts and ts[0].kind == cl.TokenKind.PUNCTUATION else ""

    # R3: the way up from a shared object must end in a read
    def only_read(self, x, ps, why):
        what = f"a task only reads what it didn't make: {why}"
        cur = x
        for p in reversed(ps):
            if p.kind == K.PAREN_EXPR: cur = p; continue
            if p.kind == K.UNEXPOSED_EXPR:
                # A copy of the value, or a const view of it. An array becomes a pointer here, so go on to the element.
                if canon(cur.type).kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY): cur = p; continue
                a, b = canon(cur.type), canon(p.type)
                if a.kind == TK.RECORD and not b.is_const_qualified() and a.spelling.replace("const ", "") != b.spelling.replace("const ", ""): raise Refused(x, what)
                if a.kind == TK.RECORD and not b.is_const_qualified(): cur = p; continue
                return
            if p.kind == K.MEMBER_REF_EXPR and p.referenced is not None:
                f = p.referenced
                if f.kind == K.FIELD_DECL:
                    if f.is_mutable_field(): raise Refused(x, what)
                    if canon(cur.type).kind == TK.POINTER: return    # the pointer was read; what it leads to is R2's
                    cur = p; continue
                if f.kind in (K.CXX_METHOD, K.CONVERSION_FUNCTION):
                    own = topstack_name(cur.type) or ""
                    if own == "GrowBuf" and f.spelling in BUFFER_READ or own in LINKS and (f.spelling in ("get", "operator->", "operator*") or f.kind == K.CONVERSION_FUNCTION): return
                    if f.is_const_method(): return
                    raise Refused(x, what)
            if p.kind == K.CALL_EXPR:
                f, args = p.referenced, list(p.get_arguments())
                own = topstack_name(cur.type) or ""
                if f is not None and args and args[0].hash == cur.hash and f.kind == K.CXX_METHOD and f.spelling.startswith("operator"):
                    if own == "GrowBuf" and f.spelling == "operator[]": cur = p; continue
                    if own in LINKS and f.spelling in ("operator->", "operator*"): return
                    if f.is_const_method(): return
                    raise Refused(x, what)
                if f is not None and own in LINKS and f.spelling == "operator==": return
                if f is not None and in_topstack(f) and f.spelling in ("push", "make", "heap_new"):
                    # They pass their arguments on to the new object. Without a constructor written by hand it copies them.
                    e = canon(canon(f.result_type).get_pointee()) if canon(f.result_type).kind == TK.POINTER else None
                    if e is not None and (e.kind != TK.RECORD or not any(k.kind in (K.CONSTRUCTOR, K.CXX_BASE_SPECIFIER) for k in kids(e.get_declaration()))): return
                if f is not None and f.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR):
                    for a, q in zip(args, f.get_arguments()):
                        if a.hash == cur.hash and is_ref(q.type) and noref(q.type).is_const_qualified(): return
                raise Refused(x, what)
            if p.kind == K.INIT_LIST_EXPR and canon(cur.type).kind in SCALARS | {TK.POINTER}:
                t = canon(p.type)                # a value goes into a field, unless a field is a reference
                if t.kind == TK.CONSTANTARRAY or t.kind == TK.RECORD and not any(is_ref(q.type) for q in t.get_fields()): return
                raise Refused(x, what)
            if p.kind == K.ARRAY_SUBSCRIPT_EXPR and kids(p) and kids(p)[0].extent == cur.extent: cur = p; continue
            if p.kind == K.CXX_FOR_RANGE_STMT:
                v = next((k for k in kids(p) if k.kind == K.VAR_DECL), None)
                if v is not None and (not is_ref(v.type) or noref(v.type).is_const_qualified()): return
                raise Refused(x, what)
            if p.kind == K.VAR_DECL and is_ref(p.type) and noref(p.type).is_const_qualified(): return
            raise Refused(x, what)
        raise Refused(x, what)

    # R7
    def link_to(self, x, a):
        if not self.fresh.value(a): raise Refused(x, "a Ref, Ref16 or Link8 can only point to an object this task made with `make`, given by a variable: older ones are on another stack. Use a plain pointer for this link")

    # R4 and R5: calls
    def call(self, x, top):
        f = x.referenced
        if f is None:
            if self.changes is not None and kids(x) and any(y.kind == K.DECL_REF_EXPR and y.referenced is not None and self.is_changes(y.referenced) for y, _ in walk(kids(x)[0])): return
            raise Refused(x, "this call isn't understood inside a task")
        if self.is_changes(f) or f.semantic_parent is not None and f.semantic_parent.spelling == "Changes" and in_topstack(f): return
        if in_topstack(f):
            owner = owner_name(f.semantic_parent) if f.semantic_parent is not None else ""
            if f.spelling == "make":
                if any(has_link(a.type) for a in x.get_arguments()): raise Refused(x, "a task can't copy an object with a Ref, Ref16 or Link8 in it: the link may lead to another stack. Give make the fields: `make<T>(a, b)`")
                made = canon(canon(x.type).get_pointee())
                if not self.scoped:
                    self.kept.setdefault(made.spelling, x)
                    if made.kind == TK.RECORD and not made.is_pod() and has_destructor(made): raise Refused(x, f"a `{bare(made)}` has a destructor, so it can't stay after the task yet: open a `topstack::Scope` first in the task")
                for q, a in zip(made.get_fields(), x.get_arguments()):
                    if topstack_name(q.type) in LINKS: self.link_to(x, a)
                return
            if f.spelling == "heap_new":
                if not self.makes: self.makes_at = x.extent.start.offset if top else self.calling       # the walk goes in the order of the text
                self.makes = True; return
            if owner in LINKS and (f.kind == K.CONSTRUCTOR or f.spelling == "operator="):
                for a in list(x.get_arguments())[0 if f.kind == K.CONSTRUCTOR else 1:]: self.link_to(x, a)
                return
            if f.kind in (K.CONSTRUCTOR, K.DESTRUCTOR) and owner in ("Scope", "GrowBuf"): return
            if owner == "GrowBuf" and f.spelling in BUFFER_READ | BUFFER_WRITE: return
            if owner in LINKS or f.spelling == "operator==": return
            raise Refused(x, f"`{f.spelling}` isn't supported inside a task")
        if (f.kind == K.CONSTRUCTOR or f.spelling == "operator=") and f.semantic_parent is not None and has_link(f.semantic_parent.type) and any(noref(a.type).kind == TK.RECORD for a in x.get_arguments()):
            raise Refused(x, f"a task can't copy a `{f.semantic_parent.spelling}`: its links may lead to another stack")
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.CONVERSION_FUNCTION): raise Refused(x, "a task can only call a function by its name")
        if self.mine(f):
            d = f.get_definition()
            if d is None: raise Refused(x, f"`{f.spelling}` has no body here, so what it writes isn't known")
            if d.kind == K.CXX_METHOD and d.is_virtual_method(): raise Refused(x, "a virtual call inside a task isn't supported")
            if d.hash in self.seen: return
            self.seen.add(d.hash)
            if top: self.calling = x.extent.start.offset
            own, self.own = self.own, set()
            params, self.params = self.params, []
            for c in kids(d):
                if c.kind in (K.COMPOUND_STMT, K.CXX_FOR_RANGE_STMT) or c.kind not in (K.PARM_DECL, K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF): self.region(c, False)
            self.own, self.params = own, params
            return
        if f.kind in (K.CONSTRUCTOR, K.DESTRUCTOR) and f.semantic_parent is not None and self.mine(f.semantic_parent): return           # an implicit one: copies fields
        if f.spelling in MATH and (f.location.file is None or f.location.is_in_system_header): return
        raise Refused(x, f"a task can't call `{f.spelling}`: only functions of this file, TopStack's containers and <cmath>")


def aliases(out, body, node):
    """R6. `out` is a local buffer or a parameter. Another captured name for the same buffer would let a task read what others write."""
    def reference(d): return is_ref(d.type)
    if out.kind == K.VAR_DECL and reference(out): raise Refused(node, f"`{out.spelling}` is another name for a buffer: use the buffer itself")
    t = bare(out.type)
    for d in body.captured.values():
        if topstack_name(d.type) == "GrowBuf" and bare(d.type) == t and reference(d) and (reference(out) or d.kind == K.VAR_DECL):
            raise Refused(node, f"`{d.spelling}` could be the same buffer as `{out.spelling}`: make one of them a local buffer of this function")
        if noref(d.type).kind == TK.RECORD and topstack_name(d.type) is None or noref(d.type).kind == TK.POINTER:
            if reference(out) and has_buffer(d.type, t, set()): raise Refused(node, f"`{d.spelling}` could hold the buffer `{out.spelling}`")


def has_buffer(t, want, seen):
    t = noref(t)
    if t.kind == TK.POINTER: t = canon(t.get_pointee())
    if t.kind != TK.RECORD or t.spelling in seen: return False
    seen.add(t.spelling)
    if topstack_name(t) == "GrowBuf" and bare(t) == want: return True
    if topstack_name(t): return t.get_num_template_arguments() > 0 and has_buffer(t.get_template_argument_type(0), want, seen)
    return any(has_buffer(f.type, want, seen) for f in t.get_fields())


class Rewrite:
    """The file with ordinary loops for its parallel calls, and which line of the original each of its lines is."""
    def __init__(self, tu, path):
        self.tu, self.path, self.src = tu, path, path.read_bytes()
        self.starts = [0] + [m.end() for m in re.finditer(rb"\n", self.src)]
        self.edits, self.found = [], []                              # (from, to, [text or (from, to) of the original])
        self.bodies = []
        self.marks = []                                              # (from, to, text): small changes inside what is copied

    def text(self, c): return "".join(p if isinstance(p, str) else self.src[p[0]:p[1]].decode(errors="replace") for p in self.piece(c.extent.start.offset, c.extent.end.offset))

    def as_type(self, c, t):
        """c's text, converted by name if its type isn't t's (the subset has no hidden conversions that can change a value)."""
        inner = c
        while inner.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(inner)) == 1: inner = kids(inner)[0]
        return self.text(c) if canon(t).kind not in SCALARS or bare(inner.type) == bare(t) else f"static_cast<{bare(t)}>({self.text(c)})"

    def body(self, b, k, slot, index, extra=()):
        """The lambda's block as pieces, with the slot's name replaced by its element."""
        refs = sorted({(x.extent.start.offset, x.extent.end.offset) for x, _ in walk(b.block) if slot is not None and x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == slot.hash})
        box = ".p" if slot is not None and canon(noref(slot.type)).kind == TK.POINTER else ""
        refs = [(a, e, f"{index[0]}[{index[1]}]{box}") for a, e in refs] + list(extra)
        for x, _ in walk(b.block):
            if x.kind == K.VAR_DECL and canon(x.type).kind == TK.POINTER and canon(canon(x.type).get_pointee()).kind == TK.RECORD and canon(x.type).get_pointee().is_const_qualified():
                m = re.compile(rb"const\s+").match(self.src, x.extent.start.offset)
                if m: refs.append((m.start(), m.end(), ""))
        out, at = [], b.block.extent.start.offset
        for a, e, t in sorted(refs): out += [*self.piece(at, a), t]; at = e
        return out + self.piece(at, b.block.extent.end.offset)

    def named(self, t):
        """bare(t), with a buffer of pointers by its new name."""
        return re.sub(r"GrowBuf<(?:struct )?(\w+) \*>", r"GrowBuf<topstack_box_\1>", bare(t))

    def parameters(self, b):
        ps, args = [], []
        for d in b.captured.values():
            t, n = noref(d.type), d.spelling
            ref = "&" if t.kind == TK.RECORD else ""
            ps.append(f"{self.named(d.type)}{ref} {n}"); args.append(n)
        return ps, args

    def boxes(self):
        """`GrowBuf<Node*>` as a buffer of structs with one pointer, which is what the subset has. The same memory, by another name."""
        types = {}
        def boxed(t):
            t = noref(t)
            if topstack_name(t) != "GrowBuf": return None
            e = canon(t.get_template_argument_type(0))
            return canon(e.get_pointee()) if e.kind == TK.POINTER and canon(e.get_pointee()).kind == TK.RECORD and not e.get_pointee().is_const_qualified() else None
        for c, ps in walk(self.tu.cursor):
            if c.location.file is None or c.location.file.name != str(self.path): continue
            if c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and boxed(c.type) is not None:
                d = boxed(c.type).get_declaration().get_definition()
                if d is None or d.location.file is None or d.location.file.name != str(self.path) or d.semantic_parent.kind != K.TRANSLATION_UNIT: raise Refused(c, "a buffer of pointers is supported for structs of this file, outside namespaces")
                types[d.spelling] = d
                m = re.compile(rb"GrowBuf\s*<\s*(?:struct\s+)?" + d.spelling.encode() + rb"\s*\*\s*>").search(self.src, c.extent.start.offset, c.extent.end.offset)
                if m is None: raise Refused(c, f"write the type out: `topstack::GrowBuf<{d.spelling}*>`")
                self.marks.append((m.start(), m.end(), f"GrowBuf<topstack_box_{d.spelling}>"))
            if c.kind == K.CALL_EXPR and c.referenced is not None and in_topstack(c.referenced):
                a = list(c.get_arguments())
                if c.referenced.spelling == "operator[]" and a and boxed(a[0].type) is not None: self.marks.append((c.extent.end.offset, c.extent.end.offset, ".p"))
                if c.referenced.spelling == "push" and kids(c) and kids(kids(c)[0]) and boxed(kids(kids(c)[0])[0].type) is not None:
                    if len(a) != 1: raise Refused(c, "push one pointer")
                    n = boxed(kids(kids(c)[0])[0].type).get_declaration().spelling
                    self.marks += [(a[0].extent.start.offset, a[0].extent.start.offset, f"topstack_box_{n}{{"), (a[0].extent.end.offset, a[0].extent.end.offset, "}")]
        for n, d in types.items():
            m = re.compile(rb"[^;]*;").match(self.src, d.extent.end.offset)
            self.marks.append((m.end(), m.end(), f" struct topstack_box_{n} {{ {n}* p = nullptr; }};"))

    def piece(self, a, b):
        """The original's text from a to b as pieces, with the marks in it."""
        out, at = [], a
        for x, y, t in sorted(self.marks):
            if a <= x and y <= b and x >= at: out += [(at, x), t]; at = y
        return out + [(at, b)]

    def run(self, uses_of):
        self.boxes()
        for k, (call, ps) in enumerate(uses_of, 1): self.one(call, ps, k)
        keeps(self.tu, self.path, self.bodies)
        # The subset has no `const GrowBuf<T>&` and no `const Node*`. Without the const the copy does the same; that nobody writes
        # through it is checked by the compiler, in the original.
        for c, _ in walk(self.tu.cursor):
            if c.kind not in (K.PARM_DECL, K.VAR_DECL) or c.location.file is None or c.location.file.name != str(self.path): continue
            t = canon(c.type)
            if t.kind == TK.POINTER and canon(t.get_pointee()).kind == TK.RECORD and t.get_pointee().is_const_qualified() or c.kind == K.PARM_DECL and is_ref(t) and noref(t).is_const_qualified() and topstack_name(t) == "GrowBuf":
                m = re.compile(rb"const\s+").match(self.src, c.extent.start.offset)
                if m and not any(a <= m.start() < b for a, b, _ in self.edits): self.edits.append((m.start(), m.end(), [""]))
        self.edits += [(m.start(), m.end(), ["#include <topstack/grow_buf.hpp>"])
                       for m in re.finditer(rb"#[ \t]*include[ \t]*<topstack/parallel\.hpp>", self.src)]
        inside = [(a, b) for a, b, _ in self.edits if a < b]
        for a, b, t in self.marks:
            if not any(x <= a and b <= y for x, y in inside): self.edits.append((a, b, [t]))
        out, lines, at = [], [], 0
        def put(t, line, original):
            for part in t.splitlines(keepends=True):
                if not out or out[-1].endswith("\n"): out.append(part); lines.append(line)
                else: out[-1] += part
                if original and part.endswith("\n"): line += 1
        def copy(a, b): put(self.src[a:b].decode(errors="replace"), bisect.bisect_right(self.starts, a), True)
        for a, b, parts in sorted(self.edits, key=lambda e: (e[0], e[1])):
            copy(at, a)
            here = bisect.bisect_right(self.starts, a)
            for p in parts:
                if isinstance(p, str): put(p, here, False)
                else: copy(*p); here = bisect.bisect_right(self.starts, p[1])
            at = b
        copy(at, len(self.src))
        return "".join(out), lines

    def one(self, call, ps, k):
        fn = next((p for p in reversed(ps) if p.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.FUNCTION_TEMPLATE, K.CONSTRUCTOR, K.LAMBDA_EXPR)), None)
        if fn is None or fn.kind != K.FUNCTION_DECL: raise Refused(call, f"{call.spelling} is supported in ordinary functions, not in methods, templates or lambdas")
        args, name = list(call.get_arguments()), call.spelling
        def lam(a):
            while a.kind in (K.UNEXPOSED_EXPR, K.CALL_EXPR) and len(kids(a)) == 1: a = kids(a)[0]
            if a.kind != K.LAMBDA_EXPR: raise Refused(call, f"give {name} its function in place: `[&](...) {{ ... }}`")
            return a
        def buffer(a):
            while a.kind == K.UNEXPOSED_EXPR and kids(a): a = kids(a)[0]
            if a.kind != K.DECL_REF_EXPR or a.referenced.kind not in (K.VAR_DECL, K.PARM_DECL) or topstack_name(a.referenced.type) != "GrowBuf" or a.referenced.semantic_parent.kind != K.FUNCTION_DECL:
                raise Refused(call, f"{name} is supported for a buffer that is a local variable or a parameter")
            return a.referenced
        # the statement the call is
        up = [p for p in ps if p.kind != K.UNEXPOSED_EXPR]
        stmt = call
        if name == "parallel_sum":
            if not up or up[-1].kind != K.VAR_DECL or len(up) < 3 or up[-2].kind != K.DECL_STMT or len(kids(up[-2])) != 1 or up[-3].kind != K.COMPOUND_STMT:
                raise Refused(call, "give the total a name in a statement of its own: `long long total = topstack::parallel_sum(...);`")
            var, stmt = up[-1], up[-2]
            if canon(call.type).kind not in INTS: raise Refused(call, "only a sum of whole numbers can be certified: the last digits of a sum of doubles depend on the order")
        elif not up or up[-1].kind != K.COMPOUND_STMT: raise Refused(call, f"{name} is supported as a statement of its own, in braces")
        a0, b0 = stmt.extent.start.offset, stmt.extent.end.offset
        m = re.compile(rb"\s*;").match(self.src, b0) if name != "parallel_sum" else None
        b0 = m.end() if m else b0
        i, w = f"topstack_i{k}", f"topstack_task{k}"
        if name == "parallel_for":
            out, l = buffer(args[0]), lam(args[1])
            p = [c for c in kids(l) if c.kind == K.PARM_DECL]
            if len(p) != 2 or canon(p[0].type).kind != TK.ULONG or not is_ref(p[1].type) or noref(p[1].type).is_const_qualified(): raise Refused(l, "parallel_for's function takes `(std::size_t i, T& slot)`")
            b = Body(self.tu, self.path, l, [p[1]], out); b.check(); self.bodies.append(b); aliases(out, b, call)
            qs, xs = self.parameters(b); o = f"topstack_out{k}"
            head = f"static void {w}(std::size_t {p[0].spelling or i}, {self.named(out.type)}& {o}{''.join(', ' + q for q in qs)}) "
            self.helper(fn, head, self.body(b, k, p[1], (o, p[0].spelling or i)))
            loop = f"std::size_t {i} = 0; while ({i} < {out.spelling}.size()) {{ {w}({', '.join([i, out.spelling, *xs])}); {i} = {i} + 1; }}"
        elif name == "parallel_sum":
            l = lam(args[1]); p = [c for c in kids(l) if c.kind == K.PARM_DECL]
            if len(p) != 1 or canon(p[0].type).kind != TK.ULONG: raise Refused(l, "parallel_sum's function takes `(std::size_t i)`")
            b = Body(self.tu, self.path, l, [], None); b.check(); self.bodies.append(b)
            qs, xs = self.parameters(b); R = bare(call.type)
            self.helper(fn, f"static {R} {w}({', '.join([f'std::size_t {p[0].spelling or i}', *qs])}) ", self.body(b, k, None, None))
            t = bare(var.type); t = R if t == R else t
            loop = (f"std::size_t topstack_n{k} = {self.as_type(args[0], p[0].type)}; std::size_t {i} = 0; {R} topstack_t{k} = 0; while ({i} < topstack_n{k}) {{ {R} topstack_v{k} = {w}({', '.join([i, *xs])}); "
                    f"topstack_t{k} = topstack_t{k} + topstack_v{k}; {i} = {i} + 1; }} {t} {var.spelling} = topstack_t{k};")
        else: loop = self.update(call, args, fn, k, buffer, lam)
        self.edits.append((a0, b0, [loop]))
        self.found.append((call.location.line, name))

    def update(self, call, args, fn, k, buffer, lam):
        items, ask, app = buffer(args[0]), lam(args[2]), lam(args[3])
        p = [c for c in kids(ask) if c.kind == K.PARM_DECL]; q = [c for c in kids(app) if c.kind == K.PARM_DECL]
        if len(p) != 2 or canon(p[0].type).kind != TK.ULONG or topstack_name(p[1].type) != "Changes": raise Refused(ask, "update_all's first function takes `(std::size_t i, topstack::Changes<C>& change)`")
        if len(q) != 2 or not is_ref(q[0].type) or noref(q[0].type).is_const_qualified() or is_ref(q[1].type): raise Refused(app, "update_all's second function takes `(T& item, C value)`")
        a = Body(self.tu, self.path, ask, [], None, changes=p[1]); a.check(); self.bodies.append(a)
        b = Body(self.tu, self.path, app, [q[0]], items); b.check(); self.bodies.append(b); aliases(items, b, call)
        C = bare(q[1].type)
        for t in (q[1].type,):
            r = Reach(); r.add(t, q[1])
            if r.types: raise Refused(q[1], "a change is a plain value: numbers and structs of them")
        at, val, it, now = f"topstack_at{k}", f"topstack_val{k}", f"topstack_items{k}", f"topstack_now{k}"
        extra = []
        for x, ps in walk(a.block):
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash == p[1].hash:
                c = next((y for y in reversed(ps) if y.kind == K.CALL_EXPR), None)
                xs = list(c.get_arguments()) if c is not None else []
                if xs and xs[0].hash == x.hash: xs = xs[1:]
                up = [y for y in ps if y.kind != K.UNEXPOSED_EXPR]
                if c is None or len(xs) != 2 or len(up) < 2 or up[-1].hash != c.hash or up[-2].kind != K.COMPOUND_STMT: raise Refused(x, f"write `{p[1].spelling}(item, value);` as a statement of its own, in braces")
                e = re.compile(rb"\s*;").match(self.src, c.extent.end.offset)
                if not e: raise Refused(x, f"write `{p[1].spelling}(item, value);`")
                n = len(extra)
                extra.append((c.extent.start.offset, e.end(), f"{C} topstack_c{n} = {self.as_type(xs[1], q[1].type)}; std::size_t topstack_w{n} = {self.as_type(xs[0], p[0].type)}; if (!{at}.push(topstack_w{n})) std::abort(); if (!{val}.push(topstack_c{n})) std::abort();"))
        qa, xa = self.parameters(a); qb, xb = self.parameters(b)
        i, j = p[0].spelling or f"topstack_i{k}", f"topstack_j{k}"
        self.helper(fn, f"static void topstack_ask{k}({', '.join([f'std::size_t {i}', f'topstack::GrowBuf<std::size_t>& {at}', f'topstack::GrowBuf<{C}>& {val}', *qa])}) ", self.body(a, k, None, None, extra))
        self.helper(fn, f"static void topstack_apply{k}({', '.join([f'std::size_t {j}', f'{self.named(items.type)}& {it}', f'{C} {q[1].spelling}', *qb])}) ", self.body(b, k, q[0], (it, j)))
        batch = self.text(args[4]) if len(args) > 4 and args[4].kind != K.UNEXPOSED_EXPR and self.text(args[4]) else "65536"
        n, f, i = f"topstack_n{k}", f"topstack_from{k}", f"topstack_i{k}"
        return (f"std::size_t {n} = {self.as_type(args[1], p[0].type)}; std::size_t topstack_b{k} = {batch}; if (topstack_b{k} == 0) {{ topstack_b{k} = 1; }} std::size_t {f} = 0; "
                f"while ({f} < {n}) {{ topstack::GrowBuf<std::size_t> {at}; topstack::GrowBuf<{C}> {val}; std::size_t topstack_e{k} = {n}; if ({n} - {f} > topstack_b{k}) {{ topstack_e{k} = {f} + topstack_b{k}; }} "
                f"std::size_t {i} = {f}; while ({i} < topstack_e{k}) {{ topstack_ask{k}({', '.join([i, at, val, *xa])}); {i} = {i} + 1; }} "
                f"std::size_t topstack_k{k} = 0; while (topstack_k{k} < {at}.size() && topstack_k{k} < {val}.size()) {{ std::size_t {j} = {at}[topstack_k{k}]; {C} {now} = {val}[topstack_k{k}]; "
                f"if ({j} < {items.spelling}.size()) {{ topstack_apply{k}({', '.join([j, items.spelling, now, *xb])}); }} else {{ std::abort(); }} topstack_k{k} = topstack_k{k} + 1; }} "
                f"{f} = topstack_e{k}; }}")

    def helper(self, fn, head, parts):
        a = fn.extent.start.offset
        self.edits.append((a, a, [head + "\n", *parts, "\n"]))       # the body on lines of its own, so that they are the original's


def calls(tu, path):
    """The parallel calls written in the file, each with the nodes around it."""
    if not WORD.search(path.read_text(errors="replace")): return []
    def look(c, ps):
        if c.kind == K.CALL_EXPR and c.spelling in CALLS and c.referenced is not None and in_topstack(c.referenced): yield c, ps
        for k in c.get_children(): yield from look(k, (*ps, c))
    return [x for c in kids(tu.cursor) if c.location.file is not None and c.location.file.name == str(path) for x in look(c, (tu.cursor,))]


def certify_parallel(certify, path: Path, include: Path, goose, cxx, flags, keep, tu, found, header_problems, **more) -> dict:
    """certify() for a file with parallel calls. `tu` is the original, whose headers have been checked."""
    rep = {"file": str(path), "result": "NOT_CERTIFIED", "roots": [], "glue": [], "problems": list(header_problems)}
    bad = []
    w = Rewrite(tu, path)
    try: text, lines = w.run(found)
    except Refused as r: bad.append(r)
    if header_problems or bad:
        for r in bad: rep["roots"].append({"function": "parallel", "line": r.line, "status": "PARALLEL", "detail": r.why}); rep["problems"].append(f"line {r.line}: PARALLEL: {r.why}")
        return rep
    with tempfile.TemporaryDirectory(prefix="topstack-par-") as d:
        copy = Path(d) / path.name
        copy.write_text(text)
        try: flat = slot_arrays.flatten(copy, ["-std=c++20", "-I" + str(include), "-iquote" + str(path.parent), *[f for f in flags if f.startswith(("-D", "-U", "-I", "-isystem"))], *system_includes(cxx)])      # V86
        except slot_arrays.Refused as r:
            r.why = re.sub(r"\btopstack_(?:out|items)\d+\[\w+\]", "slot", r.why)
            r.line = lines[r.line - 1] if 0 < r.line <= len(lines) else r.line
            rep["roots"].append({"function": "parallel", "line": r.line, "status": "PARALLEL", "detail": r.why}); rep["problems"].append(f"line {r.line}: PARALLEL: {r.why}"); return rep
        if flat is not None: text = flat; copy.write_text(text)
        if keep is not None: Path(keep).mkdir(parents=True, exist_ok=True); (Path(keep) / ("sequential_" + path.name)).write_text(text)
        r = certify(copy, include, goose, cxx, [*flags, "-iquote" + str(path.parent)], keep, **more)
    line = lambda n: lines[n - 1] if 0 < n <= len(lines) else n
    names = {f"topstack_{p}{k}": f"{n} at line {l}" for k, (l, n) in enumerate(w.found, 1) for p in ("task", "ask", "apply")}
    def say(s):
        s = re.sub(r"\bline (\d+)", lambda m: f"line {line(int(m[1]))}", s)
        s = re.sub(r"outside the certified subset: name \w+ \[ .+? \] \. p\b", "a pointer read from a buffer can't be used inside a larger expression: put it in a variable of its own first", s)
        s = re.sub(r"`?\btopstack_flat_\w+\[static_cast<std::size_t>\(.+?\) \* \d+ \+ static_cast<std::size_t>\((.+?)\) \+ 0 \* static_cast<std::size_t>\(.+?topstack_pad\)\]`?", lambda m: f"place `{m[1]}` of the array", s)
        s = re.sub(r"\btopstack_(?:out|items)(\d+)\[(\w+)\]", lambda m: "the slot", s)
        return re.sub(r"\btopstack_(?:task|ask|apply)\d+\b", lambda m: names.get(m[0], m[0]), s)
    r["file"] = str(path)
    r["problems"] = [say(x) for x in r["problems"]]
    for x in r["roots"]:
        x["line"] = line(x["line"]); x["function"] = names.get(x["function"], x["function"])
        if x.get("detail"): x["detail"] = say(x["detail"])
    if r.get("ordinary"): r["ordinary"]["lines"] = sorted({line(n) for n in r["ordinary"]["lines"]})
    r["parallel"] = [{"line": l, "call": n} for l, n in w.found]
    return r

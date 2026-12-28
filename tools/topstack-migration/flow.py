"""V97: which places of a program must keep the same type.

A place is a variable, a parameter, a field, what a function returns, or another name for a type. Two places are
linked when one statement uses both: one cannot become a topstack:: type while the other stays. So the groups are the
largest parts of the program that can change on their own. A rule that has no form for one use holds back that use's
group (`freeze`), and the rest of the program still changes.

Where a statement only copies a variable (`all.push_back(line)`, `e.text = line`, `return line;`), the two are not
linked but recorded in `copies`: the rule may convert there, since the program makes a copy at that point anyway.

The statements count as places too: each edit of a rule belongs to the statement or declaration it is in.
"""
from __future__ import annotations
import os
from clang import cindex as cl
from certify_rewrites import K, _kids, _mine

WHOLE = bool(os.environ.get("TOPSTACK_WHOLE_GROUPS"))     # change every container of a kind or none, as before V97 (the converter's second try)
split: list = []                                          # the rules that left some groups as they were

CONTROL = (K.IF_STMT, K.WHILE_STMT, K.DO_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.SWITCH_STMT, K.CASE_STMT, K.DEFAULT_STMT)
FUNCS = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.CONVERSION_FUNCTION, K.FUNCTION_TEMPLATE)
RECORDS = (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE)


class Flow:
    def __init__(self, tu, path, wants, loose=False, single=None):
        """wants(type): is it (or does it hold) the type that a rule changes? loose: what is only asked for a method or
        an element (`a.size() + b.size()`) is not linked by that. single(type): a variable of this type may be converted
        where it is copied."""
        self.single, self.copies, self.above = single, [], []
        self.loose, self.path, self.wants, self.up, self.spans, self.frozen = loose, path, wants, {}, [], set()
        self._fields = {}
        self._go(tu.cursor, None, None, False)
        self.spans.sort(key=lambda s: s[1] - s[0])

    def find(self, a):
        self.up.setdefault(a, a)
        while self.up[a] != a: self.up[a] = self.up[self.up[a]]; a = self.up[a]
        return a

    def link(self, a, b):
        a, b = self.find(a), self.find(b)
        self.up[a] = b
        if a in self.frozen: self.frozen.add(b)

    def _copied(self, x) -> bool:
        """The variable x is copied as a whole here, into something of its own type."""
        k, q = len(self.above) - 1, None
        while k >= 0:
            q = self.above[k]
            if q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) or q.kind == K.CALL_EXPR and self.single(q.type) and q.referenced is not None and q.referenced.kind == K.CONSTRUCTOR: k -= 1; continue
            break
        if k < 0: return False
        if q.kind == K.INIT_LIST_EXPR: return q.type.get_canonical().get_declaration().kind in RECORDS
        if q.kind == K.VAR_DECL: return self.single(q.type) and q.type.kind != cl.TypeKind.LVALUEREFERENCE
        if q.kind == K.RETURN_STMT: return True
        if q.kind != K.CALL_EXPR or q.referenced is None: return False
        i = next((i for i, a in enumerate(q.get_arguments()) if a.extent.start.offset <= x.extent.start.offset and x.extent.end.offset <= a.extent.end.offset), None)
        if q.spelling == "operator=": return i == 1 and self.single(list(q.get_arguments())[0].type)
        if q.spelling == "push_back": return True
        r = q.referenced
        if i is None or r.kind not in FUNCS or not _mine(r, self.path): return False
        ps = list(r.get_arguments())
        if i >= len(ps) or not self.single(ps[i].type): return False
        t = ps[i].type
        # (a const reference makes no copy: one is only added where it is not repeated)
        return t.kind != cl.TypeKind.LVALUEREFERENCE or t.get_pointee().is_const_qualified() and not any(y.kind in (K.WHILE_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT) for y in self.above)

    def _place(self, d):
        """The place that the declaration d is, or None."""
        if d.kind == K.PARM_DECL:
            f = d.semantic_parent
            if f is not None and f.kind in FUNCS:
                for i, q in enumerate(f.get_arguments()):
                    if q.location.offset == d.location.offset: return ("p", f.canonical.get_usr(), i)
        return ("d", d.canonical.location.file.name if d.canonical.location.file else "", d.canonical.location.offset, d.spelling)

    def _signature(self, f, at):
        """at uses the function f: it is linked to every place of its signature."""
        if f.kind == K.FUNCTION_TEMPLATE or not _mine(f, self.path): return
        if self.wants(f.result_type): self.link(at, ("r", f.canonical.get_usr()))
        for i, q in enumerate(f.get_arguments()):
            if self.wants(q.type): self.link(at, ("p", f.canonical.get_usr(), i))

    def _record(self, t, at):
        """at builds a value of the struct t field by field."""
        d = t.get_canonical().get_declaration()
        if d.kind not in RECORDS or not _mine(d, self.path): return
        k = d.get_usr()
        if k not in self._fields: self._fields[k] = [x for x in _kids(d) if x.kind == K.FIELD_DECL and self.wants(x.type)]
        for x in self._fields[k]: self.link(at, self._place(x))

    def _go(self, c, at, fn, asked):
        for i, x in enumerate(c.get_children()):
            if c.kind == K.TRANSLATION_UNIT and not _mine(x, self.path): continue
            here, f = at, fn
            span = (x.extent.start.offset, x.extent.end.offset)
            if x.kind in FUNCS:
                f, here = x, ("s", span)
                if x.kind != K.FUNCTION_TEMPLATE: self._signature(x, here)
                self.spans.append((*span, here))
            elif x.kind in (K.FIELD_DECL, K.PARM_DECL, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) or x.kind == K.VAR_DECL and at is None:
                here = self._place(x); self.spans.append((*span, here))
            elif c.kind == K.COMPOUND_STMT or x.kind in CONTROL or c.kind in CONTROL and (x.kind.is_statement() or x == _kids(c)[-1]):
                here = ("s", span); self.spans.append((*span, here))
            q = c.kind == K.MEMBER_REF_EXPR or c.kind == K.CALL_EXPR and c.spelling == "operator[]" and i == 0 or asked and c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR)
            if self.single is not None and here is not None and x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL) \
                    and self.single(x.type) and self._copied(x):
                self.copies.append((x.extent.start.offset, x.extent.end.offset, self._place(x.referenced), here)); continue
            if here is not None and not (self.loose and q and x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR)): self._use(x, here, f)
            self.above.append(x); self._go(x, here, f, q); self.above.pop()

    def _use(self, x, here, fn):
        if x.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and self.wants(x.type): self.link(here, self._place(x))
        elif x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.MEMBER_REF, K.CALL_EXPR, K.TYPE_REF) and x.referenced is not None:
            r = x.referenced
            if r.kind in FUNCS: self._signature(r, here)
            elif r.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and self.wants(r.type): self.link(here, self._place(r))
            elif r.kind in (K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL) and _mine(r, self.path) and self.wants(r.underlying_typedef_type): self.link(here, self._place(r))
        if x.kind == K.INIT_LIST_EXPR: self._record(x.type, here)
        if x.kind == K.RETURN_STMT and fn is not None and self.wants(fn.result_type): self.link(here, ("r", fn.canonical.get_usr()))

    def across(self) -> dict:
        """The copies between a part that changes and one that is held: {offset of the variable: is the variable held}."""
        return {a: self.find(d) in self.frozen for a, _, d, h in self.copies if (self.find(d) in self.frozen) != (self.find(h) in self.frozen)}

    def tie(self, o):
        """Nothing can be converted at the copy at offset o after all: its two sides are linked."""
        for a, _, d, h in self.copies:
            if a == o: self.link(d, h)

    def at(self, o):
        """The place of the innermost statement or declaration around the offset o."""
        return next((k for a, b, k in self.spans if a <= o < b), None)

    def freeze(self, o) -> bool:
        """Holds back the group around the offset o; False when it was already, or there is none."""
        k = self.at(o)
        if k is None or self.find(k) in self.frozen: return False
        self.frozen.add(self.find(k)); return True

    def held(self, o) -> bool:
        k = self.at(o)
        return k is not None and self.find(k) in self.frozen


# ---- a rule that changes every container of a kind, or none: one group at a time
HOLD = "topstack_hold_"
_HOLD = """#pragma once
#include <deque>
#include <list>
#include <map>
#include <set>
#include <unordered_map>
#include <unordered_set>
#include <vector>
template <class T> struct topstack_hold_less : std::less<T> {};
template <class T> struct topstack_hold_hash : std::hash<T> {};
template <class T> struct topstack_hold_alloc : std::allocator<T> {
    template <class U> struct rebind { using other = topstack_hold_alloc<U>; };
    topstack_hold_alloc() = default;
    template <class U> topstack_hold_alloc(const topstack_hold_alloc<U>&) {}
};
template <class K, class V> using topstack_hold_map = std::map<K, V, topstack_hold_less<K>>;
template <class K> using topstack_hold_set = std::set<K, topstack_hold_less<K>>;
template <class K, class V> using topstack_hold_unordered_map = std::unordered_map<K, V, topstack_hold_hash<K>>;
template <class K> using topstack_hold_unordered_set = std::unordered_set<K, topstack_hold_hash<K>>;
template <class T> using topstack_hold_list = std::list<T, topstack_hold_alloc<T>>;
template <class T> using topstack_hold_deque = std::deque<T, topstack_hold_alloc<T>>;
template <class T> using topstack_hold_vector = std::vector<T, topstack_hold_alloc<T>>;
"""


def held(t) -> bool:
    """Is it a container that by_group keeps out of a rule's sight? (Each rule's own test of a type asks this.)"""
    return HOLD in t.get_canonical().spelling


def by_group(rule, kinds, look=r"\s*<", of=None):
    """look: what follows the container's name; of: how its type looks to clang. The rule as it is, and where it changes nothing, the rule for each linked group on its own: the containers of the
    other groups are given another name while it runs, and `held` tells the rule to pass them by."""
    import os, re, tempfile
    from pathlib import Path
    import array_rewrites as ar
    from certify_rewrites import _parse
    name = re.compile(rb"(?<![\w:])(?:std\s*::\s*)?(" + "|".join(kinds).encode() + rb")(?=" + look.encode() + rb")")
    seen = re.compile(of or r"std::(" + "|".join(kinds) + ")<")
    wants = lambda t: seen.search(t.get_canonical().spelling) is not None

    def grouped(path, flags):
        k = rule(path, flags)
        src = path.read_bytes()
        if k or WHOLE or not name.search(src): return k
        done, tried = 0, set()
        for _ in range(8):
            src = path.read_bytes()
            tu, errs = _parse(path, flags)
            if errs: return done
            fl = Flow(tu, path, wants, True)
            code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|#[^\n]*', lambda m: re.sub(rb"[^\n]", b" ", m[0]), src, flags=re.S)
            names = [(m, fl.at(m.start())) for m in name.finditer(code)]
            groups = {}
            for m, p in names: groups.setdefault(fl.find(p) if p is not None else None, []).append(m)
            if len(groups) < 2 or None in groups: return done
            # (a group is known by the text it is made of: the rule moves the offsets)
            for g, ms in sorted(groups.items(), key=lambda x: x[1][0].start()):
                sign = b"|".join(src[src.rfind(b"\n", 0, m.start()) + 1:src.find(b"\n", m.end())].strip() for m in ms)
                if sign not in tried: break
            else: return done
            tried.add(sign)
            out = src
            for m in sorted((m for h, hs in groups.items() if h != g for m in hs), key=lambda m: -m.start()):
                out = out[:m.start()] + (HOLD + m[1].decode()).encode() + out[m.end():]
            i = [m.end() for m in re.finditer(rb"^[ \t]*#[ \t]*include[^\n]*\n", out, re.M)]
            i = i[-1] if i else 0
            head = Path(tempfile.gettempdir()) / f"topstack_hold_{os.getpid()}.hpp"      # (not in the file: the rules leave its templates alone)
            head.write_text(_HOLD)
            decl = f'#include "{head}"\n'.encode()
            path.write_bytes(out[:i] + decl + out[i:])
            if _parse(path, flags)[1]: path.write_bytes(src); continue
            k = rule(path, flags)
            new = path.read_bytes()
            if not k or decl not in new: path.write_bytes(src); continue
            new = re.sub(HOLD.encode() + rb"(\w+)", rb"std::\1", new.replace(decl, b"", 1))
            path.write_bytes(new)
            if ar.refused(path, src, flags, rule.__name__ + ", one group"): continue
            done += k; split.append(rule.__name__)
        return done
    grouped.__name__ = rule.__name__
    return grouped

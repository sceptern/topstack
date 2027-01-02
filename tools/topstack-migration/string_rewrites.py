"""V69: std::string becomes topstack::Str.

strs() runs on a file whose strings string_bufs (certify_rewrites.py) cannot make GrowBufs of: strings
that are joined, cut, compared, searched, returned, or kept in structs and vectors. Where one use has no form,
the strings that are linked to it stay (flow.py), and the others change all the same (V97).

A copy of a std::string is a new string; a copy of a Str is the same string. So a copy gets `.copy()`
when either side is ever changed in place (`+=`, push_back, clear, `s[i] = c`, ...; see changed()): a
string nothing changes can be shared. A parameter taken by `const std::string&` stands for its
arguments: it counts as changed when one of them is.

What the program prints stays the same: `std::cout << s` becomes `s.write(stdout)`, in the same order
(the two streams are synchronized unless the program turned that off, which is refused).

A read at s[s.size()] gives '\\0' for a std::string and is out of range for a Str. Nothing is added for
it: the verifier names the line when it cannot show that the index is below the size."""
from __future__ import annotations
from text_type import is_text
import re, shutil, sys, tempfile
from pathlib import Path
from clang import cindex as cl

import array_rewrites as ar
import certify_rewrites as cr
from array_rewrites import Unit, nid
import flow
from flow import Flow
from certify_rewrites import K, _apply, _indent_at, _is_str, _kids, _mine, _parse, _semi_end, _strip, _txt, _walk

STR = "topstack::Str"
NPOS = "18446744073709551615ull"
GROW = ("operator+=", "push_back", "append")
CHANGE = (*GROW, "clear", "pop_back", "resize", "erase", "insert", "replace", "assign", "swap")
DIRECT = ("size", "length", "empty", "substr", "find", "push_back", "append", "clear", "pop_back", "at", "back", "front",
          "reserve", "operator[]")
why: list = []


class No(Exception):
    def __init__(self, what, at=None): super().__init__(what); self.at = at


def _strict(t) -> bool:
    return _is_str(t) and t.get_canonical().kind != cl.TypeKind.POINTER


def _holds(t) -> bool:
    """A string, or something that has strings in it (std::smatch only has iterators of one)."""
    return "basic_string<char>" in re.sub(r"__normal_iterator<[^<>]*, ?std::(__cxx11::)?basic_string<char>>", "", t.get_canonical().spelling)


def _peel(e):
    """An expression without the conversions and copies around it."""
    e = _strip(e)
    while True:
        ks = _kids(e)
        if e.kind == K.UNEXPOSED_EXPR and len(ks) == 1: e = _strip(ks[0]); continue
        if e.kind == K.CALL_EXPR and e.spelling == "basic_string" and len(list(e.get_arguments())) >= 1:
            a = [x for x in e.get_arguments() if list(x.get_tokens())]
            if len(a) == 1 and _is_std_arg(a[0]): e = _strip(a[0]); continue
        return e


def _is_bound(t, src, at):
    """`Row{r}` or `{r}`: braces around the value already."""
    return src[:at[0]].rstrip().endswith(b"{") and src[at[1]:].lstrip().startswith(b"}")


def _is_std_arg(a):
    s = a.type.get_canonical().spelling
    return "basic_string<char>" in s or s.endswith("char *") or "char[" in s or "char [" in s


def _decl(e):
    """The variable, parameter or field a string expression names."""
    e = _peel(e)
    if e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and e.referenced is not None: return e.referenced
    return None


def _dkey(d):
    d = d.canonical
    return (d.location.offset, d.spelling)


class Tie(Exception):
    def __init__(self, at): super().__init__(at); self.at = at


class Strs:
    def __init__(self, path, flags, held=None, across=None):
        self.across = across or {}                                # V97: copies between a string that stays and one that changes (flow.py)
        self.path, self.u, self.held = path, Unit(path, flags), held or (lambda o: False)
        self.src, self.edits, self.n = self.u.src, [], 0
        self.written = set()
        self.nodes = [(c, p) for c, p in _walk(self.u.tu.cursor) if _mine(c, path)]
        self.mut = set()

    def no(self, c, what):
        raise No(f"line {c.location.line}: {what}", c.extent.start.offset)

    # ---- which strings are changed in place ----
    def method(self, c):
        """(name, receiver) of a call of a std::string member or operator, else None."""
        if c.kind != K.CALL_EXPR or c.referenced is None: return None
        r = c.referenced
        p = r.semantic_parent
        if p is None or p.spelling not in ("basic_string", "__cxx11") and "basic_string" not in p.spelling: return None
        if r.kind != K.CXX_METHOD: return None
        ks = _kids(c)
        m = _strip(ks[0])
        if c.spelling.startswith("operator"): o = list(c.get_arguments())[0]
        elif m.kind != K.MEMBER_REF_EXPR or not _kids(m): return None
        else: o = _kids(m)[0]
        t = o.type.get_canonical(); t = t.get_pointee() if t.kind in (cl.TypeKind.POINTER, cl.TypeKind.LVALUEREFERENCE, cl.TypeKind.RVALUEREFERENCE) else t
        if re.match(r"(?:const )?std::(?:__cxx11::)?basic_string<", t.get_canonical().spelling) and not is_text(t.get_canonical().spelling): return None     # V106: a std::wstring
        return c.spelling, o

    def changed(self):
        mut = set()
        for c, p in self.nodes:
            m = self.method(c)
            if m is None: continue
            f, o = m
            hit = f in CHANGE
            if f in ("operator[]", "at", "back", "front"):
                q = self.u.up(c)
                hit = q is not None and (q.kind in (K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and self.src[q.extent.start.offset:q.extent.end.offset].count(b"!") == 0
                                         or q.kind == K.BINARY_OPERATOR and self.u.op(q) == "=" and _strip(_kids(q)[0]) == _strip(c))
            if hit:
                d = _decl(o)
                if d is None and f != "operator=": mut.add("*")
                elif d is not None:
                    mut.add(_dkey(d))
                    if d.kind == K.VAR_DECL and d.type.kind == cl.TypeKind.LVALUEREFERENCE: mut.add("*")          # V100: `for (auto& r : rows) r += "x";`
        # a parameter stands for its arguments
        grew = True
        while grew:
            grew = False
            for c, p in self.nodes:
                if c.kind != K.CALL_EXPR or c.referenced is None or c.referenced.canonical.hash not in self.u.defs: continue
                f = self.u.defs[c.referenced.canonical.hash]
                for a, q in zip(c.get_arguments(), f.get_arguments()):
                    if not _strict(q.type): continue
                    d = _decl(a)
                    if (d is None or d.type.kind == cl.TypeKind.LVALUEREFERENCE and d.kind == K.VAR_DECL) and q.type.kind == cl.TypeKind.LVALUEREFERENCE and not q.type.get_pointee().is_const_qualified() and _dkey(q) in mut and "*" not in mut: mut.add("*"); grew = True
                    if d is None: continue
                    byref = q.type.kind == cl.TypeKind.LVALUEREFERENCE
                    cst = byref and q.type.get_pointee().is_const_qualified()
                    if byref and not cst and _dkey(q) in mut and _dkey(d) not in mut: mut.add(_dkey(d)); grew = True
                    if (cst or byref) and _dkey(d) in mut and _dkey(q) not in mut: mut.add(_dkey(q)); grew = True
        self.mut = mut

    wide_later = None

    def shares(self, t, deep=0):
        """V100: what a copy of a value of this type, made by the library or the compiler, would share although it is changed in place somewhere:
        the places of fields, or -1 for the elements of a container of texts."""
        t = t.get_canonical()
        if t.kind in (cl.TypeKind.LVALUEREFERENCE, cl.TypeKind.RVALUEREFERENCE): t = t.get_pointee().get_canonical()
        if t.kind == cl.TypeKind.CONSTANTARRAY: return self.shares(t.element_type, deep + 1)
        if _strict(t): return [-1] if "*" in self.mut else []
        if t.kind != cl.TypeKind.RECORD or deep > 5 or t.spelling.replace("const ", "").startswith(("std::basic_", "std::__cxx11::basic_")): return []
        out = []
        for i in range(max(0, min(t.get_num_template_arguments(), 2))):
            a = t.get_template_argument_type(i)
            if a.kind != cl.TypeKind.INVALID: out += self.shares(a, deep + 1)
        d = t.get_declaration()
        if _mine(d, self.path):
            for f in _kids(d):
                if f.kind != K.FIELD_DECL: continue
                if not _strict(f.type): out += self.shares(f.type, deep + 1)
                elif _dkey(f) in self.mut and not self.held(f.location.offset): out.append(f.location.offset)
        return out

    def stored(self, c):
        """V100: `Row{s, 1}`, `{r.name, 2}`, `std::string d[2] = {a, b};`: what is stored is a copy."""
        t = c.type.get_canonical(); d = t.get_declaration(); ks = _kids(c)
        fs = [f for f in _kids(d) if f.kind == K.FIELD_DECL] if t.kind == cl.TypeKind.RECORD and _mine(d, self.path) else None
        for i, e in enumerate(ks):
            if e.extent.end.offset <= e.extent.start.offset or not _strict(e.type) or self.held(e.extent.start.offset): continue
            if fs is not None and i < len(fs) and (not _strict(fs[i].type) or self.held(fs[i].location.offset)): continue
            at = (e.extent.start.offset, "stored")
            if at in self.written: continue
            self.written.add(at); self.copy_if(e, _dkey(fs[i]) in self.mut if fs is not None and i < len(fs) else True)

    def library_copy(self, c, p):
        """V100: copies that the library or the compiler makes: `vector<string> g(4, row)`, `Row b = a;`, `rows.push_back(a)`, `for (auto r : rows)`.
        A plain struct is written out, `Row{a.name.copy(), a.n}`; otherwise the texts stay std::strings."""
        def no(at, what):
            raise No(f"line {c.location.line}: {what}", at if at >= 0 else c.extent.start.offset)
        if c.kind == K.CXX_FOR_RANGE_STMT:
            v = next((x for x in _kids(c) if x.kind == K.VAR_DECL), None)
            if v is not None and v.type.kind not in (cl.TypeKind.LVALUEREFERENCE, cl.TypeKind.RVALUEREFERENCE):
                bad = self.shares(v.type) or ([-1] if _dkey(v) in self.mut else [])
                if bad: no(bad[0], f"the copies `{v.spelling}` of what a loop goes over")
            return
        if c.kind != K.CALL_EXPR or c.referenced is None: return
        r = c.referenced; args = [a for a in c.get_arguments() if a.extent.end.offset > a.extent.start.offset]
        if c.spelling in ("vector", "resize", "assign", "insert", "fill", "fill_n", "deque", "list") and len(args) > 1:
            for a in args[1:]:
                bad = self.shares(a.type)
                if bad: no(bad[0], f"`{c.spelling}`, which copies one text many times")
                if c.spelling == "vector" and _strict(a.type): self.copy_if(a, False)
        own = r.canonical.hash in self.u.defs
        for a in args[1:] if c.spelling == "operator=" else args:
            if _strict(a.type) or a.type.get_canonical().kind != cl.TypeKind.RECORD: continue
            x = _peel(a)
            while x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.CONSTRUCTOR and len(_kids(x)) == 1 and x.extent.start.offset == a.extent.start.offset: x = _peel(_kids(x)[0])
            if own:                                                         # a parameter taken by reference copies nothing
                k = list(c.get_arguments()).index(a); q = list(self.u.defs[r.canonical.hash].get_arguments())
                if k >= len(q) or q[k].type.kind in (cl.TypeKind.LVALUEREFERENCE, cl.TypeKind.RVALUEREFERENCE): continue
            elif r.kind == K.CONSTRUCTOR and p is not None and p.kind == K.RETURN_STMT and x.kind == K.DECL_REF_EXPR and x.referenced.kind == K.VAR_DECL and x.type.kind != cl.TypeKind.LVALUEREFERENCE: continue      # (moved)
            elif r.kind != K.CONSTRUCTOR and c.spelling not in ("operator=", "push_back", "push", "push_front", "emplace_back", "emplace", "insert", "operator()", "move"): continue
            if x.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.ARRAY_SUBSCRIPT_EXPR, K.UNARY_OPERATOR) and not (x.kind == K.CALL_EXPR and x.spelling in ("operator[]", "at", "back", "front", "operator*", "top")): continue
            bad = self.shares(x.type)
            if not bad: continue
            d = x.type.get_canonical().get_declaration(); t = self.u.text(x).strip(); fs = _kids(d) if _mine(d, self.path) else []
            whole = (x.extent.start.offset, x.extent.end.offset)
            if fs and whole not in self.written and all(f.kind == K.FIELD_DECL and (_strict(f.type) or f.type.get_canonical().kind not in (cl.TypeKind.RECORD, cl.TypeKind.CONSTANTARRAY, cl.TypeKind.LVALUEREFERENCE)) or f.kind == K.CXX_ACCESS_SPEC_DECL for f in fs) \
                    and re.fullmatch(r"\w+(?:\.\w+|\[\w+\])*", t) and not _is_bound(t, self.src, whole):
                self.written.add(whole)
                self.put(*whole, f"{d.spelling}{{{', '.join(f'{t}.{f.spelling}' + ('.copy()' if _strict(f.type) and _dkey(f) in self.mut and not self.held(f.location.offset) else '') for f in fs if f.kind == K.FIELD_DECL)}}}")
            elif whole not in self.written: no(bad[0], f"the copy of `{t[:40]}`, whose text is changed in place")

    def is_mut(self, e):
        d = _decl(e)
        if d is None: return "*" in self.mut and _peel(e).kind == K.CALL_EXPR and _peel(e).spelling in ("operator[]", "at", "back", "front")
        return _dkey(d) in self.mut

    def fresh(self, e, deep=0):
        """Does the expression make a new string?"""
        e = _peel(e)
        if e.kind == K.STRING_LITERAL: return True
        if e.kind != K.CALL_EXPR: return False
        if e.spelling in ("operator+", "substr", "to_string", "basic_string"): return True
        r = e.referenced
        if r is not None and r.canonical.hash in self.u.defs and deep < 4:
            f = self.u.defs[r.canonical.hash]
            for x, _ in _walk(f):
                if x.kind == K.RETURN_STMT and _kids(x):
                    v = _kids(x)[0]
                    d = _decl(v)
                    if d is not None and d.kind == K.VAR_DECL and d.type.kind != cl.TypeKind.LVALUEREFERENCE: continue
                    if not self.fresh(v, deep + 1): return False
            return True
        return False

    def is_stmt(self, c):
        """c is a statement of its own: in a block, or right after a `case x:`."""
        p = self.u.up(c)
        return p is not None and (p.kind == K.COMPOUND_STMT or p.kind in (K.CASE_STMT, K.DEFAULT_STMT) and _kids(p)[-1] != _kids(p)[0] or p.kind == K.DEFAULT_STMT)

    # ---- edits ----
    def put(self, a, b, t): self.edits.append((a, b, t))

    def copy_if(self, e, dest_mut):
        """A value of type std::string stored or passed on: share it, or copy it."""
        x = _peel(e)
        if x.extent.start.offset in self.across or self.library_text(e): return
        if self.fresh(x) or x.type.get_canonical().kind in (cl.TypeKind.POINTER, cl.TypeKind.CONSTANTARRAY): return         # (V105: a `const char*` makes a new text)
        if dest_mut or self.is_mut(x):
            end = e.extent.end.offset
            t = self.u.text(x)
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or t.endswith((")", "]")): self.put(end, end, ".copy()")
            else: self.no(x, f"a copy of `{t[:40]}`")

    def before(self, c, text):
        st = self.u.stmt(c)
        if st is None or self.u.maybe(c, st): self.no(c, f"`{self.u.text(c)[:40]}` in a place where nothing can be computed first")
        i = st.extent.start.offset
        ind = _indent_at(self.src, i)
        self.put(i, i, text.replace("\n", "\n" + ind) + "\n" + ind)

    def name(self, base):
        self.n += 1
        return f"topstack_{base}{self.n}"

    # ---- V97: one use of the library's own, on a std::string of its own ----
    def std_copy(self, c, e) -> str:
        """The name of a std::string made just before c's statement with the characters of the string e."""
        x = _peel(e); t, i = self.name("std"), self.name("i"); src = self.u.text(x)
        text = ""
        if x.kind != K.DECL_REF_EXPR: v = self.name("s"); text = f"{STR} {v} = {src};\n"; src = v
        self.before(c, f"{text}std::string {t};\nint {i}n = static_cast<int>({src}.size());\nfor (int {i} = 0; {i} < {i}n; {i}++) {{ char {i}c = {src}[{i}]; {t} += {i}c; }}")
        return t

    def from_std(self, t) -> tuple:
        """(statements, name) of a Str with the characters of the std::string named t."""
        v, i = self.name("s"), self.name("i")
        return f"{STR} {v};\nint {i}n = static_cast<int>({t}.size());\nfor (int {i} = 0; {i} < {i}n; {i}++) {{ int {i}c = {t}[{i}]; {v} += static_cast<char>({i}c); }}", v

    def outside(self, c, p, args) -> bool:
        """A stream's constructor, or a number read from a text (c is the call): each string it is given becomes a std::string."""
        if not re.fullmatch(r"basic_[io]?f?stream|basic_[io]?stringstream|open|str|sto(i|l|ll|ul|ull|f|d|ld)", c.spelling): return False
        for a in args:
            if _strict(a.type) or _strict(_peel(a).type): self.put(a.extent.start.offset, a.extent.end.offset, self.std_copy(c, a))
        return True

    def library_text(self, e) -> bool:
        """e is a new std::string that the library returns (`in.str()`, `m[1].str()`): it goes into a Str just before."""
        x = _peel(e); r = x.referenced if x.kind == K.CALL_EXPR else None
        if r is None or r.kind not in (K.CXX_METHOD, K.FUNCTION_DECL) or _mine(r, self.path) or x.spelling not in ("str", "string") or not _strict(x.type) or x.type.kind == cl.TypeKind.LVALUEREFERENCE: return False
        t = self.name("std"); st, v = self.from_std(t)
        self.before(x, f"std::string {t} = {self.u.text(x)};\n{st}"); self.put(e.extent.start.offset, e.extent.end.offset, v)
        return True

    def cross(self):
        """A string that stays, copied into one that changes, or the other way round: the characters go over just before."""
        for c, _ in self.nodes:
            o = c.extent.start.offset
            if c.kind != K.DECL_REF_EXPR or o not in self.across: continue
            try:
                if self.across[o]: st, v = self.from_std(c.spelling); self.before(c, st)
                else: v = self.std_copy(c, c)
            except No as e: raise Tie(o) from e
            self.put(o, c.extent.end.offset, v)

    def uses(self):
        done = set()
        for c, p in self.nodes:
            if self.held(c.extent.start.offset): continue
            k = c.kind; self.library_copy(c, p)
            if k == K.VAR_DECL and _strict(c.type):
                sp = c.semantic_parent
                if sp is None or sp.kind in (K.TRANSLATION_UNIT, K.NAMESPACE): self.no(c, f"the global string `{c.spelling}`")
                if c.storage_class == cl.StorageClass.STATIC: self.no(c, f"the static string `{c.spelling}`")
                if c.type.kind == cl.TypeKind.LVALUEREFERENCE and p is not None and p.kind != K.CXX_FOR_RANGE_STMT \
                        and (not c.type.get_pointee().is_const_qualified()): self.no(c, f"the reference `{c.spelling}` to a string")
                ini = [x for x in _kids(c) if x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF)]
                if ini and p is not None and p.kind != K.CXX_FOR_RANGE_STMT:
                    e = ini[-1]
                    if e.kind == K.INIT_LIST_EXPR and not _kids(e): self.put(c.location.offset + len(c.spelling), c.extent.end.offset, ""); continue
                    x = _peel(e)
                    if x.kind == K.CALL_EXPR and x.spelling == "basic_string" and [a for a in x.get_arguments() if list(a.get_tokens())]:
                        self.no(c, f"`{self.u.text(c)[:50]}`")
                    if x.kind != K.CALL_EXPR or x.spelling != "basic_string": self.copy_if(e, _dkey(c) in self.mut)
            elif k == K.FIELD_DECL and _strict(c.type):
                if any(x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF) for x in _kids(c)):
                    t = self.src[c.location.offset + len(c.spelling):c.extent.end.offset]
                    if re.fullmatch(rb'\s*(=\s*""|\{\s*\})\s*', t): self.put(c.location.offset + len(c.spelling), c.extent.end.offset, "")
                    else: self.no(c, f"the starting value of the field `{c.spelling}`")
            elif k == K.PARM_DECL and _strict(c.type) and any(x.kind not in (K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF) for x in _kids(c)):
                self.no(c, f"the default argument of `{c.spelling}`")
            elif k == K.CXX_FOR_RANGE_STMT:
                rng = [x for x in _kids(c) if x.kind != K.VAR_DECL and x.kind != K.COMPOUND_STMT]
                if any(_strict(x.type) for x in rng): self.range_for(c)
            elif k == K.CONDITIONAL_OPERATOR and _strict(c.type): self.no(c, "a string chosen with ?:")
            elif k == K.RETURN_STMT and _kids(c) and not cr._in_lambda(c):
                f = self.u.fn(c)
                if f is not None and _strict(f.result_type):
                    if f.result_type.kind == cl.TypeKind.LVALUEREFERENCE: self.no(c, f"`{f.spelling}` returns a reference to a string")
                    e = _kids(c)[0]; x = _peel(e); d = _decl(e)
                    if self.src[e.extent.start.offset:e.extent.end.offset].strip() == b"{}": self.put(e.extent.start.offset, e.extent.end.offset, STR + "()")
                    elif d is None or d.kind != K.VAR_DECL: self.copy_if(e, False)
            elif k == K.INIT_LIST_EXPR: self.stored(c)
            elif k == K.CONSTRUCTOR:
                ks = _kids(c)
                for a, b in zip(ks, ks[1:]):                                                    # `Row(const std::string& n) : name(n) {}`
                    if a.kind == K.MEMBER_REF and a.referenced is not None and _strict(a.referenced.type) and _strict(b.type) and not self.held(b.extent.start.offset) and not self.held(a.referenced.location.offset): self.copy_if(b, _dkey(a.referenced) in self.mut)
            elif k == K.CALL_EXPR: self.call(c, p, done)
            elif k in (K.LAMBDA_EXPR,) and any(_strict(x.type) for x, _ in _walk(c) if x.kind in (K.DECL_REF_EXPR, K.VAR_DECL, K.PARM_DECL)):
                self.no(c, "a string in a lambda")

    def range_for(self, c):
        ks = _kids(c)
        v = next(x for x in ks if x.kind == K.VAR_DECL)
        o = next(x for x in ks if x.kind not in (K.VAR_DECL, K.COMPOUND_STMT) and _strict(x.type))
        body = ks[-1]
        d = _decl(o)
        def only_read(v):
            """V97: every use of v is a read of its value (an implicit conversion, which libclang shows as UNEXPOSED_EXPR)."""
            return all(p is not None and p.kind == K.UNEXPOSED_EXPR for x, p in _walk(body) if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.location.offset == v.location.offset)
        if d is None or d.kind == K.FIELD_DECL or v.type.get_canonical().spelling.replace("const ", "").rstrip(" &") != "char" \
                or v.type.get_canonical().kind == cl.TypeKind.LVALUEREFERENCE and not v.type.get_canonical().get_pointee().is_const_qualified() and not only_read(v): self.no(c, "this range for over a string")
        for x, _ in _walk(body):
            m = self.method(x)
            if m is not None and m[0] in CHANGE and _decl(m[1]) is not None and _dkey(_decl(m[1])) == _dkey(d): self.no(c, "a range for that changes its string")
        i = self.name("i"); s = self.u.text(_peel(o))
        # (counted before the body, so that a `continue` needs nothing; the size is read each time)
        if self.u.stmt(c) is None or self.u.stmt(c) != c: self.no(c, "this range for over a string")
        a0 = c.extent.start.offset
        self.put(a0, body.extent.start.offset, f"int {i} = 0;\n{_indent_at(self.src, a0)}while ({i} < static_cast<int>({s}.size())) ")
        a = body.extent.start.offset
        decl = f" char {v.spelling} = {s}[{i}]; {i}++;"
        if body.kind == K.COMPOUND_STMT: self.put(a + 1, a + 1, decl)
        else: self.put(a, a, "{" + decl + " "); e = _semi_end(self.src, body.extent.end.offset); self.put(e, e, " }")

    def call(self, c, p, done):
        r = c.referenced
        if r is None: return
        m = self.method(c)
        args = [a for a in c.get_arguments() if list(a.get_tokens())]
        if m is not None:
            f, o = m
            stm = self.is_stmt(c)
            if f == "operator=":
                if not stm: self.no(c, "an assignment inside an expression")
                x = _peel(args[1])
                if x.type.get_canonical().spelling == "char": self.no(c, "a string set to a char")
                self.copy_if(args[1], self.is_mut(args[0]))
                return
            if f not in DIRECT and f != "operator+=" and f not in ("c_str", "data"): self.no(c, f"`{f}` of a string")
            if f in ("c_str", "data"):
                if nid(c) in done: return
                q = self.u.up(c)
                while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): q = self.u.up(q)
                if q is None or q.kind != K.CALL_EXPR or q.referenced is None or _mine(q.referenced, self.path) or _strict(q.type): self.no(c, f"`{f}()` (a pointer to a string's characters)")
                self.put(c.extent.start.offset, c.extent.end.offset, self.std_copy(c, o) + f".{f}()")       # handed to the library for this one call
                return
            ms = _strip(_kids(c)[0]) if not f.startswith("operator") else None
            at = ms.location.offset if ms is not None else 0                 # the member's name
            dot = self.src.rfind(b".", 0, at) if ms is not None else 0
            if ms is not None and self.src[dot + 1:at].strip(): self.no(c, f"`{self.u.text(c)[:40]}`")
            if f in ("operator+=", "push_back", "append"):
                if not stm: self.no(c, f"`{self.u.text(c)[:40]}` inside an expression")
                if len(args) != (2 if f == "operator+=" else 1): self.no(c, f"`{self.u.text(c)[:40]}`")
                a = args[-1]
                if f != "operator+=":
                    self.put(dot, a.extent.start.offset, " += "); self.put(a.extent.end.offset, c.extent.end.offset, "")
                t = _peel(a).type.get_canonical().spelling
                if "basic_string" not in t and "char" not in t: self.put(a.extent.start.offset, a.extent.start.offset, "static_cast<char>("); self.put(a.extent.end.offset, a.extent.end.offset, ")")
            elif f == "length": self.put(at, at + 6, "size")
            elif f == "reserve": self.put(c.extent.start.offset, _semi_end(self.src, c.extent.end.offset), "") if stm else self.no(c, "reserve")
            elif f == "at": self.put(dot, args[0].extent.start.offset, "["); self.put(args[0].extent.end.offset, c.extent.end.offset, "]")
            elif f == "front": self.put(dot, c.extent.end.offset, "[0]")
            elif f == "back":
                s = self.u.text(_peel(o))
                self.put(dot, c.extent.end.offset, f"[{s}.size() - 1]")
            elif f in ("clear", "pop_back") and not stm: self.no(c, f"`{f}` inside an expression")
            return
        if c.spelling == "basic_string" and r.kind == K.CONSTRUCTOR:
            if args and not (len(args) == 1 and _is_std_arg(args[0])): self.no(c, f"`{self.u.text(c)[:40]}`")
            return
        if c.spelling == "operator+" and _strict(c.type):
            for a in args:
                x = _peel(a)
                if x.type.get_canonical().spelling.replace("const ", "") == "char":
                    t = self.u.text(x)
                    if x.kind == K.CHARACTER_LITERAL and t != "'\\0'":
                        self.put(x.extent.start.offset, x.extent.end.offset, '"' + {"'\"'": '\\"', "'\\''": "'"}.get(t, t[1:-1]) + '"')
                    else: self.no(c, "a char variable joined to a string with +")
            return
        if c.spelling == "topstack_shown" and args and len(args) == 3:                                                # V104: a stream's number (everyday.string_streams)
            t = self.name("num"); self.before(c, f"{STR} {t}; {t}.append_double({', '.join(self.u.text(a) for a in args)});"); self.put(c.extent.start.offset, c.extent.end.offset, t)
            return
        if c.spelling == "to_string" and c.referenced is not None and not _mine(c.referenced, self.u.path):      # (V100: not one of the program's own)
            args = args or list(c.get_arguments())
            if args and args[0].type.get_canonical().kind in (cl.TypeKind.DOUBLE, cl.TypeKind.FLOAT):                # V104
                t = self.name("num"); self.before(c, f"{STR} {t}; {t}.append_double({self.u.text(args[0])});"); self.put(c.extent.start.offset, c.extent.end.offset, t)
                return
            if args and args[0].type.get_canonical().kind in (cl.TypeKind.ULONGLONG, cl.TypeKind.ULONG):             # (one too large for append_int: in two parts)
                t, v = self.name("num"), self.name("whole")
                self.before(c, f"unsigned long long {v} = {self.u.text(args[0])};\n{STR} {t};\nif ({v} >= 10ULL) {{ {t}.append_int(static_cast<long long>({v} / 10ULL)); }}\n{t}.append_int(static_cast<long long>({v} % 10ULL));")
                self.put(c.extent.start.offset, c.extent.end.offset, t)
                return
            if not args or args[0].type.get_canonical().kind in (cl.TypeKind.DOUBLE, cl.TypeKind.FLOAT, cl.TypeKind.LONGDOUBLE, cl.TypeKind.ULONGLONG, cl.TypeKind.ULONG):
                self.no(c, "to_string of this type")
            t = self.name("num")
            self.before(c, f"{STR} {t}; {t}.append_int({self.u.text(args[0])});")
            self.put(c.extent.start.offset, c.extent.end.offset, t)
            return
        if c.spelling == "operator<<":
            q = self.u.up(c)
            if not (q is not None and q.kind == K.CALL_EXPR and q.spelling == "operator<<"): self.print_(c)
            return
        if c.spelling in ("operator>>", "getline"):
            hit = [a for a in args if _strict(a.type)]
            if not hit: return
            w = self.u.up(c)
            while w is not None and w.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.MEMBER_REF_EXPR, K.CALL_EXPR) and (w.kind != K.CALL_EXPR or w.spelling == "operator bool"): w = self.u.up(w)
            if len(hit) == 1 and w is not None and w.kind == K.WHILE_STMT and _peel(hit[0]).kind == K.DECL_REF_EXPR and _kids(w)[-1].kind == K.COMPOUND_STMT \
                    and _kids(w)[0].extent.start.offset <= c.extent.start.offset and c.extent.end.offset <= _kids(w)[0].extent.end.offset and self.is_stmt(w):
                # `while (std::getline(in, line)) {`, where only the loop uses line
                d = _peel(hit[0]).referenced
                inside = all(w.extent.start.offset <= x.extent.start.offset < w.extent.end.offset for x, _ in self.nodes if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.location.offset == d.location.offset)
                if d.kind == K.VAR_DECL and inside and d.location.offset > 0 and not (w.extent.start.offset <= d.location.offset < w.extent.end.offset):
                    t = self.name("std"); text, v = self.from_std(t); i = w.extent.start.offset; ind = _indent_at(self.src, i); go = self.name("more")
                    q = _kids(w)[0]; k = self.src[q.extent.start.offset:q.extent.end.offset]; a0, a1 = (hit[0].extent.start.offset - q.extent.start.offset, hit[0].extent.end.offset - q.extent.start.offset)
                    head = f"int {go} = ({(k[:a0] + t.encode() + k[a1:]).decode()}) ? 1 : 0;\nif ({go} == 0) break;\n{text}\n{d.spelling} = {v};".replace("\n", "\n" + ind + "    ")
                    self.put(i, _kids(w)[-1].extent.start.offset + 1, f"std::string {t};\n{ind}while (true) {{\n{ind}    {head}"); return
            st = self.u.stmt(c)
            if len(hit) != 1 or st is None or st != c and _strip(st) != c or _peel(hit[0]).kind != K.DECL_REF_EXPR or not self.is_stmt(c): self.no(c, "reading a string")
            t = self.std_copy(c, hit[0]); a = hit[0]; text, v = self.from_std(t); e = _semi_end(self.src, c.extent.end.offset); ind = _indent_at(self.src, c.extent.start.offset)
            self.put(a.extent.start.offset, a.extent.end.offset, t); self.put(e, e, f"\n{text}\n{self.u.text(_peel(a))} = {v};".replace("\n", "\n" + ind))
            return
        if r.canonical.hash in self.u.defs or r.kind == K.CXX_METHOD and r.canonical.hash in self.u.defs:
            f = self.u.defs[r.canonical.hash]
            for a, q in zip(c.get_arguments(), f.get_arguments()):
                if _strict(q.type) and q.type.kind != cl.TypeKind.LVALUEREFERENCE: self.copy_if(a, _dkey(q) in self.mut)
                elif _strict(q.type) and q.type.get_pointee().is_const_qualified(): self.library_text(a)
            return
        if r.kind == K.CONSTRUCTOR and r.location.file is not None and _mine(r, self.path): return
        if c.spelling in ("push_back", "emplace_back", "push", "insert") and args and _strict(args[0].type):
            if c.spelling == "insert": self.no(c, "a container of strings other than a vector")
            for i, a in enumerate(args):
                if _strict(a.type): self.copy_if(a, "*" in self.mut or len(args) > 1 or i > 0)
            return
        if c.spelling in ("operator==", "operator!=", "operator<", "operator>", "operator<=", "operator>=", "operator<=>", "operator[]", "size", "at", "back", "front",
                          "pop_back", "clear", "empty", "begin", "end", "vector", "~vector", "operator=", "endl"): return
        if c.spelling == "heap_new" and all(not _strict(a.type) or _peel(a).kind == K.DECL_REF_EXPR for a in args): return       # V102: a constructor of the file gets it (common_texts.new_texts names it first)
        if any(_strict(a.type) for a in args) and not self.outside(c, p, args): self.no(c, f"a string passed to `{c.spelling}`")

    def print_(self, c):
        ops, x = [], c
        while x.kind == K.CALL_EXPR and x.spelling == "operator<<":
            a = list(x.get_arguments())
            if len(a) != 2: return
            ops.append(a[1]); x = _strip(a[0])
        ops.reverse()
        if not any(_strict(_strip(o).type) for o in ops): return
        head = self.u.text(x)
        if x.kind != K.DECL_REF_EXPR or x.spelling != "cout": self.no(c, f"a string written to `{head}`")
        if not self.u.is_stmt(c): self.no(c, "a print inside an expression")
        narrow = set()
        if self.wide_later is None:                                                         # V100: `std::cout << std::setw(8);` or cout.width(8), and the text in another statement
            self.wide_later = re.search(rb"\bsetw\s*\((?:[^();]|\([^();]*\))*\)\s*;|[.]\s*width\s*\(\s*[^)\s]", re.sub(rb"//[^\n]*|/\*.*?\*/", b"", self.src, flags=re.S)) is not None
        wide = self.wide_later                                                              # V95: a width that goes to a number stays with it
        for o in ops:
            t = self.u.text(o)
            if re.search(r"\bquoted\b", t): self.no(c, "a string printed with a width")
            if wide and _strict(_strip(o).type): narrow.add(nid(o)); wide = False; continue         # V97: from a std::string, so that the stream pads it
            wide = re.search(r"\bsetw\b", t) is not None or wide and re.search(r"\b(setfill|left|right|internal|fixed|scientific|setprecision|boolalpha|noboolalpha|hex|dec|oct|showpos)\b", t) is not None
        parts, seg = [], []
        # each part keeps its own text (and the edits inside it): only the `<<` between them change
        prev = x.extent.end.offset; open_ = True; first = True
        for o in ops:
            s = _strip(o)
            a, b = o.extent.start.offset, o.extent.end.offset
            if nid(o) in narrow:                                                             # V104: with the width, the side and the fill that std::cout has then
                self.put(x.extent.start.offset if first else prev, a, "topstack_wide(" if first else "; topstack_wide("); self.put(b, b, ")"); open_ = False
            elif _strict(s.type):
                v = _peel(o)
                simple = v.kind == K.DECL_REF_EXPR
                if first: self.put(x.extent.start.offset, a, "" if simple else f"{STR} {(t := self.name('out'))} = ")
                else: self.put(prev, a, (";" if True else "") + " " + ("" if simple else f"{STR} {(t := self.name('out'))} = "))
                self.put(b, b, ".write(stdout)" if simple else f"; {t}.write(stdout)")
                open_ = False
            else:
                if not open_: self.put(prev, a, f"; {head} << ")
                open_ = True
            prev, first = b, False

    def types(self):
        """The type's name, everywhere in the program's own text (not in comments or strings)."""
        toks = [t for t in self.u.tu.get_tokens(extent=self.u.tu.cursor.extent) if t.kind != cl.TokenKind.COMMENT]
        sp = [t.spelling for t in toks]
        i = 0
        while i < len(sp):
            j = i + 3 if sp[i:i + 3] == ["std", "::", "string"] else None
            if j is None: i += 1; continue
            a, b = toks[i].extent.start.offset, toks[j - 1].extent.end.offset
            if self.held(a): i = j; continue
            if i > 1 and sp[i - 2] in ("istream_iterator", "ostream_iterator") and sp[i - 1] == "<": raise No(f"line {toks[i].location.line}: std::{sp[i - 2]} of strings", a)      # (its errors would be in the library's text)
            if sp[j:j + 2] == ["::", "npos"]: self.put(a, toks[j + 1].extent.end.offset, NPOS); i = j + 2; continue
            if sp[j:j + 2] == ["::", "size_type"]: self.put(a, toks[j + 1].extent.end.offset, "std::size_t"); i = j + 2; continue
            if sp[j:j + 1] == ["::"]: raise No(f"line {toks[i].location.line}: std::string::{sp[j + 1]}", a)
            if sp[j:j + 1] in (["*"],): raise No(f"line {toks[i].location.line}: a pointer to a string", a)
            lead = i > 0 and sp[i - 1] == "const"
            trail = sp[j:j + 1] == ["const"]
            if trail: b = toks[j].extent.end.offset; j += 1
            if lead: a = toks[i - 1].extent.start.offset
            if (lead or trail) and sp[j:j + 1] == ["&"]: b = toks[j].extent.end.offset; j += 1
            nxt = self.src[b:b + 1]
            self.put(a, b, STR + ("" if nxt in (b" ", b"\n", b">", b",", b")", b"(", b"{", b"&", b"\t") else " "))
            i = j


def strs(path, flags):
    src = path.read_bytes()
    if b"string" not in src: return 0
    if ar.refused is None: return 0
    # string_bufs makes GrowBufs of strings that are only sequences of chars: leave those files to it
    with tempfile.TemporaryDirectory() as d:
        t = Path(d) / path.name
        t.write_bytes(src)
        fl = [*flags, "-I" + str(path.parent)]
        try: cr.string_bufs(t, fl)
        except (StopIteration, IndexError, AttributeError): pass
        left = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:[^"\\\n]|\\.)*"', b"", t.read_bytes(), flags=re.S)
        if not re.search(rb"\bstd::string\b", left): return 0
    if re.search(rb"sync_with_stdio\s*\(\s*(false|0)", src): why.append("std::ios::sync_with_stdio(false)"); return 0
    s = Strs(path, flags)
    if s.u.errs: return 0
    if s.u.templates and any("basic_string" in x.type.get_canonical().spelling for t in s.u.templates for x, _ in _walk(t)):
        why.append("a template that uses strings"); return 0
    fl_, tries = None, 0
    def hold(o) -> bool:
        """Leaves the strings linked to the one at offset o as they are. False: there is nothing left to change, or no such string."""
        nonlocal fl_
        if flow.WHOLE: return False
        if fl_ is None: fl_ = Flow(s.u.tu, path, _holds, single=_strict)
        return fl_.freeze(o)
    for c, _ in _walk(s.u.tu.cursor):                                                   # what an earlier round made for one use of the library stays
        if c.kind == K.VAR_DECL and c.spelling.startswith("topstack_std") and _mine(c, path): hold(c.location.offset)
    while tries < 60:
        tries += 1
        s = Strs(path, flags, fl_.held if fl_ else None, fl_.across() if fl_ else None)
        try:
            s.changed(); s.uses(); s.cross(); s.types()
        except Tie as e: fl_.tie(e.at); continue
        except No as e:
            why.append(str(e))
            if ar.DEBUG: print(f"    [strs] left as written: {e}", file=sys.stderr)
            if e.at is not None and hold(e.at): continue
            return 0
        except (IndexError, AttributeError, ValueError, StopIteration) as e:           # (a form this does not know)
            why.append(str(e))
            if ar.DEBUG: print(f"    [strs] left as written: {e}", file=sys.stderr)
            return 0
        ed = list(s.edits)
        if fl_ and not any(STR in t for _, _, t in ed): return 0
        if b"topstack/str.hpp" not in src: ed.append((0, 0, "#include <topstack/str.hpp>\n"))
        if b"topstack/stack.hpp" not in src: ed.append((0, 0, "#include <topstack/stack.hpp>\n"))
        if b"<cstdio>" not in src and any("stdout" in e[2] for e in ed): ed.append((0, 0, "#include <cstdio>\n"))
        if any("topstack_wide(" in t for _, _, t in ed) and b"topstack_wide(topstack::Str s) {" not in src:
            from common_forms import _before_functions
            o = _before_functions(s.u.tu, path); ed.append((o, o, WIDE))
        try: _apply(path, src, ed)
        except Exception as e:
            path.write_bytes(src); why.append(f"overlapping changes ({e})"); return 0
        bad = _errors(path, flags, ed)
        if not bad:
            if fl_ and fl_.frozen: flow.split.append("strs")
            return len(ed)
        path.write_bytes(src); why.append("the converted text did not compile")
        if ar.DEBUG: print(f"    [strs] does not compile: {bad[0][1]}: {src[max(bad[0][0], 0):].split(chr(10).encode())[0][:80]}", file=sys.stderr)
        if not any([hold(o) for o, _ in bad]): return 0                                  # (all of them: a list, not a generator)
    return 0


WIDE = """// a text as std::cout prints it after std::setw: filled up on the side and with the letter that std::cout has set
static void topstack_wide(topstack::Str s) {
    int w = 0;
    w = static_cast<int>(std::cout.width(0));
    int left = 0;
    left = (std::cout.flags() & std::ios::adjustfield) == std::ios::left ? 1 : 0;
    int c = 0;
    c = std::cout.fill();
    char f = static_cast<char>(c);
    topstack::Str t;
    int k = static_cast<int>(s.size());
    if (left == 0) { while (k < w) { t += f; k = k + 1; } }
    t += s;
    if (left == 1) { while (k < w) { t += f; k = k + 1; } }
    t.write(stdout);
}

"""


def _errors(path, flags, ed) -> list:
    """(offset in the text before the edits ed, message) of each error in the file as it is now."""
    order = sorted(ed, key=lambda e: (e[0], e[1]))
    def back(o):
        d = 0
        for a, b, t in order:
            n = len(t if isinstance(t, bytes) else t.encode())
            if a + d + n > o: return max(0, min(o - d, b)) if a + d <= o else o - d
            d += n - (b - a)
        return o - d
    errs = _parse(path, flags)[1]
    return [(back(x.location.offset), x.spelling) for x in errs if x.location.file is not None and x.location.file.name == str(path)] or [(0, x.spelling) for x in errs]

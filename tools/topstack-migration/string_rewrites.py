"""V69: std::string becomes topstack::Str.

strs() runs on a file whose strings string_bufs (certify_rewrites.py) cannot make GrowBufs of: strings
that are joined, cut, compared, searched, returned, or kept in structs and vectors. It converts every
std::string of the file, or none (then it says what stood in the way).

A copy of a std::string is a new string; a copy of a Str is the same string. So a copy gets `.copy()`
when either side is ever changed in place (`+=`, push_back, clear, `s[i] = c`, ...; see changed()): a
string nothing changes can be shared. A parameter taken by `const std::string&` stands for its
arguments: it counts as changed when one of them is.

What the program prints stays the same: `std::cout << s` becomes `s.write(stdout)`, in the same order
(the two streams are synchronized unless the program turned that off, which is refused).

A read at s[s.size()] gives '\\0' for a std::string and is out of range for a Str. Nothing is added for
it: the verifier names the line when it cannot show that the index is below the size."""
from __future__ import annotations
import re, shutil, sys, tempfile
from pathlib import Path
from clang import cindex as cl

import array_rewrites as ar
import certify_rewrites as cr
from array_rewrites import Unit, nid
from certify_rewrites import K, _apply, _indent_at, _is_str, _kids, _mine, _parse, _semi_end, _strip, _txt, _walk

STR = "topstack::Str"
NPOS = "18446744073709551615ull"
GROW = ("operator+=", "push_back", "append")
CHANGE = (*GROW, "clear", "pop_back", "resize", "erase", "insert", "replace", "assign", "swap")
DIRECT = ("size", "length", "empty", "substr", "find", "push_back", "append", "clear", "pop_back", "at", "back", "front",
          "reserve", "operator[]")
why: list = []


class No(Exception): pass


def _strict(t) -> bool:
    return _is_str(t) and t.get_canonical().kind != cl.TypeKind.POINTER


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


def _is_std_arg(a):
    s = a.type.get_canonical().spelling
    return "basic_string<char" in s or s.endswith("char *") or "char[" in s or "char [" in s


def _decl(e):
    """The variable, parameter or field a string expression names."""
    e = _peel(e)
    if e.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and e.referenced is not None: return e.referenced
    return None


def _dkey(d):
    d = d.canonical
    return (d.location.offset, d.spelling)


class Strs:
    def __init__(self, path, flags):
        self.path, self.u = path, Unit(path, flags)
        self.src, self.edits, self.n = self.u.src, [], 0
        self.nodes = [(c, p) for c, p in _walk(self.u.tu.cursor) if _mine(c, path)]
        self.mut = set()

    def no(self, c, what):
        raise No(f"line {c.location.line}: {what}")

    # ---- which strings are changed in place ----
    def method(self, c):
        """(name, receiver) of a call of a std::string member or operator, else None."""
        if c.kind != K.CALL_EXPR or c.referenced is None: return None
        r = c.referenced
        p = r.semantic_parent
        if p is None or p.spelling not in ("basic_string", "__cxx11") and "basic_string" not in p.spelling: return None
        if r.kind != K.CXX_METHOD: return None
        ks = _kids(c)
        if c.spelling.startswith("operator"): return c.spelling, list(c.get_arguments())[0]
        m = _strip(ks[0])
        if m.kind != K.MEMBER_REF_EXPR or not _kids(m): return None
        return c.spelling, _kids(m)[0]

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
                elif d is not None: mut.add(_dkey(d))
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
                    if d is None: continue
                    byref = q.type.kind == cl.TypeKind.LVALUEREFERENCE
                    cst = byref and q.type.get_pointee().is_const_qualified()
                    if byref and not cst and _dkey(q) in mut and _dkey(d) not in mut: mut.add(_dkey(d)); grew = True
                    if (cst or byref) and _dkey(d) in mut and _dkey(q) not in mut: mut.add(_dkey(q)); grew = True
        self.mut = mut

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
        if self.fresh(x): return
        if dest_mut or self.is_mut(x):
            end = e.extent.end.offset
            t = self.u.text(x)
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or t.endswith((")", "]")): self.put(end, end, ".copy()")
            else: self.no(x, f"a copy of `{t[:40]}`")

    def before(self, c, text):
        st = self.u.stmt(c)
        if st is None or self.u.maybe(c, st): self.no(c, f"`{self.u.text(c)[:40]}` in a place where nothing can be computed first")
        i = st.extent.start.offset
        self.put(i, i, text + "\n" + _indent_at(self.src, i))

    def name(self, base):
        self.n += 1
        return f"topstack_{base}{self.n}"

    def uses(self):
        done = set()
        for c, p in self.nodes:
            k = c.kind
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
            elif k == K.CALL_EXPR: self.call(c, p, done)
            elif k in (K.LAMBDA_EXPR,) and any(_strict(x.type) for x, _ in _walk(c) if x.kind in (K.DECL_REF_EXPR, K.VAR_DECL, K.PARM_DECL)):
                self.no(c, "a string in a lambda")

    def range_for(self, c):
        ks = _kids(c)
        v = next(x for x in ks if x.kind == K.VAR_DECL)
        o = next(x for x in ks if x.kind not in (K.VAR_DECL, K.COMPOUND_STMT) and _strict(x.type))
        body = ks[-1]
        d = _decl(o)
        if d is None or d.kind == K.FIELD_DECL or v.type.get_canonical().spelling.replace("const ", "").rstrip(" &") != "char" \
                or v.type.kind == cl.TypeKind.LVALUEREFERENCE and not v.type.get_pointee().is_const_qualified(): self.no(c, "this range for over a string")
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
                if nid(c) not in done: self.no(c, f"`{f}()` (a pointer to a string's characters)")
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
        if c.spelling == "to_string":
            args = args or list(c.get_arguments())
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
            if any(_strict(a.type) for a in args): self.no(c, "reading a string")
            return
        if r.canonical.hash in self.u.defs or r.kind == K.CXX_METHOD and r.canonical.hash in self.u.defs:
            f = self.u.defs[r.canonical.hash]
            for a, q in zip(c.get_arguments(), f.get_arguments()):
                if _strict(q.type) and q.type.kind != cl.TypeKind.LVALUEREFERENCE: self.copy_if(a, _dkey(q) in self.mut)
            return
        if r.kind == K.CONSTRUCTOR and r.location.file is not None and _mine(r, self.path): return
        if c.spelling in ("push_back", "emplace_back", "push", "insert") and args and _strict(args[0].type):
            if c.spelling == "insert": self.no(c, "a container of strings other than a vector")
            self.copy_if(args[0], "*" in self.mut); return
        if c.spelling in ("operator==", "operator!=", "operator<", "operator>", "operator<=", "operator>=", "operator<=>", "operator[]", "size", "at", "back", "front",
                          "pop_back", "clear", "empty", "begin", "end", "vector", "~vector", "operator=", "endl"): return
        if any(_strict(a.type) for a in args): self.no(c, f"a string passed to `{c.spelling}`")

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
        wide = False                                                                        # V95: a width that goes to a number stays with it
        for o in ops:
            t = self.u.text(o)
            if re.search(r"\bquoted\b", t) or wide and _strict(_strip(o).type): self.no(c, "a string printed with a width")
            wide = re.search(r"\bsetw\b", t) is not None or wide and re.search(r"\b(setfill|left|right|internal|fixed|scientific|setprecision|boolalpha|noboolalpha|hex|dec|oct|showpos)\b", t) is not None
        parts, seg = [], []
        # each part keeps its own text (and the edits inside it): only the `<<` between them change
        prev = x.extent.end.offset; open_ = True; first = True
        for o in ops:
            s = _strip(o)
            a, b = o.extent.start.offset, o.extent.end.offset
            if _strict(s.type):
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
            if sp[j:j + 2] == ["::", "npos"]: self.put(a, toks[j + 1].extent.end.offset, NPOS); i = j + 2; continue
            if sp[j:j + 2] == ["::", "size_type"]: self.put(a, toks[j + 1].extent.end.offset, "std::size_t"); i = j + 2; continue
            if sp[j:j + 1] == ["::"]: raise No(f"line {toks[i].location.line}: std::string::{sp[j + 1]}")
            if sp[j:j + 1] in (["*"],): raise No(f"line {toks[i].location.line}: a pointer to a string")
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
    try:
        s.changed(); s.uses(); s.types()
    except (No, IndexError, AttributeError, ValueError, StopIteration) as e:      # (a form this does not know)
        why.append(str(e))
        if ar.DEBUG: print(f"    [strs] left as written: {e}", file=sys.stderr)
        return 0
    ed = list(s.edits)
    if b"topstack/str.hpp" not in src: ed.append((0, 0, "#include <topstack/str.hpp>\n"))
    if b"topstack/stack.hpp" not in src: ed.append((0, 0, "#include <topstack/stack.hpp>\n"))
    if b"<cstdio>" not in src and any("stdout" in e[2] for e in ed): ed.append((0, 0, "#include <cstdio>\n"))
    try: _apply(path, src, ed)
    except Exception as e:
        path.write_bytes(src); why.append(f"overlapping changes ({e})"); return 0
    if ar.refused(path, src, flags, "strs"): why.append("the converted text did not compile"); return 0
    return len(ed)

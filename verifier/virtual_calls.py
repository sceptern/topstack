"""V91, V93: certifies virtual functions. The user's file stays as it is; a copy of it without `virtual` is certified.

TRUSTED. The claim: the original does what the copy does, so if the copy never faults, neither does the original. Nothing is compiled from the copy.

    struct Shape { virtual int area() const; };       struct topstackv_Shape { int topstackv_kind = 0; <the fields of all the classes> };
    struct Circle : Shape { int area() const ...      static int topstackv_Circle_area(topstackv_Shape* topstackv_this, int topstackv_kind) ...
    topstack::make<Circle>()                          topstack::make<topstackv_Shape>(topstackv_Shape{1, <first values>})
    p->area()                                         topstackv_any_Shape_area(p, p->topstackv_kind)

`topstackv_any_Shape_area` tests the kind and calls that class's function. The provers know nothing about a kind, so any of them may run.

What this rests on, and where it is checked:

- C1  The list of overrides is complete (classes). Every class of a family is in this file, in its unnamed namespace, so no other file can add one, and
      every class of the translation unit that names one of them as its base is in the list.
- C2  An object's class never changes, and `topstackv_kind` is written once, where the object is made (visit). There are two ways to get an object:
      `make<C>(...)` (or `heap_new<C>(...)`) and `C x(...);`. Copying, assigning, casting (to `void*` too), placement new and `delete` are refused.
- C3  A call reads the object. In the original a call through a null or dead pointer faults, also when the function never looks at a field. So the call passes
      `p->topstackv_kind`, which the checker has to prove readable. Without it the null test at the top of each function would hide the fault.
- C4  Nothing is overlooked. No name of a class, field or method of a family is left in the copy: they all get new names, so a use that `visit` missed
      doesn't compile there, and `accounted` refuses the file if such a name could have meant something else.
- C5  A method's body means the same as a function after the last class: every name in it that isn't a member's or its own has one meaning in the file
      (`same_names`), and no `#define` or `#include` stands between the classes (run).
- C6  A constructor `C(args)` is a function, called where the object is new, before anything can see it: right after `C x(args);` or `heap_new`, or after the null test that
      has to follow `make`. It does what C++ does: the base's constructor, the fields in the order they are declared, the body (built). No field is read before it is set, and the
      object isn't used in any other way before its constructor ends: its class is another one until then.

- C7  (V94) A deleted object may be found through a leftover pointer: Surface.v then says that it stays as it was until a `heap_new` of its type takes the slot. That is not so
      if the class has a destructor: it makes the object one of its base class, and a virtual call may then find no body. With a constructor, the copy has written the first
      values before the constructor's function runs, and the original has not. So the struct of such a family gets a field `topstackv_strict`, which Surface.v's `dl_flds` refuses by its name: the older rule stays,
      where nothing uses a deleted pointer.

- C8  (V102) A text (`topstack::Str`) is a plain value: a parameter, a result or a field of that type is copied over as it stands. A field has no first value in the original,
      where C++ makes it empty; the copy's object starts with `topstack::Str()`, the same empty text. What the text's characters are, and that they still live, the checker follows in the copy.

Losing `const` changes nothing: the compiler has checked it in the original, and two overloads that differ in it alone don't compile in the copy.

Refused, each with its reason: see the `Refused` in `classes`, `members`, `method`, `built` and `visit`.
"""
from __future__ import annotations
import bisect
import re
import tempfile
from pathlib import Path
from clang import cindex as cl

K, TK = cl.CursorKind, cl.TypeKind
CLASS = (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE, K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION, K.UNION_DECL)
VARS = (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL)
NUMBERS = {TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG, TK.SHORT, TK.USHORT, TK.CHAR_S, TK.SCHAR, TK.UCHAR, TK.BOOL, TK.FLOAT, TK.DOUBLE}
CHARS = {TK.CHAR_S, TK.SCHAR, TK.UCHAR}
LITERAL = re.compile(r"[-+(\s]*(?:true|false|nullptr|NULL|[\d.](?:[eEpP][-+]|[\da-zA-Z.'])*|'(?:\\.|[^'\\])[^'\\]*')[)\s]*")
CASTS = {K.CXX_STATIC_CAST_EXPR, K.CXX_REINTERPRET_CAST_EXPR, K.CXX_CONST_CAST_EXPR, K.CXX_DYNAMIC_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.CSTYLE_CAST_EXPR}
NAMES = (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.TYPE_REF, K.TEMPLATE_REF, K.NAMESPACE_REF, K.MEMBER_REF, K.LABEL_REF, K.OVERLOADED_DECL_REF)


class Refused(Exception):
    def __init__(self, node, why): super().__init__(why); self.line = node.location.line; self.why = why


def kids(c): return list(c.get_children())
def canon(t): return t.get_canonical()
def is_str(t): t = canon(t); return t.kind == TK.RECORD and t.spelling == "topstack::Str" and in_topstack(t.get_declaration())      # V102: a text, by value
def noref(t): t = canon(t); return canon(t.get_pointee()) if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t
def is_ref(t): return canon(t).kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE)
def defn(c): return c.get_definition() or c
def in_file(c, path): return c.location.file is not None and c.location.file.name == str(path)


def in_topstack(c):
    p = c.semantic_parent
    while p is not None and p.kind != K.TRANSLATION_UNIT:
        if p.kind == K.NAMESPACE and p.spelling == "topstack": return True
        p = p.semantic_parent
    return False


def walk(c, up=()):
    yield c, up
    for k in c.get_children(): yield from walk(k, (*up, c))


def bases(d): return [defn(b.type.get_declaration()) for b in kids(d) if b.kind == K.CXX_BASE_SPECIFIER]
def plain(e):
    """e without the conversions and parentheses around it."""
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(kids(e)) == 1: e = kids(e)[0]
    return e


def polymorphic(d, seen=()):
    return any(m.kind in (K.CXX_METHOD, K.DESTRUCTOR) and m.is_virtual_method() for m in kids(d)) or any(polymorphic(b, (*seen, d.hash)) for b in bases(d) if b.hash not in seen)


def families(tu, include):
    """The class families with a virtual function that the project's own files declare: root's hash -> its classes, in the file's order."""
    ours = [c for c in kids(tu.cursor) if c.location.file is not None and not c.location.is_in_system_header and not Path(c.location.file.name).resolve().is_relative_to(include / "topstack")]
    found = [c for top in ours for c, _ in walk(top) if c.kind in CLASS and c.is_definition()]
    if not any(polymorphic(d) for d in found): return []
    group = {d.hash: {d.hash} for d in found}
    for d in found:
        for b in bases(d):
            if b.hash in group and group[b.hash] is not group[d.hash]:
                both = group[b.hash] | group[d.hash]
                for h in both: group[h] = both
    by, out = {d.hash: d for d in found}, []
    for g in {id(g): g for g in group.values()}.values():
        if any(polymorphic(by[h]) for h in g): out.append([d for d in found if d.hash in g])
    return out


def names_family(x, hashes):
    """x is, holds, points to or calls something of one of these classes."""
    def leads(t):
        t = noref(t)
        while t.kind in (TK.POINTER, TK.CONSTANTARRAY): t = canon(t.get_pointee() if t.kind == TK.POINTER else t.element_type)
        return t.kind == TK.RECORD and (defn(t.get_declaration()).hash in hashes or any(leads(t.get_template_argument_type(i)) for i in range(t.get_num_template_arguments())))
    r = x.referenced
    return r is not None and (defn(r).hash in hashes or r.semantic_parent is not None and defn(r.semantic_parent).hash in hashes) or leads(x.type)


def calls(tu, path, include, certified):
    """The families that certified code uses (certified() gives its functions and structs): each has to be translated. A family that only ordinary code
    uses stays ordinary code, as before."""
    found = families(tu, include)
    if not found: return []
    code = list(certified())
    if not code: return []
    code += [c for top in kids(tu.cursor) if in_file(top, path) for c, _ in walk(top) if c.kind in (K.FUNCTION_TEMPLATE, K.CLASS_TEMPLATE)]
    used, grew = [], True
    while grew:
        grew = False
        for f in found:
            hashes = {d.hash for d in f}
            if f in used or not (any(o.hash in hashes or any(names_family(x, hashes) for x, _ in walk(o)) for o in code)): continue
            used.append(f); code += f; grew = True
    return used


class Method:
    """A method or a constructor. d: as declared in the class; full: with its body, or None (`= 0`)."""
    def __init__(self, d, cls, new=None):
        self.d, self.cls, self.name, self.new = d, cls, d.spelling, new; self.virtual = new is None and d.is_virtual_method(); self.pure = new is None and d.is_pure_virtual_method()
        self.full = None if self.pure else d.get_definition()
        self.params = [p for p in kids(self.full or d) if p.kind == K.PARM_DECL]
        self.first = [next((e for e in kids(p) if e.kind.is_expression()), None) for p in kids(d) if p.kind == K.PARM_DECL]        # default arguments


class Class:
    def __init__(self, d, tag, kind, parent):
        self.d, self.tag, self.kind, self.name, self.parent = d, tag, kind, d.spelling, parent
        self.below, self.fields, self.methods, self.new, self.unset, self.defaulted = [], [], {}, [], [], False         # unset: fields without a first value
        self.special = False                                              # has a constructor or a destructor (C7)

    def find(self, name):
        """The method that runs for an object of exactly this class."""
        return self.methods.get(name) or (self.parent.find(name) if self.parent else None)

    def names(self): return {*self.methods, *(self.parent.names() if self.parent else ())}
    def abstract(self): return any(self.find(n).pure for n in self.names())


class Rewrite:
    def __init__(self, tu, path):
        self.tu, self.path, self.src = tu, path, path.read_bytes()
        self.starts = [0] + [m.end() for m in re.finditer(rb"\n", self.src)]
        self.cls, self.roots, self.fields, self.methods = {}, [], {}, {}       # by hash
        self.seen, self.back, self.done, self.todo = set(), {}, {}, []           # places of names that are accounted for; new name -> the user's
        self.quiet, self.building = False, None                                    # building: the class whose constructor is being looked at
        self.news, self.outer = {}, []                                              # constructors by hash; methods written outside their class

    def text(self, c): return self.src[c.extent.start.offset:c.extent.end.offset].decode(errors="replace")

    # ---- the classes (C1)
    def classes(self, family):
        root = [d for d in family if not bases(d)]
        for d in family:
            here = f"`{d.spelling or 'this class'}`"
            if d.kind not in (K.STRUCT_DECL, K.CLASS_DECL): raise Refused(d, f"{here}: a template or union with virtual functions isn't supported")
            if not in_file(d, self.path): raise Refused(d, f"{here}, a class with virtual functions, is in {Path(d.location.file.name).name}: a class family has to be in one file so far")
            p = d.semantic_parent
            if p.kind != K.NAMESPACE or p.spelling or p.semantic_parent.kind != K.TRANSLATION_UNIT:
                raise Refused(d, f"put {here} in an unnamed namespace (`namespace {{ ... }}`), outside functions and classes: then no other file can add a class to its family, and the list of overrides is complete")
            bs = [b for b in kids(d) if b.kind == K.CXX_BASE_SPECIFIER]
            if len(bs) > 1: raise Refused(d, f"{here}: multiple inheritance isn't supported")
            for b in bs:
                if cl.conf.lib.clang_isVirtualBase(b): raise Refused(d, f"{here}: virtual inheritance isn't supported")
                if b.access_specifier != cl.AccessSpecifier.PUBLIC: raise Refused(d, f"{here}: only public inheritance is supported")
                up = defn(b.type.get_declaration())
                if up.hash not in {x.hash for x in family}: raise Refused(d, f"{here}: its base `{up.spelling}` isn't a class of this file")
        tag = f"topstackv_{root[0].spelling}"
        self.back[tag] = root[0].spelling
        made = []
        for i, d in enumerate(sorted(family, key=lambda d: (d.hash != root[0].hash, d.extent.start.offset))):
            up = self.cls[bases(d)[0].hash] if i else None
            c = Class(d, tag, i, up); made.append(c); self.cls[d.hash] = c
            while up is not None: up.below.append(c); up = up.parent
        self.roots.append((made, sorted(family, key=lambda d: d.extent.start.offset)))

    def overrides(self, made):
        for c in made: self.members(c)
        for c in made[1:]:
            for m in c.methods.values():
                up = c.parent.find(m.name)
                if up is None: continue
                if not (up.virtual and m.virtual) or self.shape(m) != self.shape(up): raise Refused(m.d, f"`{c.name}::{m.name}` has the name of `{up.cls.name}::{m.name}` but doesn't override it: give it another name")

    def members(self, c):
        a, b = c.d.extent.start.offset, c.d.extent.end.offset
        for m in kids(self.tu.cursor):
            if m.kind == K.MACRO_INSTANTIATION and in_file(m, self.path) and a <= m.extent.start.offset < b and m.spelling != "NULL": raise Refused(m, f"the macro `{m.spelling}` isn't supported inside a class with virtual functions")
        self.seen.add(c.d.location.offset)
        for w in c.d.get_tokens():
            if w.spelling in ("__attribute__", "__attribute", "alignas", "asm", "__asm__", "__asm", "volatile"): raise Refused(w, f"`{w.spelling}` isn't supported in a class with virtual functions")
        for x, _ in walk(c.d):
            if x.kind.is_attribute() and x.kind not in (K.CXX_FINAL_ATTR, K.CXX_OVERRIDE_ATTR): raise Refused(x if x.location.line else c.d, "attributes aren't supported in a class with virtual functions")
        for x in kids(c.d):
            if x.kind in (K.FIELD_DECL, K.CXX_METHOD): self.seen |= {y.location.offset for y in kids(x) if y.kind == K.TYPE_REF}       # spell() writes them anew
            if x.kind == K.CXX_BASE_SPECIFIER: self.seen.add(kids(x)[-1].location.offset)
            elif x.kind in (K.CXX_ACCESS_SPEC_DECL, K.CXX_FINAL_ATTR): pass
            elif x.kind == K.FIELD_DECL: c.fields.append((x, self.field(c, x)))
            elif x.kind == K.CXX_METHOD: self.method(c, x)
            elif x.kind == K.CONSTRUCTOR: c.special = True; self.constructor(c, x)
            elif x.kind == K.DESTRUCTOR:
                c.special = True
                full = x.get_definition()
                if not x.is_default_method() and (full is None or any(k.kind != K.COMPOUND_STMT or kids(k) for k in kids(full) if k.kind != K.TYPE_REF and not k.kind.is_attribute())):
                    raise Refused(x, f"`{c.name}`: a destructor that does something isn't supported in a class with virtual functions: objects made with `make` end with their Scope")
                self.seen |= {w.extent.start.offset for w in x.get_tokens()}
                if full is not None and full != x: self.outer.append(full); self.seen |= {w.extent.start.offset for w in full.get_tokens()}
            else: raise Refused(x, f"`{c.name}`: a class with virtual functions may only have fields, methods and constructors")
        if c.unset and (not c.new or c.defaulted): raise Refused(c.unset[0], f"give `{c.unset[0].spelling}` a plain first value: `= {self.zero(c.unset[0].type)};`")

    def field(self, c, f):
        """The field's first value, a literal."""
        t = canon(f.type); e = [k for k in kids(f) if k.kind.is_expression()]
        if not f.spelling or f.is_bitfield() or f.is_mutable_field(): raise Refused(f, "bit fields, `mutable` and unnamed fields aren't supported in a class with virtual functions")
        if is_str(t) and all(k.kind == K.CALL_EXPR and k.extent.start.offset >= f.location.offset for k in e):                              # V102: it starts empty, here and there
            if self.src[f.location.offset + len(f.spelling):f.extent.end.offset].strip(): raise Refused(f, f"write `topstack::Str {f.spelling};`: a text field starts empty, and a constructor may set it")
            new = f"topstackv_{c.name}_{f.spelling}"; self.fields[f.hash] = new; self.back[new] = f.spelling; self.seen.add(f.location.offset)
            return "topstack::Str()"
        if t.kind not in NUMBERS and not (t.kind == TK.POINTER and canon(t.get_pointee()).kind in NUMBERS | {TK.RECORD}): raise Refused(f, f"`{f.spelling}`: a class with virtual functions may only have numbers and pointers as fields so far, and texts (`topstack::Str`)")
        if len(e) == 1 and e[0].kind == K.INIT_LIST_EXPR and len(kids(e[0])) == 1: e = kids(e[0])
        new = f"topstackv_{c.name}_{f.spelling}"
        self.fields[f.hash] = new; self.back[new] = f.spelling; self.seen.add(f.location.offset)
        if not e: c.unset.append(f); return self.zero(t)                          # the constructors have to set it (built)
        if len(e) != 1 or not LITERAL.fullmatch(self.text(e[0])): raise Refused(f, f"give `{f.spelling}` a plain first value: `= {self.zero(t)};`")
        return self.text(e[0])

    def zero(self, t): t = canon(t); return {TK.POINTER: "nullptr", TK.BOOL: "false", TK.DOUBLE: "0.0", TK.FLOAT: "0.0f"}.get(t.kind, "topstack::Str()" if is_str(t) else "0")

    def method(self, c, d):
        m = Method(d, c); here = f"`{c.name}::{m.name}`"
        if not re.fullmatch(r"[A-Za-z_]\w*", m.name): raise Refused(d, f"{here}: operators aren't supported in a class with virtual functions")
        self.body_of(m, here)
        if d.is_static_method() or d.type.is_function_variadic(): raise Refused(d, f"{here}: static and variadic methods aren't supported in a class with virtual functions")
        if m.name in c.methods: raise Refused(d, f"{here}: two methods of one name aren't supported in a class with virtual functions")
        if canon(d.type).get_ref_qualifier() != cl.RefQualifierKind.NONE: raise Refused(d, f"{here}: `&` and `&&` after the parameters aren't supported")
        self.shape(m)                                                           # refuses what it can't spell
        c.methods[m.name] = m; self.methods[d.hash] = m; self.seen.add(d.location.offset)
        if m.full is not None: self.methods[m.full.hash] = m

    def body_of(self, m, here):
        """Finds the body, in the class or outside it."""
        if m.full is None or m.full != m.d: self.seen |= {y.location.offset for p in kids(m.d) if p.kind == K.PARM_DECL for y, _ in walk(p)}        # names in a declaration alone mean nothing
        if not m.pure and m.full is None: raise Refused(m.d, f"{here} has no body in this file")
        if m.full is not None and m.full != m.d:
            if not in_file(m.full, self.path) or m.full.lexical_parent.kind not in (K.NAMESPACE, K.TRANSLATION_UNIT): raise Refused(m.d, f"{here}: its body has to be in this file, outside other code")
            self.outer.append(m.full); self.seen |= {m.full.location.offset} | {y.location.offset for y in kids(m.full) if y.kind == K.TYPE_REF}
        elif m.pure and m.d.get_definition() is not None: raise Refused(m.d, f"{here}: a function that is `= 0` and has a body isn't supported")
        for e in m.first:
            if e is not None and not LITERAL.fullmatch(self.text(e)): raise Refused(e, f"{here}: a default argument has to be a plain value here")

    def constructor(self, c, d):
        here = f"the constructor of `{c.name}`"; ps = [p for p in kids(d) if p.kind == K.PARM_DECL]
        self.seen |= {d.location.offset} | {y.location.offset for p in ps for y in kids(p) if y.kind == K.TYPE_REF}
        if d.is_deleted_method(): return
        if d.is_default_method(): c.defaulted |= not ps; return                      # a copy or a move, and those are refused where they are used
        if any(self.family(p.type) is not None for p in ps): raise Refused(d, f"{here} takes an object of a class with virtual functions, not a pointer to one: copying such objects isn't supported")
        m = Method(d, c, len(c.new)); self.body_of(m, here); self.shape(m); c.new.append(m); self.news[d.hash] = m; self.news[m.full.hash] = m

    def spell(self, t, node, result=False):
        """A parameter's or result's type in the copy."""
        u = canon(t); r = "&" if u.kind == TK.LVALUEREFERENCE else ""
        if r: u = canon(u.get_pointee())
        name = re.sub(r"\b(?:const|__restrict) ?|\(anonymous namespace\)::", "", u.spelling).strip()
        if u.kind in NUMBERS or result and not r and u.kind == TK.VOID or not r and is_str(u): return name + r
        to = canon(u.get_pointee()) if u.kind == TK.POINTER else u
        d = defn(to.get_declaration()) if to.kind == TK.RECORD else None
        if d is not None and d.hash in self.cls and (r or u.kind == TK.POINTER) and not (r and (u.kind == TK.POINTER or result)): return self.cls[d.hash].tag + ("*" if u.kind == TK.POINTER else "&")
        if u.kind == TK.POINTER and not r and (to.kind in NUMBERS - CHARS or d is not None and in_file(d, self.path) and d.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)): return name.replace(" *", "*")
        if r and not result and d is not None and name.startswith("topstack::") and not self.mentions(u): return name + r
        raise Refused(node, f"the type `{t.spelling}` isn't supported here, in a class with virtual functions: use numbers, texts (`topstack::Str`, by value), pointers to numbers and to structs of this file, and buffers as `&`")

    def shape(self, m):
        return "void" if m.new is not None else self.spell(m.d.result_type, m.d, True), [self.spell(p.type, p) for p in m.params], m.d.is_const_method()

    # ---- uses
    def family(self, t):
        """The class t is an object of, or None."""
        t = noref(t)
        return self.cls.get(defn(t.get_declaration()).hash) if t.kind == TK.RECORD else None

    def mentions(self, t): return bool(re.search(r"\(anonymous namespace\)::(?:" + "|".join(re.escape(c.name) for c in self.cls.values()) + r")\b", canon(t).spelling))

    def simple(self, t):
        """An object, a pointer to one, or a reference to either."""
        t = noref(t)
        return self.family(t.get_pointee() if t.kind == TK.POINTER else t) is not None and not (t.kind == TK.POINTER and is_ref(t.get_pointee()))

    def visit(self, x, up, me, out):
        """The changes (from, to, pieces) for x and everything in it. me: `->` or `.` in a method of a family, by what topstackv_this is there."""
        f, k, t = x.referenced, x.kind, x.type
        if k in NAMES and f is not None and not (defn(f).hash in self.cls or f.hash in self.fields or f.hash in self.methods): self.seen.add(x.location.offset)
        if k.is_declaration() and x.hash not in self.cls and defn(x).hash not in self.cls: self.seen.add(x.location.offset)
        real = [p for p in up if p.kind not in (K.UNEXPOSED_EXPR, K.PAREN_EXPR)]
        if k in CLASS and defn(x).hash in self.cls:                                                     # a declaration before the definition
            if x.is_definition() or up and up[-1].kind != K.NAMESPACE: raise Refused(x, f"declare `{x.spelling}` in a statement of its own")
            self.seen.add(x.location.offset); out.append((x.extent.start.offset, x.extent.end.offset, [f"struct {self.cls[defn(x).hash].tag}"])); return
        if k == K.VAR_DECL and me and x.storage_class != cl.StorageClass.NONE: raise Refused(x, f"`{x.spelling}`: a `static` or `extern` variable in a method of a class with virtual functions isn't supported")
        if k == K.LAMBDA_EXPR and me: raise Refused(x, "a lambda inside a method of a class with virtual functions isn't supported")
        if k in CASTS and (self.mentions(t) or any(self.mentions(y.type) for y in kids(x))): raise Refused(x, ("`dynamic_cast`" if k == K.CXX_DYNAMIC_CAST_EXPR else "a cast") + " of an object with virtual functions isn't supported")
        if k == K.UNEXPOSED_EXPR and canon(t).kind == TK.POINTER and canon(t.get_pointee()).kind == TK.VOID and any(self.mentions(y.type) for y in kids(x)): raise Refused(x, "a pointer to an object with virtual functions can't become a `void*`")
        if k in (K.CXX_NEW_EXPR, K.CXX_DELETE_EXPR, K.CXX_TYPEID_EXPR) and (self.mentions(t) or any(self.mentions(y.type) for y in kids(x))): raise Refused(x, "`new`, `delete` and `typeid` aren't supported for a class with virtual functions: use `topstack::make`")
        if (k in VARS or k.is_expression()) and self.mentions(t) and not self.simple(t) and canon(noref(t)).kind != TK.FUNCTIONPROTO \
                and not (canon(t).kind == TK.POINTER and canon(t.get_pointee()).kind == TK.FUNCTIONPROTO and up and up[-1].kind == K.CALL_EXPR):
            raise Refused(x, f"`{t.spelling}`: only plain variables, parameters and fields, `{next(iter(self.cls.values())).name}*` or `&`, may lead to an object with virtual functions")
        if k == K.FUNCTION_DECL and self.mentions(x.result_type) and not (canon(x.result_type).kind == TK.POINTER and self.simple(x.result_type)): raise Refused(x, f"`{x.spelling}` returns an object with virtual functions: return a pointer to it")
        if k in VARS or k == K.FUNCTION_DECL: self.constant(x, out)
        if k == K.FIELD_DECL and self.family(t) is not None: raise Refused(x, f"`{x.spelling}`: an object with virtual functions can't be a field: use a pointer")
        if k == K.PARM_DECL and self.family(t) is not None and not is_ref(t): raise Refused(x, f"`{x.spelling}`: an object with virtual functions can't be passed by value (only its base part would arrive): use a pointer or `&`")
        if k == K.VAR_DECL and self.family(t) is not None and not is_ref(t): return self.local(x, up, me, out)
        if k == K.TYPE_REF and f is not None and defn(f).hash in self.cls: return self.type_name(x, up, out)
        if k == K.CALL_EXPR and f is not None:
            if f.hash in self.methods: return self.call(x, up, me, out)
            if f.kind == K.CONSTRUCTOR and defn(f.semantic_parent).hash in self.cls or f.spelling == "operator=" and defn(f.semantic_parent).hash in self.cls: raise Refused(x, "an object with virtual functions can't be copied or assigned (only the part its variable's class has would arrive)")
            if f.spelling == "heap_delete" and in_topstack(f) and canon(kids(x)[-1].type).kind == TK.POINTER and self.simple(kids(x)[-1].type):      # it finds the object's own pool, by its class;
                self.seen |= {y.location.offset for y, _ in walk(kids(x)[0])}; return self.visit(kids(x)[-1], (*up, x), me, out)          # no destructor does anything (members)
            if (f.get_num_template_arguments() > 0 or f.semantic_parent is not None and f.semantic_parent.kind in (K.CLASS_TEMPLATE,)) and (self.mentions(t) or any(self.mentions(a.type) for a in kids(x))): return self.make(x, up, me, out)
        if k == K.MEMBER_REF_EXPR and f is not None:
            if f.hash in self.fields:
                own, name = self.base(x), self.fields[f.hash]; self.seen.add(x.location.offset); end = x.location.offset + len(f.spelling)
                if any(y.kind == K.TYPE_REF for y in kids(x)): raise Refused(x, f"write `{f.spelling}` without a class name before it")
                if own is None: out.append((x.extent.start.offset, end, [f"topstackv_this{me}{name}"])); return
                out.append((x.location.offset, end, [name]))
            elif f.hash in self.methods: raise Refused(x, f"`{f.spelling}` can only be called")
            elif f.semantic_parent is not None and defn(f.semantic_parent).hash in self.cls: raise Refused(x, f"`{f.spelling}` can't be used on an object with virtual functions")
        if k == K.DECL_REF_EXPR and f is not None and (f.hash in self.methods or f.hash in self.fields): raise Refused(x, "a pointer to a member isn't supported in a class with virtual functions")
        if k == K.CXX_THIS_EXPR and me:
            if self.building: raise Refused(x, "`this` can't be handed on in a constructor of a class with virtual functions: the object isn't complete yet")
            if me == ".": raise Refused(x, "`this` can't be handed on in a method that is called on a local object")
            out.append((x.extent.start.offset, x.extent.end.offset, ["topstackv_this"])); return
        if k.is_expression() and self.family(t) is not None and k not in (K.UNEXPOSED_EXPR, K.PAREN_EXPR):
            # an object, not a pointer to one: it has a name or is `*p`, and is used in place
            p = real[-1] if real else None
            if k not in (K.DECL_REF_EXPR, K.UNARY_OPERATOR): raise Refused(x, "an object with virtual functions can only be used through a variable or a pointer to it")
            called = p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and not any(q.kind == K.PARM_DECL and self.family(q.type) is not None and not is_ref(q.type) for q in kids(p.referenced))
            if not (p is not None and (p.kind == K.MEMBER_REF_EXPR or p.kind == K.UNARY_OPERATOR and self.text(p).startswith("&") or p.kind == K.VAR_DECL and is_ref(p.type) or called)):
                raise Refused(x, "an object with virtual functions can only have its fields and methods used, be passed as `&`, or have its address taken")
        for y in kids(x): self.visit(y, (*up, x), me, out)

    def base(self, x):
        """What stands before `->` or `.`; None for this object, named or not."""
        b = [y for y in kids(x) if y.kind != K.TYPE_REF]
        return None if not b or plain(b[0]).kind == K.CXX_THIS_EXPR else b[0]

    def constant(self, x, out):
        """`const T*` and `const Shape&` lose their const: the subset has no such types."""
        t = canon(x.result_type if x.kind == K.FUNCTION_DECL else x.type)
        to = canon(t.get_pointee()) if t.kind == TK.POINTER else noref(t)
        if not to.is_const_qualified() or not (t.kind == TK.POINTER and (to.kind == TK.RECORD and in_file(to.get_declaration(), self.path) or to.kind in NUMBERS - CHARS) or self.family(t) is not None): return
        for w in x.get_tokens():
            if w.extent.start.offset >= x.location.offset or w.spelling in ("*", "&", "<"): break
            if w.spelling == "const": out.append((w.extent.start.offset, w.extent.end.offset, [""]))

    def type_name(self, x, up, out):
        p = up[-1]
        t = p.result_type if p.kind == K.FUNCTION_DECL else p.type if p.kind in VARS else None
        c = self.cls[defn(x.referenced).hash]
        if t is None or not self.simple(t): raise Refused(x, f"`{c.name}` can't be used here: only in the type of a variable, a parameter, a field or a result, and in `topstack::make<{c.name}>()`")
        self.seen.add(x.location.offset); out.append((x.location.offset, x.location.offset + len(c.name), [c.tag]))

    def object(self, c):
        made = next(m for m, _ in self.roots if c in m)
        return f"{{{', '.join([str(c.kind), *(v for k in made for _, v in k.fields), *(['0'] if any(k.special for k in made) else [])])}}}"

    def arguments(self, xs, m, up, me, out):
        """The arguments of a call of m as pieces, each with its comma before it. The ones that are left out are the default ones of its declaration."""
        given = [a for a in xs if not (a.kind == K.UNEXPOSED_EXPR and not kids(a) and not list(a.get_tokens()))]; pieces = []
        for a in given:
            for y, _ in walk(a):
                if y.kind in (K.COMPOUND_ASSIGNMENT_OPERATOR, K.LAMBDA_EXPR) or y.kind in (K.BINARY_OPERATOR, K.UNARY_OPERATOR) and re.search(r"(?<![=<>!])=(?!=)|\+\+|--", self.text(y)): raise Refused(y, "an argument that changes a variable isn't supported in a call of a method or a constructor: do that before the call")
            self.visit(a, up, me, out); pieces += [", ", (a.extent.start.offset, a.extent.end.offset)]
        for e in m.first[len(given):]:
            if e is None: raise Refused(up[-1], "an argument is missing")
            pieces += [", ", self.text(e)]
        return pieces

    def maker(self, c, n, at):
        """The constructor that runs for a new c with n arguments, or None if there is nothing to run: the first values are in place already (object)."""
        fit = [m for m in c.new if len(m.first) >= n and all(e is not None for e in m.first[n:])]
        if n == 0 and c.defaulted and fit or len(fit) > 1: raise Refused(at, f"`{c.name}` has more than one constructor for {n} argument{'s' * (n != 1)}, which isn't supported")
        if fit: return fit[0]
        if n or c.new and not c.defaulted: raise Refused(at, f"`{c.name}` has no constructor for {n} arguments")
        return self.maker(c.parent, 0, at) if c.parent else None

    def running(self, x, c):
        """The constructor that x, the making of a c, runs: the user's, or C++'s own without arguments, which runs the base's. C++'s own copies are refused."""
        if x.referenced is None or x.referenced.kind != K.CONSTRUCTOR or any(self.family(a.type) for a in x.get_arguments()): raise Refused(x, "an object with virtual functions can't be copied, also not as the base of a new one")
        if x.referenced.hash in self.news: return self.news[x.referenced.hash]
        if list(x.get_arguments()): raise Refused(x, f"this constructor of `{c.name}` isn't supported")
        return self.maker(c, 0, x)

    def local(self, x, up, me, out):
        """`C x;` and `C x(args);`"""
        c = self.family(x.type); end = x.location.offset + len(x.spelling); ks = kids(x)
        if not up or up[-1].kind != K.DECL_STMT or x.storage_class != cl.StorageClass.NONE or x.tls_kind != cl.TLSKind.NONE: raise Refused(x, f"`{x.spelling}`: an object with virtual functions is made with `topstack::make` or is a plain local variable")
        rest = self.src[end:x.extent.end.offset].strip()
        if [y.kind for y in ks] != [K.TYPE_REF, K.CALL_EXPR] or ks[1].referenced.kind != K.CONSTRUCTOR or rest and (rest[:1], rest[-1:]) not in ((b"(", b")"), (b"{", b"}")) or any(self.family(a.type) for a in ks[1].get_arguments()):
            raise Refused(x, f"write `{c.name} {x.spelling};` or `{c.name} {x.spelling}(...);`: an object with virtual functions can't be copied (only the part its variable's class has would arrive)")
        m = self.running(ks[1], c)
        if any(y.referenced is not None and y.referenced.hash == x.hash for y, _ in walk(ks[1])): raise Refused(x, f"`{x.spelling}` can't be used to make itself")
        if len(up) < 2 or up[-2].kind != K.COMPOUND_STMT or len(kids(up[-1])) != 1: raise Refused(x, f"declare `{x.spelling}` in a statement of its own")
        self.constant(x, out); self.type_name(ks[0], (*up, x), out); out.append((end, x.extent.end.offset, [""]))
        run = [] if m is None else [f" {self.want(m, '.', False)}({x.spelling}, {x.spelling}.topstackv_kind", *self.arguments(ks[1].get_arguments(), m, (*up, x, ks[1]), me, out), ");"]
        at = up[-1].extent.end.offset; out.append((at, at, [f" {x.spelling}.topstackv_kind = {c.kind};", *run]))      # the other fields have their first values from the struct

    def make(self, x, up, me, out):
        """`topstack::make<C>(args)` and `topstack::heap_new<C>(args)`; the second never gives null."""
        t = canon(x.type); c = self.family(t.get_pointee()) if t.kind == TK.POINTER else None; callee, args, how = kids(x)[0], list(x.get_arguments()), x.referenced.spelling
        if how not in ("make", "heap_new") or c is None or not re.fullmatch(r"(?:::)?(?:topstack\s*::\s*)?" + how + r"\s*<\s*" + c.name + r"\s*>", self.text(callee)) or not in_topstack(x.referenced):
            raise Refused(x, f"an object with virtual functions is made with `topstack::make<{c.name if c else 'T'}>(...)` or `topstack::heap_new`, or is a plain local variable, and can't be given to a template")
        if any(self.family(a.type) for a in args): raise Refused(x, "an object with virtual functions can't be copied")
        if c.abstract(): raise Refused(x, f"`{c.name}` has a function without a body")
        self.seen |= {y.location.offset for y, _ in walk(callee)}
        m = self.maker(c, len(args), x); new = f"topstack::{how}<{c.tag}>({c.tag}{self.object(c)})"
        real = [q for q in up if q.kind not in (K.UNEXPOSED_EXPR, K.PAREN_EXPR)]
        if m is not None and how == "heap_new" and real[-1].kind == K.RETURN_STMT:      # `return heap_new<C>(args);`
            r = real[-1]; v = f"topstackv_made{x.extent.start.offset}"; a, b = ("", "") if len(real) > 1 and real[-2].kind == K.COMPOUND_STMT else ("{ ", " }"); e = re.compile(rb"\s*;").match(self.src, r.extent.end.offset)
            out.append((r.extent.start.offset, e.end(), [f"{a}{c.tag}* {v} = {new}; {self.want(m, '->', False)}({v}, {v}->topstackv_kind", *self.arguments(args, m, (*up, x), me, out), f"); return {v};{b}"])); return
        out.append((x.extent.start.offset, x.extent.end.offset, [new]))
        if m is None: return
        var = st = block = None
        if len(real) > 2 and real[-1].kind == K.VAR_DECL and real[-2].kind == K.DECL_STMT and len(kids(real[-2])) == 1 and real[-1].storage_class == cl.StorageClass.NONE: var, st, block = real[-1], real[-2], real[-3]
        after = [y for y in kids(block) if y.extent.start.offset >= st.extent.end.offset] if var is not None and block.kind == K.COMPOUND_STMT else None
        if how == "heap_new":
            if after is None: raise Refused(x, f"`{c.name}` has a constructor: write `{c.name}* p = topstack::heap_new<{c.name}>(...);` in a statement of its own, and then use `p`")
            at = st.extent.end.offset
        else:
            test = re.sub(r"\s+", "", self.text(kids(after[0])[0])) if after and after[0].kind == K.IF_STMT and len(kids(after[0])) == 2 else ""
            if var is None or test not in (f"!{var.spelling}", f"{var.spelling}==nullptr", f"nullptr=={var.spelling}", f"{var.spelling}==NULL"):
                raise Refused(x, f"`{c.name}` has a constructor: write `{c.name}* p = topstack::make<{c.name}>(...); if (!p) return ...;`, with the test right after it and without an `else`")
            at = re.compile(rb"\s*;|").match(self.src, after[0].extent.end.offset).end()
        if any(y.referenced is not None and y.referenced.hash == var.hash for a in args for y, _ in walk(a)): raise Refused(x, f"`{var.spelling}` can't be used to make itself")
        out.append((at, at, [f" {self.want(m, '->', False)}({var.spelling}, {var.spelling}->topstackv_kind", *self.arguments(args, m, (*up, x), me, out), ");"]))

    def call(self, x, up, me, out):
        m = self.methods[x.referenced.hash]; r = kids(x)[0]
        if r.kind != K.MEMBER_REF_EXPR: raise Refused(x, "a method is called as `p->f(...)`, `x.f(...)` or `f(...)`")
        fixed = any(y.kind == K.TYPE_REF for y in kids(r))                       # Shape::area(): that one, whatever the object is
        own = self.base(r); e = plain(own) if own is not None else None
        if own is None:
            how, who = me, ["topstackv_this"]
            if self.building and not self.calm(m): raise Refused(x, f"`{m.name}` can't be called in a constructor: it is virtual, or leads to a virtual call, and the object isn't complete yet")
        else:
            how = "->" if canon(own.type).kind == TK.POINTER else "."
            if how == "." and e.kind == K.UNARY_OPERATOR: e = plain(kids(e)[0]); how = "->"             # (*p).f()
            if e.kind != K.DECL_REF_EXPR or e.referenced.kind not in (K.VAR_DECL, K.PARM_DECL): raise Refused(x, f"give the object a name before calling `{m.name}` on it: `{m.cls.name}* p = ...; if (!p) return ...; p->{m.name}(...)`")
            self.visit(e, (*up, x, r), me, []); who = [(e.extent.start.offset, e.extent.end.offset)]
        if how is None or fixed != (b"::" in self.src[own.extent.end.offset if own is not None else x.extent.start.offset:r.location.offset]): raise Refused(x, "this way to call a method isn't supported")
        if fixed and m.pure: raise Refused(x, f"`{m.cls.name}::{m.name}` has no body")
        self.seen |= {r.location.offset} | {y.location.offset for y in kids(r) if y.kind == K.TYPE_REF}
        out.append((x.extent.start.offset, x.extent.end.offset, [f"{self.want(m, how, not fixed)}(", *who, ", ", *who, f"{how}topstackv_kind", *self.arguments(x.get_arguments(), m, (*up, x), me, out), ")"]))

    def calm(self, m, seen=()):
        """m makes no virtual call on its own object, and doesn't hand it on: so it may run before the object is complete."""
        if m.virtual or m in seen: return not m.virtual
        for x, up in walk(m.full):
            if x.kind == K.CXX_THIS_EXPR and next((u.kind for u in reversed(up) if u.kind not in (K.UNEXPOSED_EXPR, K.PAREN_EXPR)), None) != K.MEMBER_REF_EXPR: return False
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.hash in self.methods and kids(x) and kids(x)[0].kind == K.MEMBER_REF_EXPR and self.base(kids(x)[0]) is None \
                    and not self.calm(self.methods[x.referenced.hash], (*seen, m)): return False
        return True

    # ---- the functions
    def want(self, m, how, any_):
        """The function to call for m: its own, or the one that tests the kind when a class below has another."""
        over = [(c.kind, c.find(m.name)) for c in m.cls.below if c.find(m.name) is not m and not c.abstract()] if any_ and m.virtual else []
        if m.pure and not over: raise Refused(m.d, f"no class that can be made has a body for `{m.cls.name}::{m.name}`")
        name = f"topstackv_{'any_' if over else '' if m.new is None else f'new{m.new}_'}{m.cls.name}_{m.name}" + ("_o" if how == "." else "")
        if name not in self.done and not self.quiet:
            self.back[name] = f"{m.cls.name}::{m.name}" + (", any of its overrides" if over else ""); self.done[name] = None
            if over: self.done[name] = self.dispatch(name, m, over, how)
            else: self.todo.append((name, m, how))
        return name

    def head(self, name, m, how, params):
        return [at_line((m.full or m.d).location.line), f"static {self.shape(m)[0]} {name}({m.cls.tag}{'*' if how == '->' else '&'} topstackv_this, int topstackv_kind", *(y for p in params for y in (", ", *p)), ")"]

    def dispatch(self, name, m, over, how):
        """`if (kind == 1) { run Circle's } if (kind == 2) { run Square's } run Shape's`. The classes left out are the ones that have m itself. If m is `= 0`, there is none,
        and the last class needs no test: classes that can't be made are no objects' class."""
        result, types, _ = self.shape(m); args = ", ".join(["topstackv_this", "topstackv_kind", *(f"topstackv_p{i}" for i in range(len(types)))])
        def run(o, i):
            f = self.want(o, how, False)
            return f"{f}({args});" if result == "void" else f"{result} topstackv_x{i} = {f}({args}); return topstackv_x{i};"
        *some, last = [*over, *([] if m.pure else [(None, m)])]
        tests = [f"if (topstackv_kind == {k}) {{ {run(o, i)}{' return;' if result == 'void' else ''} }} " for i, (k, o) in enumerate(some, 1)]
        return self.head(name, m, how, [[f"{t} topstackv_p{i}"] for i, t in enumerate(types)]), [" { ", *tests, run(last[1], 0), " }"]

    def body(self, name, m, how):
        block = next(k for k in kids(m.full) if k.kind == K.COMPOUND_STMT); out, params = [], []
        for i, p in enumerate(m.params):
            self.visit(p, (m.d,), how, out); n = p.spelling or f"topstackv_p{i}"
            if any(e.kind.is_expression() for e in kids(p)): params.append([f"{self.spell(p.type, p)} {n}"])                 # without its default argument
            else: params.append([*self.render(p.extent.start.offset, p.extent.end.offset, out), "" if p.spelling else f" {n}"])
        start = []
        if m.new is not None: start = self.built(m, block, how, out)
        self.building = m.cls if m.new is not None else None
        self.visit(block, (m.d,), how, out); self.building = None
        # the checker wants a null test where a pointer is followed; the call has read the object, so this one never stops the program (C3)
        test = "{ if (topstackv_this == nullptr) { std::abort(); } " if how == "->" else "{ "
        parts = [y for q in start for y in (self.render(*q, out) if isinstance(q, tuple) else [q])]
        return self.head(name, m, how, params), [" ", test, *parts, *self.render(block.extent.start.offset + 1, block.extent.end.offset - 1, out), "}"]

    def built(self, m, block, how, out):
        """C6: what a constructor does before its body, as C++ orders it, and the check that every field is set before it is read."""
        c, up, ks = m.cls, (m.d,), [k for k in kids(m.full) if k.kind not in (K.PARM_DECL, K.NAMESPACE_REF) and not k.kind.is_attribute()]
        if m.full != m.d and ks and ks[0].kind == K.TYPE_REF and ks[0].location.offset < m.full.location.offset: ks = ks[1:]      # the C:: before its name
        base, first, pieces, self.building = None, {}, [], c
        while ks and ks[0].kind != K.COMPOUND_STMT:
            if ks[0].kind == K.MEMBER_REF and ks[0].referenced.hash in self.fields and len(ks) > 1: first[ks[0].referenced.hash] = (ks[0], ks[1])
            elif ks[0].kind == K.TYPE_REF and len(ks) > 1 and ks[1].kind == K.CALL_EXPR and c.parent and defn(ks[0].referenced).hash == c.parent.d.hash: base = ks[1]
            else: raise Refused(ks[0], f"the constructor of `{c.name}` may only give values to its fields and its base")
            self.seen.add(ks[0].location.offset); ks = ks[2:]
        def reads(x): return {y.referenced.hash for y, _ in walk(x) if y.kind == K.MEMBER_REF_EXPR and y.referenced is not None and y.referenced.hash in self.fields and self.base(y) is None}
        def calls_own(x): return any(y.kind == K.MEMBER_REF_EXPR and y.referenced is not None and y.referenced.hash in self.methods and self.base(y) is None for y, _ in walk(x))
        above = c.parent
        if above:
            if base is not None and (reads(base) or calls_own(base)): raise Refused(base, "a constructor can't use the object's fields and methods before its base is there")
            b = self.running(base, above) if base is not None else self.maker(above, 0, m.full)
            if b is not None: pieces += [f"{self.want(b, how, False)}(topstackv_this, topstackv_kind", *(self.arguments(base.get_arguments() if base is not None else [], b, (*up, base or m.full), how, out)), "); "]
        todo = {f.hash for f, _ in c.fields}
        for f, _ in c.fields:
            if f.hash in first:
                at, e = first[f.hash]
                if reads(e) & todo or calls_own(e): raise Refused(at, f"`{f.spelling}` is given a value that needs a field without one, or a method, before all fields are set (the order is the one the fields are declared in)")
                if is_str(f.type) and e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and e.extent.start.offset == at.location.offset:      # C8: `name(n)`, where clang shows the whole of it
                    a = list(e.get_arguments())
                    if len(a) > 1: raise Refused(at, f"`{f.spelling}`: give a text field one text")
                    e = a[0] if a else None
                if e is not None and e.kind == K.INIT_LIST_EXPR and len(kids(e)) < 2: e = kids(e)[0] if kids(e) else None
                if e is not None and (e.extent.start.offset >= e.extent.end.offset or not list(e.get_tokens())): e = None                                       # `value()`: zero
                if e is not None: self.visit(e, (*up, at), how, out)
                pieces += [f"topstackv_this{how}{self.fields[f.hash]} = ", (e.extent.start.offset, e.extent.end.offset) if e is not None else self.zero(f.type), "; "]
            if f.hash in first or f not in c.unset: todo.discard(f.hash)
        for st in kids(block):                                                    # `C(int v) { value = v; }`: the statements at the top, one after another
            if not todo: break
            a = kids(st) if st.kind == K.BINARY_OPERATOR and re.fullmatch(rb"\s*=\s*", self.src[kids(st)[0].extent.end.offset:kids(st)[1].extent.start.offset]) else None
            to = a[0].referenced.hash if a and a[0].kind == K.MEMBER_REF_EXPR and a[0].referenced is not None and self.base(a[0]) is None else None
            if (st.kind != K.DECL_STMT and to is None) or calls_own(st) or any(y.kind == K.LAMBDA_EXPR for y, _ in walk(st)) or reads(a[1] if to else st) & todo: break
            todo.discard(to)
        if todo:
            f = next(f for f, _ in c.fields if f.hash in todo)
            raise Refused(m.full, f"the constructor of `{c.name}` has to set `{f.spelling}` first, as in `{c.name}(...) : {f.spelling}(...)`, or the field needs a first value: `= {self.zero(f.type)};`")
        self.building = None
        return pieces

    # ---- the text
    def render(self, a, b, edits):
        """The original from a to b with the changes that lie in it: strings, lines (at_line), and (from, to) for what stays."""
        out, at = [], a
        for x, y, parts in sorted({(x, y, tuple(p)) for x, y, p in edits if a <= x and y <= b}, key=lambda e: (e[0], e[1] > e[0], -e[1])):
            if x < at: continue                                                  # it is in a part of the change before
            out.append((at, x)); at = y
            for p in parts: out += self.render(*p, [e for e in edits if (e[0], e[1]) != (x, y)]) if isinstance(p, tuple) else [p]
        return [*out, (at, b)]

    def run(self, found):
        if m := re.search(rb"\btopstackv_\w", self.src): raise Refused(at_line(self.line(m.start())), "names that start with `topstackv_` are the verifier's")
        for f in found: self.classes(f)
        for made, _ in self.roots: self.overrides(made)
        end = lambda d: re.compile(rb"\s*;").match(self.src, d.extent.end.offset)
        for _, ds in self.roots:
            for d in ds:
                if not end(d): raise Refused(d, f"end `{d.spelling}` with `}};`, and declare variables in statements of their own")
        last = max(end(ds[-1]).end() for _, ds in self.roots)                     # the functions are declared here, and written where the last method is
        final = max(self.outer, key=lambda d: d.extent.end.offset, default=None)
        a, b = min(ds[0].extent.start.offset for _, ds in self.roots), max(last, final.extent.end.offset if final else 0)
        if m := re.search(rb"^[ \t]*(?:#|%:|\?\?=)", self.src[a:b], re.M): raise Refused(at_line(self.line(a + m.end())), "no preprocessor lines (`#...`) between the first class with virtual functions and the last of their methods: put them before")
        for m in kids(self.tu.cursor):
            if m.kind == K.MACRO_INSTANTIATION and in_file(m, self.path) and m.spelling != "NULL" and any(d.extent.start.offset <= m.extent.start.offset < d.extent.end.offset for d in self.outer): raise Refused(m, f"the macro `{m.spelling}` isn't supported in a method of a class with virtual functions")
        edits = []
        for top in kids(self.tu.cursor):
            if in_file(top, self.path): self.outside(top, (), edits)
        for m in kids(self.tu.cursor):                                           # libclang gives everything that a macro makes the macro's place, so such a use can't be changed
            if m.kind == K.MACRO_INSTANTIATION and in_file(m, self.path):
                a, b = m.extent.start.offset, m.extent.end.offset
                if any(x < b and a < max(y, x + 1) and not (x < a and b < y) for x, y, _ in edits): raise Refused(m, f"an object with virtual functions can't be used through the macro `{m.spelling}`")
        while self.todo:                                                         # the functions that are called, and those they call
            name, m, how = self.todo.pop(); self.done[name] = self.body(name, m, how)
        self.quiet = True                                                        # the methods nobody calls are looked at too, for C4, but not printed
        every = [m for c in self.cls.values() for m in (*c.methods.values(), *c.new) if m.full is not None]
        for m in every: self.body("", m, "->"); self.same_names(m)
        self.accounted()
        self.uncalled = sorted((m.full.location.line, f"{m.cls.name}::{m.name}") for m in every if self.want(m, "->", False) not in self.done and self.want(m, ".", False) not in self.done)
        for x, _, parts in edits:
            if x < last and not (len(parts) == 1 and re.fullmatch(r"(?:struct )?(?:" + "|".join(made[0].tag for made, _ in self.roots) + ")|", parts[0])):
                raise Refused(at_line(self.line(x)), "code that uses an object with virtual functions stands before the last such class: put the classes first")
        for made, ds in self.roots:
            for d in ds:
                parts = [f"struct {made[0].tag};"] if d is ds[0] else []
                if d is ds[-1]:
                    strict = any(c.special for c in made)                                             # C7
                    parts += [at_line(made[0].d.location.line), f" struct {made[0].tag} {{ int topstackv_kind = 0; "]
                    for f, v in (x for c in made for x in c.fields): parts += [at_line(f.location.line), f"{self.spell(f.type, f)} {self.fields[f.hash]}" + ("; " if is_str(f.type) else f" = {v}; ")]
                    if strict: parts.append("int topstackv_strict = 0; ")
                    parts.append("};")
                edits.append((d.extent.start.offset, end(d).end(), parts))
        declared, written = ["\n"], ["\n"]
        for head, _ in self.done.values(): declared += [*head, ";\n"]
        for head, block in self.done.values(): written += [*head, *block, "\n"]
        for d in self.outer: edits.append((d.extent.start.offset, d.extent.end.offset, [""]))
        if final is None or final.extent.end.offset < last: edits.append((last, last, declared + written))          # in the unnamed namespace of the last class
        else:
            at = final.extent.end.offset; inside = final.lexical_parent.kind == K.NAMESPACE
            if inside and final.lexical_parent.spelling: raise Refused(final, "write the body of a method outside named namespaces")
            edits += [(last, last, declared), (at, at, written if inside else ["\nnamespace {", *written, "}\n"])]
        if not re.search(rb"#[ \t]*include[ \t]*<cstdlib>", self.src): edits.append((0, 0, ["#include <cstdlib>\n"]))      # for std::abort
        return self.lines(self.render(0, len(self.src), edits))

    def outside(self, c, up, out):
        """Everything but the families' classes."""
        if c.hash in self.cls and c.is_definition() or any(c == d for d in self.outer): return
        if c.kind == K.NAMESPACE:
            for k in kids(c): self.outside(k, (*up, c), out)
        else: self.visit(c, up, None, out)

    def same_names(self, m):
        """C5."""
        if not hasattr(self, "top"):
            self.top = {}
            def scan(c):
                for d in kids(c):
                    if not in_file(d, self.path): continue
                    if d.kind == K.NAMESPACE: scan(d)
                    for e in [d, *(kids(d) if d.kind == K.ENUM_DECL else [])]:
                        if e.kind.is_declaration(): self.top.setdefault(e.spelling, set()).add(e.get_usr())
            scan(self.tu.cursor)
        for x, _ in walk(m.full):
            r = x.referenced
            p = r.semantic_parent if r is not None else None
            if p is not None and p.kind == K.ENUM_DECL: p = p.semantic_parent
            if p is None or p.kind not in (K.TRANSLATION_UNIT, K.NAMESPACE) or defn(r).hash in self.cls: continue
            if not self.top.get(r.spelling, set()) <= {r.get_usr()}: raise Refused(x, f"`{r.spelling}` has more than one meaning in the file, which isn't supported for a name used in a method of a class with virtual functions")

    def accounted(self):
        """C4: every place where a family's name is written has been changed, or is known to be the name of something else."""
        names = {c.name for c in self.cls.values()} | {m.name for m in self.methods.values()} | {self.back[n] for n in self.fields.values()}
        for t in self.tu.get_tokens(extent=self.tu.cursor.extent):
            if t.kind == cl.TokenKind.IDENTIFIER and t.spelling in names and t.location.file is not None and t.location.file.name == str(self.path) and t.extent.start.offset not in self.seen:
                raise Refused(t, f"`{t.spelling}` can't be used here: it is a name of a class with virtual functions")

    def line(self, at): return bisect.bisect_right(self.starts, at)

    def lines(self, pieces):
        """The copy, and for each of its lines the original's."""
        out, lines, line = [], [], 1
        for p in pieces:
            if isinstance(p, at_line): line = p.line; continue
            stays = isinstance(p, tuple)
            if stays: line = self.line(p[0])
            for part in (self.src[p[0]:p[1]].decode(errors="replace") if stays else p).splitlines(keepends=True):
                if not out or out[-1].endswith("\n"): out.append(part); lines.append(line)
                else: out[-1] += part
                line += stays and part.endswith("\n")
        return "".join(out), lines


class at_line:
    """A line of the original: of what follows it in a list of pieces, or of what is wrong."""
    def __init__(self, line): self.line, self.location = line, self


def certify_virtual(certify, path: Path, include: Path, goose, cxx, flags, keep, tu, found, header_problems, **more) -> dict:
    """certify() for a file whose certified code uses virtual functions. `tu` is the original, whose headers have been checked."""
    rep = {"file": str(path), "result": "NOT_CERTIFIED", "roots": [], "glue": [], "problems": list(header_problems)}
    w = Rewrite(tu, path)
    try: text, lines = w.run(found)
    except Refused as r:
        rep["roots"].append({"function": "virtual functions", "line": r.line, "status": "VIRTUAL", "detail": r.why}); rep["problems"].append(f"line {r.line}: VIRTUAL: {r.why}")
        return rep
    if header_problems: return rep
    with tempfile.TemporaryDirectory(prefix="topstack-virt-") as d:
        copy = Path(d) / path.name
        copy.write_text(text)
        if keep is not None: Path(keep).mkdir(parents=True, exist_ok=True); (Path(keep) / ("expanded_" + path.name)).write_text(text)
        r = certify(copy, include, goose, cxx, [*flags, "-iquote" + str(path.parent)], keep, **more)
    line = lambda n: lines[n - 1] if 0 < n <= len(lines) else n
    old = re.compile(r"\b(" + "|".join(sorted(map(re.escape, w.back), key=len, reverse=True)) + r")\b")
    def say(s):
        s = re.sub(r"\bline (\d+)", lambda m: f"line {line(int(m[1]))}", s.replace(str(copy), str(path)))
        s = re.sub(r"\btopstackv_this\s*(?:->|\.)\s*(?=topstackv_)", "", s)
        s = re.sub(r",\s*\w+\s*(?:->|\.)\s*topstackv_kind\b", "", s)                       # the argument that a call is given (C3)
        s = old.sub(lambda m: w.back[m[1]], s)
        if re.search(r"statement CALL_EXPR: .*::", s): s += " (call the method in a statement of its own, `int x = p->f(...);`, and use x)"
        s = re.sub(r"outside the certified subset: name (\w+)(?: -> (\w+))?$", lambda m: f"`{m[2] or m[1]}` is a field that is followed directly, and it may be null: put it in a variable, test that, and follow it (`auto* q = {m[2] or m[1]}; if (!q) return ...;`)", s)
        return re.sub(r"\btopstackv_this\b", "this", s)
    r["file"] = str(path)
    r["problems"] = list(dict.fromkeys(say(x) for x in r["problems"]))
    for x in r["roots"]:
        x["line"] = line(x["line"]); x["function"] = say(x["function"])
        if x.get("detail"): x["detail"] = say(x["detail"])
    for x in r.get("stale", ()): x.update(function=say(x["function"]), line=line(x["line"]), deleted=line(x["deleted"]))      # V94
    if r.get("ordinary"): r["ordinary"]["lines"] = sorted({line(n) for n in r["ordinary"]["lines"]})
    for k in ("claims", "proof"):
        if r.get(k): r[k] = {say(n): v for n, v in r[k].items()}
    r["virtual"] = {"families": [[c.name for c in made] for made, _ in w.roots], "uncalled": [{"line": n, "method": m} for n, m in w.uncalled]}
    return r

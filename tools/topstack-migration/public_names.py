"""V105: files of a project. The tool changes one file; the others stay as they are.

  A function, method, class or variable that the file defines and a header of the project declares is public: other files call it by that name and with those types. After every
  rule each must still be there (`lost`, which topstack_heap_convert.parse adds to the compiler's errors, so that a rule or the part of one that changed it is undone). In a file without
  main that includes a header of the project, everything that other files could name is public.

  An object that is made here and deleted in another file, or the other way round, must come from `new`: HeapPool and the plain heap do not know each other's memory.
  `Owners.why(T)` says why `new T` and `delete` of a T stay: T or a base of it is declared in a header of the project, or a std smart pointer that stays gets a T*.

A program of one file has none of this and is converted as before."""
import re
from pathlib import Path
import clang.cindex as cl

K, TK = cl.CursorKind, cl.TypeKind
CLASS = (K.CLASS_DECL, K.STRUCT_DECL, K.UNION_DECL, K.CLASS_TEMPLATE)
FUNC = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.CONVERSION_FUNCTION, K.FUNCTION_TEMPLATE)
SMART = re.compile(r"^(?:const )?std::(?:unique_ptr|shared_ptr|auto_ptr)<")

KEEP = {}                # usr -> (name, types) of what is public
ELSEWHERE = {}                                 # what the file only declares: defined in another one
HAD = set()              # the classes and functions of the file as it was given
ALONE = [True]           # the file includes no header of a project
LIBRARY = [False]        # it does, and has no main
MAIN = [True]            # the file has a main
_SYSTEM = []


class Lost:
    """One thing that is public and no longer there, in the form of a compiler's error."""
    severity = cl.Diagnostic.Error
    def __init__(self, location, name): self.location, self.spelling = location, f"`{name}` is declared in another file: its name and types stay"


def _from_project(file, path):
    if file is None: return False
    f = Path(file.name).resolve()
    return f != Path(path).resolve() and not any(f.is_relative_to(s) for s in _SYSTEM)


def _types(c): return tuple(a.type.get_canonical().spelling for a in c.get_arguments()) if c.kind in FUNC and c.kind != K.FUNCTION_TEMPLATE else (c.type.get_canonical().spelling,) if c.kind == K.VAR_DECL else ()


def _own(c):
    """What the file itself defines at file, namespace and class level."""
    from topstack_heap_convert import children
    for x in children(c):
        if x.kind in (K.NAMESPACE, K.LINKAGE_SPEC, K.UNEXPOSED_DECL): yield from _own(x)
        elif x.kind in CLASS: yield x; yield from _own(x)
        elif x.kind in FUNC or x.kind == K.VAR_DECL: yield x


def learn(path, flags, include):
    """Remembers what is public in the file as it was given."""
    from topstack_heap_convert import parse, system_includes
    KEEP.clear(); HAD.clear(); ALONE[0], LIBRARY[0] = True, False
    _SYSTEM[:] = [Path(x).resolve() for x in [a for a in system_includes() if a != "-isystem"] + ([include] if include else []) + [b for a, b in zip(flags, flags[1:]) if a == "-isystem"]]
    tu, _ = parse(path, flags); HAD.update(c.get_usr() for c in _own(tu.cursor)); MAIN[0] = any(c.kind == K.FUNCTION_DECL and c.spelling == "main" for c in _own(tu.cursor))
    every = list(_own(tu.cursor)); here = {c.get_usr() for c in every if c.is_definition()}; ELSEWHERE.clear()
    loose = [c for c in every if c.kind in (*FUNC, K.VAR_DECL) and c.get_usr() not in here]
    used = {x.referenced.get_usr() for c in every for x in c.walk_preorder() if x.kind in (K.DECL_REF_EXPR, K.CALL_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None} if loose else set()      # a declaration that nothing uses binds nobody
    for c in every:                                                     # V106: `extern bool parse(std::string& s);` in the file itself, and the function in another one
        if c.kind in (*FUNC, K.VAR_DECL) and c.kind != K.FUNCTION_TEMPLATE and c.get_usr() not in here and c.get_usr() in used and c.linkage == cl.LinkageKind.EXTERNAL and not _inside(c) and (c.kind != K.VAR_DECL or c.storage_class == cl.StorageClass.EXTERN):
            ELSEWHERE[c.get_usr()] = c.displayname, _types(c)
    if not ELSEWHERE and not any(_from_project(i.include, path) for i in tu.get_includes()): return
    ALONE[0] = False; LIBRARY[0] = not any(c.kind == K.FUNCTION_DECL and c.spelling == "main" and c.is_definition() for c in every)
    for c in every:
        if c.is_definition() and (_from_project(c.canonical.location.file, path) or LIBRARY[0] and c.kind not in CLASS and c.linkage == cl.LinkageKind.EXTERNAL and not _inside(c)): KEEP[c.get_usr()] = c.displayname, _types(c)


def _inside(c):
    """A member of a class that is defined in this file: nobody else can name it."""
    p = c.semantic_parent; return p is not None and p.kind in CLASS and not _from_project(p.canonical.location.file, c.location.file.name) and p.canonical.location.file is not None


def keeps(f):
    """The function f is public: its parameters and result stay."""
    return f is not None and bool(KEEP or ELSEWHERE) and (f.get_usr() in KEEP or f.get_usr() in ELSEWHERE)


def lost(tu, path):
    if not KEEP and not ELSEWHERE: return []
    if ELSEWHERE:
        said = {c.get_usr(): (c, _types(c)) for c in _own(tu.cursor)}; text = Path(path).read_text(errors="replace")
        gone = [name for usr, (name, types) in ELSEWHERE.items() if said.get(usr, (0, 0))[1] != types and re.search(rf"\b{re.escape(re.split(r'[(<]', name)[0])}\b", text)]
        if gone: return [Lost(next((c.location for c in _own(tu.cursor)), tu.cursor.extent.start), n) for n in gone]
    there = {}; names = {}
    for c in _own(tu.cursor):
        if c.is_definition(): there[c.get_usr()] = _types(c); names.setdefault(c.spelling, []).append(c)
    out = []
    for usr, (name, types) in KEEP.items():
        if there.get(usr) == types: continue
        near = next((c for c in names.get(name.split("(")[0].split("<")[0], []) if c.get_usr() not in KEEP or there[c.get_usr()] != KEEP[c.get_usr()][1]), None)
        at = near.location if near is not None else tu.cursor.extent.start
        if near is not None and near.kind in FUNC:                      # the parameter that is not what it was
            for p, t in zip(near.get_arguments(), types):
                if p.type.get_canonical().spelling != t: at = p.location if p.spelling else p.extent.start; break
        out.append(Lost(at, name))
    return out


def one_program(): return ALONE[0] and MAIN[0]


def hide_new(path, flags):
    """In a project, what the rules added at file level belongs to this file alone: a struct stands in an unnamed namespace (two files with a `struct Impl` of their own would share
    one otherwise), a function is static. Returns False when that can't be done."""
    from certify_rewrites import _parse
    for _ in range(60):
        if one_program(): return True
        tu, errs = _parse(path, flags); src = path.read_bytes(); hit = None
        if errs: return False
        for c in _own(tu.cursor):
            if not c.is_definition() or c.get_usr() in HAD or c.semantic_parent.kind in CLASS or c.semantic_parent.hash != c.lexical_parent.hash: continue
            a, b = c.extent.start.offset, c.extent.end.offset
            if c.kind in CLASS and c.linkage == cl.LinkageKind.EXTERNAL and c.spelling and "(" not in c.spelling:
                m = re.compile(rb"[^;{}]*;").match(src, b)
                if not m: return False
                hit = (a, m.end()); new = b"namespace {\n" + src[a:m.end()] + b"\n}  // namespace"; break
            if c.kind in FUNC and c.linkage == cl.LinkageKind.EXTERNAL and c.spelling not in ("main", "topstack_main"): hit = (a, a); new = b"static "; break
        if hit is None: return True
        fwd = []                                                            # `struct Impl;` in front of it goes along
        if hit[0] != hit[1]:
            for d, _w in ((d, 0) for d in _every(tu.cursor)):
                if d.kind in CLASS and not d.is_definition() and d.get_usr() == c.get_usr() and (m := re.compile(rb"[^;{}]*;").match(src, d.extent.end.offset)): fwd.append((d.extent.start.offset, m.end()))
        out = src
        for x, y, w in sorted([(*hit, new)] + [(x, y, b"namespace { " + src[x:y] + b" }") for x, y in set(fwd)], reverse=True): out = out[:x] + w + out[y:]
        path.write_bytes(out)
        if _parse(path, flags)[1]: path.write_bytes(src); return False
    return False


def _every(c):
    from topstack_heap_convert import children
    for x in children(c):
        if x.kind in (K.NAMESPACE, K.LINKAGE_SPEC, K.UNEXPOSED_DECL): yield from _every(x)
        else: yield x


def _bases(d, seen=None):
    seen = {} if seen is None else seen
    d = d.get_definition() or d
    if d.get_usr() in seen: return seen
    seen[d.get_usr()] = d
    for b in d.get_children():
        if b.kind == K.CXX_BASE_SPECIFIER: _bases(b.type.get_canonical().get_declaration(), seen)
    return seen


def _pointee(t):
    t = t.get_canonical(); return t.get_pointee().get_canonical() if t.kind == TK.POINTER else None


class Owners:
    """Which types' objects may come from HeapPool in this file."""
    def __init__(self, tu, path):
        from topstack_heap_convert import walk
        self.path = path; self.smart = {}; self.lent = set(); self.any = False
        def inner(x):
            while x is not None and x.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR, K.INIT_LIST_EXPR) and (k := [y for y in x.get_children() if y.kind.is_expression()]) and len(k) == 1: x = k[0]
            return x
        def made(x):
            """A new written right here, or null: the swap leaves that one alone by itself."""
            x = inner(x)
            if x is None or x.kind in (K.CXX_NEW_EXPR, K.CXX_NULL_PTR_LITERAL_EXPR, K.GNU_NULL_EXPR, K.INTEGER_LITERAL): return True
            return x.kind == K.CONDITIONAL_OPERATOR and all(made(y) for y in list(x.get_children())[1:])
        for c, _ in walk(tu.cursor):
            if c.kind != K.CALL_EXPR: continue
            a = list(c.get_arguments()) or [y for y in c.get_children() if y.kind.is_expression()]; t = c.type.get_canonical().spelling; r = c.referenced; o = next(iter(c.get_children()), None)
            of = next((y.type.get_canonical().spelling for y in o.get_children()), "") if o is not None and o.kind == K.MEMBER_REF_EXPR else ""
            takes = SMART.match(t) and (r is None or r.kind in (K.CONSTRUCTOR, K.FUNCTION_TEMPLATE)) or c.spelling == "reset" and SMART.match(of) or re.match(r"emplace|insert|push|assign|try_emplace", c.spelling) and "std::" in of and re.search(r"\b(?:unique_ptr|shared_ptr|auto_ptr)<", of)
            if c.spelling == "release" and SMART.match(of): self._add(_pointee(c.type))
            for x in a:
                p = _pointee(x.type) or (_pointee(i.type) if (i := inner(x)) is not None else None)
                if takes and p is None and inner(x) is not None and inner(x).type.get_canonical().kind in (TK.DEPENDENT, TK.UNEXPOSED): self.any = True        # (in a template)
                if p is None or made(x): continue
                if takes: self._add(p)
                if r is not None and (_from_project(r.location.file, path) or r.semantic_parent is not None and r.semantic_parent.kind in CLASS and _from_project(r.semantic_parent.location.file, path)): self.lent |= set(_bases(p.get_declaration()))

    def _add(self, t):
        if t is None: return
        if t.kind != TK.RECORD: self.any = True; return
        self.smart.update(_bases(t.get_declaration()))

    def why(self, t):
        """Why an object of type t stays with plain new and delete, or None."""
        t = t.get_canonical()
        if self.any: return "a smart pointer that stays takes a pointer, and would call plain delete on it"
        if t.kind != TK.RECORD: return None if ALONE[0] else "another file of the project may make or delete it"
        every = _bases(t.get_declaration())
        if set(every) & set(self.smart): return "a smart pointer that stays is given one, and would call plain delete on it"
        if ALONE[0]: return None
        if any(d.location.file is None or Path(d.location.file.name).resolve() != Path(self.path).resolve() for d in every.values()): return "its class, or a base of it, is declared in another file, which may make or delete it"
        return "code of another file is given one" if set(every) & self.lent else None

#!/usr/bin/env python3
"""topstack-heap-convert: rewrites plain `new`/`delete` into topstack::heap_new and
topstack::heap_delete, then (optionally) lets topstack-scopes add the Scopes and the
verifier check the result, and fixes the refusals it knows how to fix.

  topstack_heap_convert.py file.cpp -o out.cpp -- -std=c++20 -Iinclude
  topstack_heap_convert.py file.cpp --in-place --scopes path/to/topstack-scopes -- ...
  topstack_heap_convert.py file.cpp -o out.cpp --scopes ... --verify verifier/certify.py \
      --goose path/to/goose --include include [--drop-refused-deletes] -- <verifier flags>

The swap alone keeps the program's meaning: outside any Scope, a heap_new object lives
until heap_delete, as with new and delete. What changes:
  * `new T(a, b)` becomes `topstack::heap_new<T>(a, b)`; `new T{a, b}` becomes
    `topstack::heap_new<T>(T{a, b})`; `new T` becomes `topstack::heap_new<T>()`, which
    zeroes what `new T` would leave uninitialized.
  * `delete p` becomes `topstack::heap_delete(p)`, which aborts on a pointer HeapPool did
    not hand out, so a delete of memory from elsewhere stops the program instead of
    corrupting it.
Left as written, and listed in the report: `new T[n]` and `delete[]` (HeapPool has no
arrays), placement new, `new auto(...)`, a new expression inside a macro, and a new
handed straight to a constructor or a reset() call (a smart pointer would later call
plain delete on it).

With --scopes, topstack-scopes --fix adds a Scope wherever nothing a function or loop
iteration makes outlives it; from then on those objects are freed at the Scope's brace.
With --verify, the verifier checks the result; each refusal is listed with what it
means. With --drop-refused-deletes, a heap_delete the verifier refuses because the
pointer is copied or passed on first, was made in an outer block, or is used or deleted
again, is removed when a Scope opened earlier in the same function frees the object
anyway, and the check is run again. Each removal is reported: memory then comes back at
the Scope's brace rather than at the delete.
"""
from __future__ import annotations
import json, argparse, atexit, functools, gc, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from clang import cindex as cl
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tree_cache
import public_names

K = cl.CursorKind
# C++20 nodes libclang 18 reports and its Python bindings have no names for: without one, looking at
# such a node's kind raises
for _id, _name in ((152, "CXX_ADDRSPACE_CAST_EXPR"), (153, "CONCEPT_SPECIALIZATION_EXPR"), (154, "REQUIRES_EXPR"), (155, "CXX_PAREN_LIST_INIT_EXPR")):
    try: K.from_id(_id)
    except ValueError: setattr(K, _name, K(_id))
HEADERS = ["#include <topstack/heap_pool.hpp>", "#include <topstack/stack.hpp>"]


GCC_OWN = re.compile(r"/lib(?:64|32|exec)?/gcc/[^/]+/[^/]+/include(?=/|$)")      # the headers that come with gcc itself: <emmintrin.h>, <stddef.h>
_CLANG_OWN = []


def clang_own(dirs):
    """V106: the same search list with clang's own headers in the place of gcc's own (gcc's <emmintrin.h> is written in gcc's builtins)."""
    for c in ("clang++-18", "clang++"):
        try: d = Path(subprocess.run([c, "-print-resource-dir"], text=True, capture_output=True, check=True).stdout.strip()) / "include"
        except (OSError, subprocess.CalledProcessError): continue
        if d.is_dir(): return [str(d) if GCC_OWN.search(str(Path(x).resolve())) else x for x in dirs]
    return dirs


@functools.lru_cache(None)
def system_includes(cxx="c++"):
    try:
        p = subprocess.run([cxx, "-E", "-x", "c++", "-", "-v"], input="", text=True, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    b = p.stderr.split("#include <...> search starts here:")[1].split("End of search list.")[0]
    dirs = [x for l in b.splitlines() if l.strip() for x in ("-isystem", l.strip())]
    return clang_own(dirs) if _CLANG_OWN else dirs


_PARSED = {}


_PCH, _PCH_DIR = [], None


def header_cache(text, args):
    """V78: the options that load the file's own `#include <...>` lines precompiled, which is most of the time a parse takes. A cache made for some of
    the file's headers serves it; one made for headers it does not name never does. None for a file that has a macro, a #pragma or an #if in front of an include."""
    global _PCH_DIR
    if os.environ.get("TOPSTACK_NO_HEADER_CACHE"): return []
    t = re.sub(r"//[^\n]*|/\*.*?\*/", "", text.decode(errors="replace"), flags=re.S)
    d = re.findall(r"^[ \t]*#[ \t]*(\w+)[ \t]*(.*)$", t, re.M); last = max((i for i, (w, _) in enumerate(d) if w == "include"), default=-1)
    if last < 0 or any(w != "include" for w, _ in d[:last]): return []
    inc = list(dict.fromkeys(x.strip() for w, x in d[:last + 1] if x.startswith("<") and x.strip().endswith(">")))
    if not any(x in ("<iostream>", "<vector>", "<string>", "<map>", "<algorithm>", "<sstream>", "<functional>", "<regex>", "<memory>") or "topstack/" in x for x in inc): return []
    base = tuple(a for a in args)
    for have, b, f in _PCH:
        if b == base and have <= set(inc) and len(inc) - len(have) <= 3: return ["-Xclang", "-include-pch", "-Xclang", f] if f else []
    if _PCH_DIR is None:
        _PCH_DIR = tempfile.mkdtemp(prefix="topstack_pch"); atexit.register(shutil.rmtree, _PCH_DIR, True)
    h = Path(_PCH_DIR) / f"h{len(_PCH)}.hpp"; f = str(h.with_suffix(".pch"))
    h.write_text("".join(f"#include {x}\n" for x in inc))
    try:
        tu = cl.Index.create().parse(str(h), args=["-xc++-header", *args], options=0)
        if any(x.severity >= cl.Diagnostic.Error for x in tu.diagnostics): f = ""
        else: tu.save(f)
    except (cl.TranslationUnitLoadError, cl.TranslationUnitSaveError): f = ""
    _PCH.append((set(inc), base, f))
    return ["-Xclang", "-include-pch", "-Xclang", f] if f else []


def parse(path: Path, flags):
    """Parses a file; a file parsed before with the same text and flags gives the same tree (most
    passes change nothing, so the next pass would parse the same text again)."""
    args = list(flags) + system_includes()
    key = (str(path), Path(path).read_bytes(), tuple(args))
    if key not in _PARSED:
        pre = header_cache(key[1], args)
        try: tu = cl.Index.create().parse(str(path), args=[*pre, *args], options=0 if pre else cl.TranslationUnit.PARSE_PRECOMPILED_PREAMBLE)
        except cl.TranslationUnitLoadError: tu = cl.Index.create().parse(str(path), args=args)
        errs = [d for d in tu.diagnostics if d.severity >= cl.Diagnostic.Error]
        if errs and not _CLANG_OWN and any(d.location.file is not None and GCC_OWN.search(d.location.file.name) for d in errs): _CLANG_OWN.append(True); system_includes.cache_clear(); return parse(path, flags)
        if (public_names.KEEP or public_names.ELSEWHERE) and not errs: errs = public_names.lost(tu, path)                     # V105: what other files name has to stay
        while len(_PARSED) >= 2: tree_cache.forget(_PARSED.pop(next(iter(_PARSED)))[0])
        gc.collect()          # a dropped tree is held by cycles, and can be 100 MB
        _PARSED[key] = tu, errs
    return _PARSED[key]


def children(c):
    """A cursor's children; at the top of the file, only those written in the file itself (the
    headers it includes hold tens of thousands of nodes no pass looks at)."""
    if c.kind != K.TRANSLATION_UNIT: return c.get_children()
    return tree_cache.own(c)


def walk(c, parent=None):
    yield c, parent
    for x in children(c):
        yield from walk(x, c)


def is_scope(t):
    """topstack::Scope, which is BasicScope<Stack> (clang spells the argument as it was written)."""
    return t.get_canonical().spelling.startswith(("topstack::Scope", "topstack::BasicScope<Stack>", "topstack::BasicScope<topstack::Stack>"))


def in_main(c, path):
    f = c.extent.start.file
    return f is not None and resolved(f.name) == path


@functools.lru_cache(None)
def resolved(name): return Path(name).resolve()


# ---------------------------------------------------------------- the swap

class Swap:
    def __init__(self, path: Path, flags):
        self.path = path.resolve()
        self.src = self.path.read_bytes()
        self.tu, self.errors = parse(self.path, flags)
        self.targets = []          # (start, end, kind, cursor)
        self.skipped = []          # (line, why)
        self.counts = {"new": 0, "delete": 0}
        parents = {}
        deletes = []
        kept = set()               # variables and fields that hold memory from a new left as written
        kept_unknown = []          # lines of such news whose result goes somewhere else
        self.owners = public_names.Owners(self.tu, self.path) if not self.errors else None        # V105
        for c, p in walk(self.tu.cursor):
            if p is not None: parents[c.hash] = p
            if c.kind not in (K.CXX_NEW_EXPR, K.CXX_DELETE_EXPR) or not in_main(c, self.path): continue
            s, e = c.extent.start.offset, c.extent.end.offset
            line = c.extent.start.line
            text = self.src[s:e].decode(errors="replace")
            if c.kind == K.CXX_NEW_EXPR:
                why = self.new_skip(c, text, parents)
                if why:
                    self.skipped.append((line, why))
                    if why != "placement new":
                        d = self.destination(c, parents)
                        if d is None: kept_unknown.append(line)
                        elif d: kept.add(d)
                    continue
            else:
                if not re.match(r"(::\s*)?delete\b", text):
                    self.skipped.append((line, "a delete written by a macro")); continue
                if re.match(r"(::\s*)?delete\s*\[", text):
                    self.skipped.append((line, "delete[]: HeapPool has no arrays")); continue
                x = next(iter(c.get_children()), None); why = self.stays(x.type.get_canonical().get_pointee()) if x is not None else None
                if why: self.skipped.append((line, why)); continue
                deletes.append((s, e, c)); continue
            self.targets.append((s, e, c.kind, c))
            self.null_args(c)
        for s, e, c in deletes:
            d = self.operand(next(iter(c.get_children()), None))
            if d is not None and d in kept:
                self.skipped.append((c.extent.start.line, "frees memory from a new left as written")); continue
            self.targets.append((s, e, K.CXX_DELETE_EXPR, c))
        self.unsure = kept_unknown

    def null_args(self, c):
        """`new T(0, NULL)` relies on NULL or 0 becoming a null pointer at the constructor;
        forwarded through heap_new they stay integers and the call no longer compiles. Each
        such argument is written as nullptr."""
        call = next((k for k in c.get_children() if k.kind in (K.CALL_EXPR, K.UNEXPOSED_EXPR)), None)
        if call is None: return
        for a in call.get_children():
            if a.type.get_canonical().kind not in (cl.TypeKind.POINTER, cl.TypeKind.MEMBERPOINTER): continue
            text = self.src[a.extent.start.offset:a.extent.end.offset].strip()
            inner = self.strip(a)
            if inner is None: continue
            if (inner.kind == K.GNU_NULL_EXPR and text == b"NULL") or (inner.kind == K.INTEGER_LITERAL and text == b"0"):
                self.targets.append((a.extent.start.offset, a.extent.end.offset, "NULL", a))

    def braced_arg(self, c):
        call = next((k for k in c.get_children() if k.kind in (K.CALL_EXPR, K.UNEXPOSED_EXPR)), None)
        if call is None: return False
        return any(self.src[a.extent.start.offset:a.extent.end.offset].lstrip().startswith(b"{")
                   for a in call.get_children())

    @staticmethod
    def strip(x):
        while x is not None and x.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR) \
                and len(list(x.get_children())) == 1:
            x = next(x.get_children())
        return x

    def operand(self, x):
        """The variable or field an expression names: its declaration's hash, or None."""
        x = self.strip(x)
        if x is not None and x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None:
            return x.referenced.hash
        return None

    def destination(self, c, parents):
        """Where a new's result goes: a variable's or field's hash, "" when it is only
        handed to a smart pointer (which frees it itself), or None when unknown."""
        p = parents.get(c.hash)
        while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR):
            p = parents.get(p.hash)
        if p is None: return None
        if p.kind == K.VAR_DECL:
            return "" if p.type.get_canonical().kind != cl.TypeKind.POINTER else p.hash
        if p.kind == K.BINARY_OPERATOR:
            kids = list(p.get_children())
            return self.operand(kids[0]) if kids else None
        if p.kind == K.CALL_EXPR and (p.spelling == "reset" or self.smart(p)): return ""
        return None

    @staticmethod
    def smart(call):
        """A constructor call of a class from std, or of one with its own destructor: such a
        class may free the pointer it is handed with plain delete."""
        r = call.referenced
        if r is not None and r.kind == K.CONSTRUCTOR:
            cls = r.semantic_parent
        elif r is None and call.spelling in ("", call.type.get_canonical().get_declaration().spelling):
            # T(new X) inside a template: clang leaves the constructor unresolved, but
            # the type being built is known
            cls = call.type.get_canonical().get_declaration()
            if cls.kind not in (K.CLASS_DECL, K.STRUCT_DECL, K.CLASS_TEMPLATE, K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION):
                return False
        else:
            return False
        q, n = [], cls
        while n is not None and n.kind != K.TRANSLATION_UNIT:
            q.append(n.spelling); n = n.semantic_parent
        if "std" in q: return True
        return any(k.kind == K.DESTRUCTOR for k in cls.get_children())

    @staticmethod
    def holds_pointers(call):
        """The container that this method belongs to holds plain pointers (alone, or as the values of a map)."""
        t = (list(call.get_children())[0].get_children() if list(call.get_children()) else iter(()))
        for o in t:
            c = o.type.get_canonical()
            if c.kind == cl.TypeKind.POINTER: c = c.get_pointee().get_canonical()
            return any(c.get_template_argument_type(i).get_canonical().kind == cl.TypeKind.POINTER for i in range(min(2, max(0, c.get_num_template_arguments()))))
        return False

    def new_skip(self, c, text, parents):
        if not re.match(r"(::\s*)?new\b", text): return "a new written by a macro"
        rest = re.sub(r"^(::\s*)?new\s*", "", text)
        if rest.startswith("("): return "placement new"
        if re.match(r"auto\b", rest): return "new auto(...)"
        if self.type_and_init(c, text) is None: return "new T[n]: HeapPool has no arrays"
        p = parents.get(c.hash)
        while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR, K.CONDITIONAL_OPERATOR):       # V105: `c ? new T : nullptr` too
            p = parents.get(p.hash)
        if why := self.stays(c.type.get_canonical().get_pointee()): return why
        if p is not None:
            if p.kind == K.CALL_EXPR and self.smart(p):
                return "handed to a smart pointer or a class with its own destructor, which would call plain delete on it"
            if p.kind == K.CALL_EXPR and p.spelling.startswith("emplace") and p.referenced is not None and p.referenced.kind == K.CXX_METHOD and not self.holds_pointers(p):      # V102: `v.emplace_back(new T)` of a std::vector<std::unique_ptr<T>>
                return "handed to a smart pointer or a class with its own destructor, which would call plain delete on it"
            if p.kind == K.CALL_EXPR and p.spelling == "reset":
                return "handed to reset() (a smart pointer would call plain delete on it)"
            if p.kind == K.VAR_DECL and p.type.get_canonical().kind != cl.TypeKind.POINTER:
                return "initializes something that is not a raw pointer"
        return None

    def stays(self, t):
        """V105: why objects of type t stay with plain new and delete. In a file without main the Scope that an object belongs to may be one of another file's, so there only an
        object that its own function deletes at its end comes from HeapPool."""
        if self.owners is None: return None
        if why := self.owners.why(t): return why
        if not public_names.LIBRARY[0]: return None
        return None if self.all_local(t) else "the object may live longer than one function, and no Scope of this file is open then"

    def all_local(self, t):
        """Every new of t's family of classes goes into a local pointer that its own block deletes, and every delete is of such a pointer."""
        family = lambda t: {k for k, d in public_names._bases(t.get_canonical().get_declaration()).items()}
        if getattr(self, "_sites", None) is None:
            self._sites = []; up = {}
            for c, p in walk(self.tu.cursor):
                if p is not None: up[c.hash] = p
                if c.kind == K.CXX_NEW_EXPR:
                    p = up.get(c.hash)
                    while p is not None and p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR): p = up.get(p.hash)
                    self._sites.append((family(c.type.get_canonical().get_pointee()), p.hash if p is not None and p.kind == K.VAR_DECL else None, True))
                elif c.kind == K.CXX_DELETE_EXPR and (x := next(iter(c.get_children()), None)) is not None: self._sites.append((family(x.type.get_canonical().get_pointee()), self.operand(x), False))
        mine, grown = family(t), True
        while grown:
            n = len(mine); mine = mine.union(*(f for f, _, _ in self._sites if f & mine)); grown = len(mine) > n
        here = [s for s in self._sites if s[0] & mine]; news = {v for _, v, new in here if new}
        return None not in news and news <= self.own_deletes() and {v for _, v, new in here if not new} <= news

    def own_deletes(self):
        """The local pointers that the block they are declared in deletes, and that only go to functions or fields of their object until then."""
        if getattr(self, "_own", None) is None:
            self._own = set(); up = {}; refs = {}
            for c, p in walk(self.tu.cursor):
                if p is not None: up[c.hash] = p
                if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.kind == K.VAR_DECL: refs.setdefault(c.referenced.hash, []).append(c)
            for h, rs in refs.items():
                v = rs[0].referenced; st = up.get(v.hash); b = up.get(st.hash) if st is not None else None; gone = False; ok = b is not None and b.kind == K.COMPOUND_STMT and v.type.get_canonical().kind == cl.TypeKind.POINTER
                for r in rs if ok else ():
                    q = up.get(r.hash); c = r
                    while q is not None and q.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): c, q = q, up.get(q.hash)
                    if q is None: ok = False; break
                    if q.kind == K.CXX_DELETE_EXPR: gone = gone or up.get(q.hash) is not None and up[q.hash].hash == b.hash; continue
                    if q.kind == K.MEMBER_REF_EXPR or q.kind == K.CALL_EXPR or q.kind == K.UNARY_OPERATOR and not self.src[q.extent.start.offset:].startswith(b"&"): continue
                    if q.kind in (K.IF_STMT, K.BINARY_OPERATOR) and not re.search(rb"(?<![=!<>])=(?!=)", self.src[q.extent.start.offset:q.extent.end.offset] if q.kind == K.BINARY_OPERATOR else b""): continue
                    ok = False; break
                if ok and gone: self._own.add(h)
        return self._own

    def type_and_init(self, c, text):
        """(type text, '(' / '{' / '', start and end offsets of the initializer's inside)."""
        toks = [t for t in c.get_tokens() if t.kind != cl.TokenKind.COMMENT]
        i = 0
        while i < len(toks) and toks[i].spelling in ("::",): i += 1
        if i >= len(toks) or toks[i].spelling != "new": return None
        i += 1
        first = i; depth = 0
        while i < len(toks):
            s = toks[i].spelling
            if s == "<": depth += 1
            elif s == ">": depth -= 1
            elif s == ">>": depth -= 2
            elif depth <= 0 and s in ("(", "{", "["): break
            i += 1
        if i == first: return None
        tstart, tend = toks[first].extent.start.offset, toks[i - 1].extent.end.offset
        ty = self.src[tstart:tend].decode()
        if i >= len(toks): return ty, "", None, None
        if toks[i].spelling == "[": return None
        opener, closer = toks[i].spelling, {"(": ")", "{": "}"}[toks[i].spelling]
        d = 0
        for j in range(i, len(toks)):
            if toks[j].spelling == opener: d += 1
            elif toks[j].spelling == closer:
                d -= 1
                if d == 0:
                    return ty, opener, toks[i].extent.end.offset, toks[j].extent.start.offset
        return None

    def render(self, a, b):
        out, at = [], a
        inner = sorted((t for t in self.targets if a <= t[0] and t[1] <= b), key=lambda t: (t[0], -t[1]))
        top, last_end = [], -1
        for t in inner:
            if t[0] >= last_end: top.append(t); last_end = t[1]
        for s, e, kind, c in top:
            out.append(self.src[at:s].decode(errors="replace"))
            if kind == "NULL":
                out.append("nullptr")
            elif kind == K.CXX_NEW_EXPR:
                ty, opener, ia, ib = self.type_and_init(c, self.src[s:e].decode())
                args = self.render(ia, ib) if opener else ""
                if opener == "{": out.append(f"topstack::heap_new<{ty}>({ty}{{{args}}})")
                elif self.braced_arg(c):
                    # a {..} argument can't pass through heap_new's forwarding: build the
                    # object in place of the arguments and let heap_new move it in
                    out.append(f"topstack::heap_new<{ty}>({ty}({args}))")
                else: out.append(f"topstack::heap_new<{ty}>({args})")
                self.counts["new"] += 1
            else:
                kids = list(c.get_children())
                arg = self.render(kids[0].extent.start.offset, kids[0].extent.end.offset)
                out.append(f"topstack::heap_delete({arg})")
                self.counts["delete"] += 1
            at = e
        out.append(self.src[at:b].decode(errors="replace"))
        return "".join(out)

    def result(self):
        text = self.render(0, len(self.src))
        if not self.targets: return text
        missing = [h for h in HEADERS if h not in text]
        if missing:
            lines = text.split("\n")
            # after the last #include of the file's head: one further down may come after code that needs them (V73)
            end = len(lines)
            for i, l in enumerate(re.sub(r'//[^\n]*|/\*.*?\*/', lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S).split("\n")):
                if l.strip() and not l.lstrip().startswith("#") and not (i and lines[i - 1].endswith("\\")): end = i; break
            at = max((i for i, l in enumerate(lines) if l.startswith("#include") and i < end), default=-1)
            lines[at + 1:at + 1] = missing
            text = "\n".join(lines)
        return text


# ---------------------------------------------------------------- after the swap

HINTS = [
    (r"used again at line (\d+), after it was deleted",
     "a use after free: the original program has this bug too", False),
    (r"deleted again at line (\d+)", "a double delete: the original program has this bug too", False),
    (r"is copied, reassigned, passed to a call or captured",
     "the delete can't be shown safe here; drop it and let the Scope free the object", True),
    (r"made by topstack::heap_new in an enclosing block",
     "the delete is in an inner block; drop it and let the Scope free the object", True),
    (r"may be null here",
     "a pointer parameter has to be checked for null before use: wrap the uses in "
     "if (p != nullptr) { ... }, or take a reference", False),
    (r"statement CALL_EXPR: std::(f?printf|puts)",
     "the certified subset prints only plain local values: rerun with --hoist-print-args", False),
    (r"calls itself, so a pointer",
     "in a recursive function, make the object inside a block (if, for or while) that "
     "doesn't make the recursive call, or in a helper the function calls", False),
    (r"heap_new without an open Scope|heap_new is allowed only directly under an open topstack::Scope",
     "this function makes the object for its caller, so the caller's Scope owns it: call it "
     "only where the caller has a topstack::Scope open (V63), with no early return, call or "
     "printing in it, or make the object in the caller", False),
    (r"was not made by topstack::heap_new",
     "this deletes something the function didn't make (a parameter or another pointer); "
     "in the original that may be a bad free, or the delete belongs where the object is made", False),
    (r"returning a reference rooted in|outlive|does not outlive",
     "the object outlives its Scope: make it a topstack::Escape<T> in the caller's Scope, "
     "or make it in the caller", False),
]


PRINTS = ("printf", "fprintf", "puts")


def hoist_print_args(path: Path, flags):
    """The certified subset prints only plain local values. Copy each other argument of a
    printf-style call made as a statement into a local declared just before it."""
    from certify_rewrites import whole_const
    tu, errs = parse(path, flags)
    if errs: return 0
    src = path.read_bytes()
    edits = []          # (offset, text) inserts and (start, end, text) replaces
    n = 0
    switches = {next(reversed(list(x.get_children()))).hash for x, _ in walk(tu.cursor) if x.kind == K.SWITCH_STMT}
    for c, parent in walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.spelling not in PRINTS or not in_main(c, path.resolve()): continue
        if parent is None or parent.kind != K.COMPOUND_STMT: continue
        args = list(c.get_arguments())
        first = 1 if c.spelling == "printf" else (2 if c.spelling == "fprintf" else 0)
        ls = src.rfind(b"\n", 0, c.extent.start.offset) + 1
        indent = re.match(rb"[ \t]*", src[ls:]).group(0).decode()
        # V73: after what stands before it on its line; and in a block of its own among a switch's cases
        at, own = c.extent.start.offset, parent.hash in switches
        alone = not src[ls:at].strip() and not own; before = len(edits)
        for a in args[first:]:
            x = a
            while x.kind == K.UNEXPOSED_EXPR and len(list(x.get_children())) == 1: x = next(x.get_children())
            if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL) and not whole_const(x.referenced): continue
            if x.kind in (K.INTEGER_LITERAL, K.STRING_LITERAL, K.CHARACTER_LITERAL, K.FLOATING_LITERAL): continue
            if x.kind == K.CALL_EXPR and x.spelling == "c_str" and "." in src[a.extent.start.offset:a.extent.end.offset].decode(): continue      # (V78: printed as a string)
            ty = a.type.get_canonical().spelling
            ty = re.sub(r"\*\s*const$", "*", ty) if "*" in ty else ty.replace("const ", "")          # (V78: `const char *` stays one)
            name = f"shown{n}"; n += 1
            text = src[a.extent.start.offset:a.extent.end.offset].decode()
            edits.append((ls, ls, f"{indent}{ty} {name} = {text};\n") if alone else (at, at, f"{ty} {name} = {text}; "))
            edits.append((a.extent.start.offset, a.extent.end.offset, name))
        if own and len(edits) > before:
            e = src.find(b";", c.extent.end.offset) + 1
            edits.insert(before, (at, at, "{ ")); edits.append((e, e, " }"))
    order = {id(x): i for i, x in enumerate(edits)}
    for s, e, t in sorted(edits, key=lambda x: (x[0], x[1], order[id(x)]), reverse=True):
        src = src[:s] + t.encode() + src[e:]
    path.write_bytes(src)
    return n


def run_scopes(tool, path, flags):
    try: p = subprocess.run([tool, "--fix", str(path), "--"] + flags, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired: return []
    return [l for l in p.stdout.splitlines() if "warning:" in l]


def run_verify(args, path, vflags):
    cmd = [sys.executable, args.verify, str(path), "--include", args.include]
    if args.goose: cmd += ["--goose", args.goose]
    p = subprocess.run(cmd + ["--json", "--"] + vflags, capture_output=True, text=True, env=dict(os.environ, TOPSTACK_SUGGEST_SECONDS="0"))
    try:                                                                # V97: from the structured report, one line for each thing it says
        r = json.loads(p.stdout)
        out = "\n".join([f"{path}: {r['result']}", *(f"  {x['function']} line {x['line']}: {x['status']}" + (f" - {x['detail']}" if x.get("detail") else "") for x in r["roots"]),
                         *("  problem: " + x for x in r["problems"])]) + "\n"
        args.warned = [f"line {u['line']}: `{u['pointer']}` is used after it was deleted at line {u['deleted']}: safe, but it may be a newer object by then" for u in r.get("stale", ())]
    except (ValueError, KeyError): out, args.warned = p.stdout + p.stderr, []
    problems = []
    for l in out.splitlines():
        m = re.match(r"\s*problem: line (\d+): ((?:[^:]|::)+): ([A-Z_]+): (.*)", l)
        if m: problems.append((int(m.group(1)), m.group(2), m.group(3), m.group(4))); continue
        m = re.match(r"\s*problem: \S+ line (\d+): (.*)", l)          # a problem of the file, not one function
        if m: problems.append((int(m.group(1)), "(file)", "FILE", m.group(2)))
    # a function named only in the report's own lines (`Heap::extract line 72: GOOSE_REJECT - ...`)
    seen = {(n, f) for n, f, _, _ in problems}
    for m in re.finditer(r"^\s+(\S+) line (\d+): ([A-Z_]+) - (.*)$", out, re.M):
        if (int(m.group(2)), m.group(1)) not in seen: problems.append((int(m.group(2)), m.group(1), m.group(3), m.group(4)))
    if not problems and re.search(r": NOT_CERTIFIED\s*$", out, re.M):
        said = re.findall(r"^\s+problem: (.*)$", out, re.M)              # V78: what it said, when it names no line
        problems += [(0, "(file)", "FILE", x) for x in said] or [(0, "(file)", "FILE", "the verifier did not certify the file")]
    certified = [l.strip() for l in out.splitlines() if re.match(r"\s+\S.* line \d+: CERTIFIED$", l)]
    return problems, certified, out


def scope_before(tu, path, line):
    """The heap_delete call on `line`, if a topstack::Scope is declared before it in a
    block that holds it, within the same function."""
    for c, _ in walk(tu.cursor):
        if c.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.FUNCTION_TEMPLATE, K.DESTRUCTOR, K.CONSTRUCTOR) or not in_main(c, path): continue
        if not (c.extent.start.line <= line <= c.extent.end.line): continue
        call = None; chain = []

        def find(n, stack):
            nonlocal call, chain
            if n.kind == K.CALL_EXPR and n.spelling == "heap_delete" and n.extent.start.line == line:
                call, chain = n, list(stack); return True
            return any(find(k, stack + [n]) for k in n.get_children())
        find(c, [])
        if call is None: return None
        for blk in chain:
            if blk.kind != K.COMPOUND_STMT: continue
            for st in blk.get_children():
                if st.extent.start.offset >= call.extent.start.offset: break
                if st.kind == K.DECL_STMT:
                    for v in st.get_children():
                        if v.kind == K.VAR_DECL and is_scope(v.type):
                            return call
        return None
    return None


def refs(n):
    return [x for x, _ in walk(n) if x.kind == K.DECL_REF_EXPR and x.referenced is not None]


def holds_pointer(t):
    """A pointer, or an object (which may hold one): what a copy of a pointer can live in."""
    return t.get_canonical().kind in (cl.TypeKind.POINTER, cl.TypeKind.RECORD, cl.TypeKind.LVALUEREFERENCE)


def _first_tok(n):
    return next((t.spelling for t in n.get_tokens()), "")


def _points_at_pointer(e):
    t = e.type.get_canonical()
    return t.kind == cl.TypeKind.POINTER and t.get_pointee().get_canonical().kind == cl.TypeKind.POINTER


def _reads_through(n):
    """The operand that n reads through (*x, x->f, x[i]), or None if n is no such read."""
    kids = list(n.get_children())
    if n.kind == K.UNARY_OPERATOR and kids and _first_tok(n) == "*": return kids[0]
    if n.kind == K.ARRAY_SUBSCRIPT_EXPR and kids: return kids[0]
    if n.kind == K.MEMBER_REF_EXPR and kids:
        toks = [t.spelling for t in n.get_tokens()]
        if "->" in toks: return kids[0]
    return None


def copies(e):
    """The variables whose value e may copy: references that reach e's value without going
    through a read of the memory they point at (q->next and *q read the object, not q;
    *pp, where pp points at a pointer, can still give the pointer back)."""
    out = []
    def go(n):
        base = _reads_through(n)
        if base is not None and not _points_at_pointer(base): return
        if n.kind == K.DECL_REF_EXPR and n.referenced is not None: out.append(n)
        for k in n.get_children(): go(k)
    go(e)
    return out


def _assign(n):
    """(lhs, rhs) for a plain `a = b`, else None."""
    if n.kind != K.BINARY_OPERATOR: return None
    kids = list(n.get_children())
    if len(kids) != 2: return None
    toks = [t.spelling for t in n.get_tokens()]
    lt = len(list(kids[0].get_tokens()))
    return (kids[0], kids[1]) if lt < len(toks) and toks[lt] == "=" else None


def _strip(n):
    while n.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(list(n.get_children())) == 1:
        n = next(n.get_children())
    return n


def _op(n):
    """The operator of a binary expression."""
    kids = list(n.get_children())
    toks = [t.spelling for t in n.get_tokens()]
    lt = len(list(kids[0].get_tokens())) if kids else 0
    return toks[lt] if lt < len(toks) else ""


def _refs_with_parents(n, chain=()):
    if n.kind == K.DECL_REF_EXPR and n.referenced is not None: yield n, chain
    for k in n.get_children(): yield from _refs_with_parents(k, chain + (n,))


def _null_test(chain):
    """Whether the reference only feeds a p == q / p != q test (comparing a freed pointer
    reads no memory; the verifier allows it too)."""
    for p in reversed(chain):
        if p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): continue
        if p.kind == K.MEMBER_REF_EXPR and "->" not in [t.spelling for t in p.get_tokens()]: continue
        return p.kind == K.BINARY_OPERATOR and _op(p) in ("==", "!=")
    return False


def _field_of(chain, top):
    """Whether the chain from `top` down to a reference is only h.f / (h) / casts, so the
    reference names the storage being written."""
    started = False
    for p in chain:
        if p == top: started = True
        if not started: continue
        if p.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR): continue
        if p.kind == K.MEMBER_REF_EXPR and "->" not in [t.spelling for t in p.get_tokens()]: continue
        return False
    return started


class _Flow:
    """Follows the statements that can run after a delete, with the set of variables that
    still hold the freed pointer, and stops at the first one that uses it."""
    LOOPS = (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT)

    def __init__(self, dels):
        self.dels, self.hit = dels, None

    def use(self, r):
        if self.hit is None:
            again = any(d.extent.start.offset <= r.extent.start.offset <= d.extent.end.offset for d in self.dels)
            self.hit = (r.extent.start.line, again)

    def expr(self, n, live):
        """Uses in expression n; returns live after it (a plain assignment to a variable ends it)."""
        if self.hit or not live: return live
        a = _assign(_strip(n))
        if a is not None:
            lhs = _strip(a[0])
            live = self.expr(a[1], live)
            if lhs.kind == K.DECL_REF_EXPR and lhs.referenced is not None:
                return live - {lhs.referenced.hash}
            for r, chain in _refs_with_parents(lhs):
                # h.f = x writes into h's own storage: a store, not a use of what h held
                if r.referenced.hash in live and not _field_of(chain, lhs): self.use(r)
            return live
        for r, chain in _refs_with_parents(n):
            if r.referenced.hash in live and not _null_test(chain): self.use(r); break
        return live

    def stmt(self, s, live):
        """(live after s, whether s always leaves by return or throw)."""
        if self.hit or not live: return live, False
        k = s.kind
        kids = list(s.get_children())
        if k == K.COMPOUND_STMT: return self.seq(kids, live)
        if k == K.DECL_STMT:
            for v in kids:
                if v.kind == K.VAR_DECL:
                    for e in v.get_children(): live = self.expr(e, live)
                    live = live - {v.hash}
            return live, False
        if k in (K.RETURN_STMT, K.CXX_THROW_EXPR) or (k == K.UNEXPOSED_EXPR and _first_tok(s) == "throw"):
            for e in kids: self.expr(e, live)
            return set(), True
        if k in (K.BREAK_STMT, K.CONTINUE_STMT):
            return live, False                      # the loop around handles where it goes
        if k == K.IF_STMT:
            cond, rest = kids[0], kids[1:]
            live = self.expr(cond, live) if cond.kind != K.DECL_STMT else self.stmt(cond, live)[0]
            outs, ends = [], []
            for b in rest:
                l2, e = self.stmt(b, live); outs.append(l2); ends.append(e)
            if len(rest) == 1: outs.append(live); ends.append(False)
            return set().union(*outs), all(ends)
        if k in self.LOOPS:
            # twice round: the second pass sees what the first left live for the next turn
            entry = live
            for _ in range(2):
                for c in kids: live = self.stmt(c, live)[0] if not c.kind.is_expression() else self.expr(c, live)
                live = live | entry if k != K.DO_STMT else live
            return live, False
        if k == K.SWITCH_STMT:
            live = self.expr(kids[0], live)
            out = set(live)
            for c in kids[1:]: out |= self.stmt(c, live)[0]
            return out, False
        if k in (K.CASE_STMT, K.DEFAULT_STMT, K.LABEL_STMT):
            for c in kids:
                live = self.stmt(c, live)[0] if not c.kind.is_expression() else self.expr(c, live)
            return live, False
        return self.expr(s, live), False

    def seq(self, stmts, live):
        for s in stmts:
            live, ends = self.stmt(s, live)
            if ends: return live, True
            if self.hit or not live: return live, False
        return live, False


def use_after(fn, call):
    """The first use, on a path that can run after `call`, of the deleted pointer or a copy
    of it (a variable initialized or assigned from it, or an object it was stored into),
    as (line, whether that use is another heap_delete), or None. Reading a field through
    the pointer before the delete makes no copy, and assigning the variable a new value
    after the delete ends its tie to the freed object."""
    arg = next((r for r in refs(call) if r.referenced.kind in (K.VAR_DECL, K.PARM_DECL)), None)
    if arg is None: return None
    alias = {arg.referenced.hash}
    changed = True
    while changed:                          # x = ... p ...;  T x = ... p ...;  x.f = p;
        changed = False
        for n, _ in walk(fn):
            if n.extent.start.offset >= call.extent.start.offset: continue
            if n.kind == K.VAR_DECL and n.hash not in alias and holds_pointer(n.type):
                if any(r.referenced.hash in alias for e in n.get_children() for r in copies(e)):
                    alias.add(n.hash); changed = True
            else:
                a = _assign(n)
                if a and holds_pointer(a[0].type) and any(r.referenced.hash in alias for r in copies(a[1])):
                    for r in refs(a[0])[:1]:
                        if r.referenced.hash not in alias: alias.add(r.referenced.hash); changed = True
    # the chain of statements from the function body down to the delete
    chain = []
    def find(n, path):
        if n.extent.start.offset <= call.extent.start.offset and call.extent.end.offset <= n.extent.end.offset:
            path = path + [n]
            if n == call: chain.extend(path); return True
            return any(find(k, path) for k in n.get_children())
        return False
    find(fn, [])
    if not chain: return None
    flow = _Flow([c for c, _ in walk(fn) if c.kind == K.CALL_EXPR and c.spelling == "heap_delete"])
    live = set(alias)
    # inside the delete's own statement: anything after the call in it (rare) is ignored
    for i in range(len(chain) - 1, 0, -1):
        parent, child = chain[i - 1], chain[i]
        if parent.kind == K.COMPOUND_STMT:
            sibs = list(parent.get_children())
            j = next(x for x, s in enumerate(sibs) if s == child)
            live, ends = flow.seq(sibs[j + 1:], live)
            if flow.hit: return flow.hit
            if ends or not live: return None
        elif parent.kind in _Flow.LOOPS:
            live = flow.stmt(parent, live)[0]       # the next turns of the loop
            if flow.hit: return flow.hit
            if not live: return None
        elif parent.kind in (K.CASE_STMT, K.DEFAULT_STMT):
            continue
        # if: the other branch does not run after this one; move on to what follows the if
    return None


def find_uaf(path: Path, flags):
    """Every heap_delete in the file whose pointer, or a copy of it, is used later in the
    same function: (delete line, function, use line)."""
    tu, errs = parse(path, flags)
    if errs: return []
    found = []
    for fn, _ in walk(tu.cursor):
        if fn.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.FUNCTION_TEMPLATE) or not in_main(fn, path.resolve()): continue
        if not fn.is_definition(): continue
        for c, _ in walk(fn):
            if c.kind == K.CALL_EXPR and c.spelling == "heap_delete":
                u = use_after(fn, c)
                if u is not None: found.append((c.extent.start.line, fn.spelling, u[0], u[1]))
    return found


def add_root_scope(path: Path, flags, line):
    """Make the void function around `line`, which calls a certified helper, a root by giving it
    a Scope. Returns its name, or None when it can't be one (not void, or it has a Scope already)."""
    tu, _ = parse(path, flags)
    me = path.resolve()
    fns = [c for c, _ in walk(tu.cursor)
           if c.kind == K.FUNCTION_DECL and c.is_definition() and in_main(c, me)
           and c.extent.start.line <= line <= c.extent.end.line]
    if not fns: return None
    fn = fns[-1]
    if fn.result_type.spelling != "void" or fn.spelling == "main": return None
    body = next((c for c in fn.get_children() if c.kind == K.COMPOUND_STMT), None)
    if body is None: return None
    src = path.read_bytes()
    text = src[body.extent.start.offset:body.extent.end.offset]
    if b"topstack::Scope" in text: return None
    at = body.extent.start.offset + 1
    src = src[:at] + b"\ntopstack::Scope topstack_root_scope;" + src[at:]
    path.write_bytes(src)
    return fn.spelling


def fn_span(path: Path, flags, name):
    """The first and last line of the definition of the function (or method) `name`, or None."""
    tu, _ = parse(path, flags)
    me = path.resolve()
    for c, _ in walk(tu.cursor):
        if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and c.spelling == name and c.is_definition() \
                and c.extent.start.file is not None and Path(c.extent.start.file.name).resolve() == me:
            return c.extent.start.line, c.extent.end.line
    return None


def follows(c, var):
    """Whether c is `var->...`, var a local, a field of a struct variable (`globals.front`) or the object's own (`rear`)."""
    return c.kind == K.MEMBER_REF_EXPR and "".join(t.spelling for t in c.get_tokens()).startswith(var + "->")


def surely_follows(c, var):
    """Whether evaluating c follows var, whatever the values: not only on the right of && or ||, in one arm of ?:, in a
    lambda, or in a statement under c."""
    if follows(c, var): return True
    ks = list(c.get_children())
    if c.kind == K.LAMBDA_EXPR or c.kind == K.CXX_UNARY_EXPR: return False
    if c.kind == K.CONDITIONAL_OPERATOR or c.kind in (K.IF_STMT, K.WHILE_STMT, K.SWITCH_STMT): ks = ks[:1]
    elif c.kind == K.BINARY_OPERATOR and len(ks) == 2:
        n = len(list(ks[0].get_tokens())); op = [t.spelling for t in c.get_tokens()][n:n + 1]
        if op and op[0] in ("&&", "||", "and", "or"): ks = ks[:1]
    elif c.kind in (K.COMPOUND_STMT, K.FOR_STMT, K.DO_STMT, K.CXX_FOR_RANGE_STMT, K.CXX_TRY_STMT): return False
    return any(surely_follows(k, var) for k in ks)


def right_of_and(cond, var):
    """(a, b) when cond is `a && b`, and b is sure to follow var where a may not."""
    while cond.kind in (K.PAREN_EXPR, K.UNEXPOSED_EXPR) and len(list(cond.get_children())) == 1: cond = next(cond.get_children())
    ks = list(cond.get_children())
    if cond.kind != K.BINARY_OPERATOR or len(ks) != 2 or [t.spelling for t in cond.get_tokens()][len(list(ks[0].get_tokens())):][:1] != ["&&"]: return None
    return ks if surely_follows(ks[1], var) and not surely_follows(ks[0], var) else None


def stops_on_null(st, var=None):
    """`if (p == nullptr) std::abort();`: the name p (or whether it is var), else None."""
    m = re.fullmatch(r"if\(([\w.]+)==nullptr\)\{?(?:std::)?abort\(\);?\}?", "".join(t.spelling for t in st.get_tokens())) if st.kind == K.IF_STMT else None
    return (m[1] if m else None) if var is None else bool(m) and m[1] == var


def add_null_guard(path: Path, flags, line, var):
    """Put `if (var == nullptr) std::abort();` in front of the statement on `line` that follows var, for a pointer the
    program knows is set there but the checker can't see. Only where that statement is sure to follow it, so the program
    stops where the original would have crashed, and nothing else changes. Returns True when it added one."""
    tu, _ = parse(path, flags)
    me = path.resolve(); src = path.read_bytes(); stop = f"if ({var} == nullptr) std::abort(); "
    mine = lambda c: c.extent.start.file is not None and Path(c.extent.start.file.name).resolve() == me
    up = {}
    for c, par in walk(tu.cursor):
        if par is not None and mine(c): up[(c.hash, c.extent.start.offset)] = par
    parent = lambda c: up.get((c.hash, c.extent.start.offset))
    best = None
    for c, par in walk(tu.cursor):
        if par is None or par.kind != K.COMPOUND_STMT or not mine(c) or c.kind in (K.COMPOUND_STMT, K.WHILE_STMT, K.FOR_STMT): continue
        if c.extent.start.line <= line <= c.extent.end.line and surely_follows(c, var) \
                and (best is None or best.extent.start.line < line): best = c      # the first of several on the line
    if best is None:
        # a while whose test follows var: `while (true) { if (var == nullptr) std::abort(); if (!(test)) break; ... }`
        loops = []
        for c, _ in walk(tu.cursor):
            if c.kind != K.WHILE_STMT or not mine(c): continue
            cond, body = list(c.get_children())[0], list(c.get_children())[-1]
            if c.extent.start.line <= line <= cond.extent.end.line + 1 and body.kind == K.COMPOUND_STMT and surely_follows(cond, var): loops.append((c, cond, body))
        text = lambda k: src[k.extent.start.offset:k.extent.end.offset].decode()
        for c, par in walk(tu.cursor) if not loops else ():
            # `while (a && b)`, or `if (!(a && b)) break;`, where b follows var: a first, then the test, then b
            if c.kind not in (K.WHILE_STMT, K.IF_STMT) or not mine(c): continue
            ks = list(c.get_children()); cond = ks[0]
            if not c.extent.start.line <= line <= cond.extent.end.line + 1: continue
            if c.kind == K.WHILE_STMT:
                ab = right_of_and(cond, var)
                if ab is None or ks[-1].kind != K.COMPOUND_STMT: continue
                path.write_bytes(src[:c.extent.start.offset] + f"while (true) {{ if (!({text(ab[0])})) break; {stop}if (!({text(ab[1])})) break;".encode() + src[ks[-1].extent.start.offset + 1:])
                return True
            if par is None or par.kind != K.COMPOUND_STMT or len(ks) != 2 or ks[1].kind != K.BREAK_STMT or cond.kind != K.UNARY_OPERATOR or not text(cond).startswith("!"): continue
            ab = right_of_and(next(cond.get_children()), var)
            if ab is None: continue
            path.write_bytes(src[:c.extent.start.offset] + f"if (!({text(ab[0])})) break; {stop}if (!({text(ab[1])})) break".encode() + src[ks[1].extent.end.offset:])
            return True
        if not loops: return False
        c, cond, body = max(loops, key=lambda t: t[0].extent.start.offset)
        test = src[cond.extent.start.offset:cond.extent.end.offset].decode()
        path.write_bytes(src[:c.extent.start.offset] + f"while (true) {{ {stop}if (!({test})) break;".encode() + src[body.extent.start.offset + 1:])
        return True
    # tested already, and not set since: another test won't help
    c, inner = best, None
    plain = "." not in var and any(x.kind in (K.VAR_DECL, K.PARM_DECL) and x.spelling == var for x, _ in walk(tu.cursor) if mine(x))
    end = best.extent.start.offset
    while c is not None and c.kind not in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.LAMBDA_EXPR):
        b = parent(c)
        if b is not None and b.kind in (K.WHILE_STMT, K.IF_STMT) and plain:
            # in the body of `while (p)` or `if (p != nullptr && ...)`, before p is set again
            ks = list(b.get_children()); t = "".join(t.spelling for t in ks[0].get_tokens())
            if len(ks) > 1 and ks[1] == c and "||" not in t and any(x in (var, f"{var}!=nullptr", f"{var}!=NULL", f"nullptr!={var}") for x in t.split("&&")) \
                    and not re.search(rf"(?<![\w.>]){re.escape(var)}\s*=[^=]|&\s*{re.escape(var)}\b", src[c.extent.start.offset:best.extent.start.offset].decode(errors="replace")): return False
        if c.kind in (K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.DO_STMT): end = c.extent.end.offset
        if b is not None and b.kind == K.COMPOUND_STMT:
            sibs = [k for k in b.get_children() if k.extent.start.offset < c.extent.start.offset]
            for k in reversed(sibs):
                if stops_on_null(k, var):
                    between = src[k.extent.end.offset:end].decode(errors="replace")
                    if not re.search(rf"(?<![\w.>]){re.escape(var)}\s*=[^=]|&\s*{re.escape(var)}\b", between) and (plain or "(" not in re.sub(r"\b(if|while|for)\s*\(|std::abort\(\)", "", between)): return False
                    break
        c = b
    s = best.extent.start.offset
    path.write_bytes(src[:s] + stop.encode() + src[s:])
    return True


def unguarded_use(path: Path, flags, var, caller):
    """The line of the first statement, in a function other than caller, that reads `var->` with
    no enclosing `if (var != nullptr)`: where a guard on a helper's pointer belongs."""
    tu, _ = parse(path, flags)
    me = path.resolve()
    for f, _ in walk(tu.cursor):
        if f.kind not in (K.FUNCTION_DECL, K.CXX_METHOD) or not f.is_definition() or f.spelling == caller: continue
        if f.extent.start.file is None or Path(f.extent.start.file.name).resolve() != me: continue
        def visit(c, guarded):
            if c.kind == K.IF_STMT:
                cond = list(c.get_children())[0]
                toks = [t.spelling for t in cond.get_tokens()]
                g = guarded or (var in toks and ("!=" in toks or toks == [var]))
                for k in list(c.get_children())[1:]:
                    r = visit(k, g)
                    if r: return r
                return None
            if c.kind == K.WHILE_STMT:
                cond = list(c.get_children())[0]
                toks = [t.spelling for t in cond.get_tokens()]
                g = guarded or (var in toks and "!=" in toks)
                return visit(list(c.get_children())[-1], g)
            if c.kind == K.MEMBER_REF_EXPR and not guarded:
                ks = list(c.get_children())
                if ks and ks[0].kind in (K.DECL_REF_EXPR, K.UNEXPOSED_EXPR) and ks[0].spelling == var and \
                        "->" in [t.spelling for t in c.get_tokens()]:
                    return c.extent.start.line
            for k in c.get_children():
                r = visit(k, guarded)
                if r: return r
                if c.kind == K.COMPOUND_STMT and stops_on_null(k, var): guarded = True
            return None
        r = visit(f, False)
        if r: return r
    return None


def root_scope_call(tu, path, line):
    """The heap_delete call on `line`, when the root opens a Scope first thing: every object the
    program makes then belongs to that Scope (helpers' objects are Escapes handed up to it), so
    the object is freed at the root's closing brace even without this delete."""
    root = next((c for c, _ in walk(tu.cursor) if c.kind == K.FUNCTION_DECL and c.spelling == "topstack_main"
                 and c.is_definition() and in_main(c, path)), None)
    if root is None: return None
    body = next((k for k in root.get_children() if k.kind == K.COMPOUND_STMT), None)
    first = next(iter(body.get_children()), None) if body is not None else None
    if first is None or first.kind != K.DECL_STMT or not any(
            v.kind == K.VAR_DECL and is_scope(v.type) for v in first.get_children()):
        return None
    return next((c for c, _ in walk(tu.cursor) if c.kind == K.CALL_EXPR and c.spelling == "heap_delete"
                 and c.extent.start.line == line and in_main(c, path)), None)


def say_size(path: Path, line, name):
    """`v.size() < n` on this line as `v.size() < static_cast<std::size_t>(n)`. True when there was one."""
    ls = path.read_text().split("\n"); n, size, op = re.escape(name), r"(?:\w+(?:\.|->))*\w+\.size\(\)", r"(?:<=|>=|==|!=|<|>)"
    if not 0 < line <= len(ls): return False
    t = re.sub(rf"({size}\s*{op}\s*){n}(?![\w.(\[]|->|\s*[-+*/%])", rf"\1static_cast<std::size_t>({name})", ls[line - 1])
    t = re.sub(rf"(?<![\w.>)\]])(?<![-+*/%] )(?<![-+*/%]){n}(\s*{op}\s*{size})(?!\s*[-+*/%])", rf"static_cast<std::size_t>({name})\1", t)
    if t == ls[line - 1]: return False
    ls[line - 1] = t; path.write_text("\n".join(ls)); return True


def next_null_test(path: Path, flags, every=False):
    """Tests the next pointer that is followed with no test of it around it or before it in its
    blocks. Returns (line, name) of the test it added, or None. every: also where a test that leaves with return, break or
    continue comes first, for a proof that can't use it."""
    tu, _ = parse(path, flags)
    me = path.resolve()
    todo = []

    def names(cond):
        t = "".join(t.spelling for t in cond.get_tokens())
        return {x for m in re.finditer(r"(?<![\w.>])(\w+)[!=]=(?:nullptr|NULL)|(?:nullptr|NULL)[!=]=(\w+)|(?:^|&&|\|\||[(!])(\w+)(?=$|&&|\|\||\))", t)
                for x in m.groups() if x}

    def leaves(st):
        ks = list(st.get_children()) if st.kind == K.COMPOUND_STMT else [st]
        return bool(ks) and (not every and ks[-1].kind in (K.RETURN_STMT, K.BREAK_STMT, K.CONTINUE_STMT) or "".join(t.spelling for t in ks[-1].get_tokens()).startswith("std::abort("))

    def visit(c, ok):
        if c.kind == K.COMPOUND_STMT:
            ok = set(ok)
            for st in c.get_children():
                visit(st, ok)
                ks = list(st.get_children())
                if st.kind == K.IF_STMT and len(ks) == 2 and leaves(ks[1]): ok |= names(ks[0])
                if st.kind == K.DECL_STMT and ks and "heap_new" in [t.spelling for t in st.get_tokens()]: ok.add(ks[0].spelling)
            return
        if c.kind in (K.IF_STMT, K.WHILE_STMT):
            ks = list(c.get_children())
            visit(ks[0], ok | names(ks[0]) if "&&" in [t.spelling for t in ks[0].get_tokens()] else ok)
            for k in ks[1:]: visit(k, ok | names(ks[0]))
            return
        if c.kind == K.MEMBER_REF_EXPR:
            m = re.match(r"(\w+)->", "".join(t.spelling for t in c.get_tokens()))
            if m and m[1] != "this" and m[1] not in ok: todo.append((c.extent.start.line, m[1]))
        for k in c.get_children(): visit(k, ok)

    for f, _ in walk(tu.cursor):
        if f.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and f.is_definition() and f.extent.start.file is not None \
                and Path(f.extent.start.file.name).resolve() == me: visit(f, set())
    return next(((l, x) for l, x in dict.fromkeys(todo) if add_null_guard(path, flags, l, x)), None)


def maybe_null_use(path: Path, flags, fname):
    """(line, var) of the first `var->` in function fname, where var is a pointer that may be null
    there as Goose sees it: no enclosing `if (var != nullptr)` / `while (var != nullptr)`, no
    earlier `if (var == nullptr) return ...;` in a block around it, and var is not a pointer that
    is only ever set from heap_new or an Escape."""
    tu, _ = parse(path, flags)
    me = path.resolve()
    fname = fname.split("::")[-1]
    fn = next((c for c, _ in walk(tu.cursor) if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD) and c.is_definition()
               and c.spelling == fname and c.extent.start.file is not None
               and Path(c.extent.start.file.name).resolve() == me), None)
    if fn is None: return None
    # pointers that are always set: declared from heap_new / an Escape and never assigned again
    sure = set()
    assigned = set()
    for c, par in walk(fn):
        if c.kind == K.BINARY_OPERATOR and [t.spelling for t in c.get_tokens()][1:2] == ["="]:
            l = list(c.get_children())[0]
            if l.kind == K.DECL_REF_EXPR: assigned.add(l.spelling)
    for c, par in walk(fn):
        if c.kind == K.VAR_DECL and c.type.kind == cl.TypeKind.POINTER:
            toks = [t.spelling for t in c.get_tokens()]
            if "heap_new" in toks or (len(toks) == 4 and toks[2] == "=" and toks[3].endswith("_escape")):
                if c.spelling not in assigned: sure.add(c.spelling)

    def tests(cond, ops):
        toks = [t.spelling for t in cond.get_tokens()]
        return [toks[i] for i in range(len(toks)) if toks[i] not in ("(", ")") and
                any(toks[i + 1:i + 2] == [o] or toks[i - 1:i] == [o] for o in ops)]

    def visit(c, guarded):
        if c.kind == K.COMPOUND_STMT:
            g = set(guarded)
            for st in c.get_children():
                r = visit(st, g)
                if r: return r
                if st.kind == K.IF_STMT:
                    ks = list(st.get_children())
                    body = ks[1]
                    exits = body.kind in (K.RETURN_STMT, K.BREAK_STMT, K.CONTINUE_STMT) or (
                        body.kind == K.COMPOUND_STMT and any(k.kind in (K.RETURN_STMT, K.BREAK_STMT, K.CONTINUE_STMT)
                                                             for k in body.get_children()))
                    if exits and len(ks) == 2:
                        g |= set(tests(ks[0], ("==",)))
                        toks = [t.spelling for t in ks[0].get_tokens()]
                        if toks[:1] == ["!"]: g |= {t for t in toks if t.isidentifier()}
            return None
        if c.kind in (K.IF_STMT, K.WHILE_STMT):
            ks = list(c.get_children())
            g = set(guarded) | set(tests(ks[0], ("!=",)))
            toks = [t.spelling for t in ks[0].get_tokens()]
            if len(toks) == 1: g.add(toks[0])
            r = visit(ks[1], g)
            if r: return r
            for k in ks[2:]:
                r = visit(k, guarded)
                if r: return r
            return None
        if c.kind == K.MEMBER_REF_EXPR:
            ks = list(c.get_children())
            b = ks[0] if ks else None
            while b is not None and b.kind == K.UNEXPOSED_EXPR and len(list(b.get_children())) == 1:
                b = list(b.get_children())[0]
            if b is not None and b.kind == K.DECL_REF_EXPR and b.type.kind == cl.TypeKind.POINTER and \
                    "->" in [t.spelling for t in c.get_tokens()] and b.spelling not in guarded and b.spelling not in sure:
                return c.extent.start.line, b.spelling
        for k in c.get_children():
            r = visit(k, guarded)
            if r: return r
        return None
    body = next((k for k in fn.get_children() if k.kind == K.COMPOUND_STMT), None)
    return visit(body, set()) if body is not None else None


def split_null_assign(path: Path, line, x, y):
    """`x = y;` on `line` becomes `if (y != nullptr) { x = y; } else { x = nullptr; }`."""
    lines = path.read_text().split("\n")
    if not (0 < line <= len(lines)): return False
    l = lines[line - 1]
    pat = re.compile(rf"(?<![\w.>]){re.escape(x)}\s*=\s*{re.escape(y)}\s*;")
    if len(pat.findall(l)) != 1: return False
    lines[line - 1] = pat.sub(f"if ({y} != nullptr) {{ {x} = {y}; }} else {{ {x} = nullptr; }}", l)
    path.write_text("\n".join(lines))
    return True


def method_field_use(path: Path, flags, line, obj, field):
    """The line of the first `field->` not already under `if (field != nullptr)` in a method
    called as `obj.m(...)`: on `line` if there is such a call there, else anywhere (the checker
    reports a placed body at its caller's first line)."""
    tu, _ = parse(path, flags)
    me = path.resolve()
    calls = []
    for c, _ in walk(tu.cursor):
        if c.kind != K.CALL_EXPR or c.extent.start.file is None or Path(c.extent.start.file.name).resolve() != me: continue
        if c.referenced is None or c.referenced.kind != K.CXX_METHOD: continue
        toks = [t.spelling for t in c.get_tokens()]
        if toks[:2] != [obj, "."]: continue
        calls.append(c)
    calls.sort(key=lambda c: (c.extent.start.line != line, c.extent.start.offset))
    for c in calls:
        d = c.referenced.get_definition()
        if d is None: continue
        def visit(n, guarded):
            if n.kind == K.IF_STMT:
                ks = list(n.get_children())
                ct = "".join(t.spelling for t in ks[0].get_tokens())
                g = guarded or (field + "!=nullptr") in ct or (field + "!=NULL") in ct
                r = visit(ks[0], guarded)
                if r: return r
                for k in ks[1:2]:
                    r = visit(k, g)
                    if r: return r
                for k in ks[2:]:
                    r = visit(k, guarded)
                    if r: return r
                return None
            if n.kind == K.MEMBER_REF_EXPR and not guarded and \
                    "".join(t.spelling for t in n.get_tokens()).startswith(field + "->"):
                return n.extent.start.line
            for k in n.get_children():
                r = visit(k, guarded)
                if r: return r
            return None
        r = visit(d, False)
        if r: return r
    return None


def drop_delete(path: Path, flags, line, root_ok=False):
    """Drop the heap_delete on `line` when a Scope above it frees the object anyway.
    Returns ("dropped", None), ("bug", use_line) or (None, None)."""
    tu, _ = parse(path, flags)
    call = scope_before(tu, path.resolve(), line)
    if call is None and root_ok: call = root_scope_call(tu, path.resolve(), line)
    if call is None: return None, None
    fn = next(c for c, _ in walk(tu.cursor)
              if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.FUNCTION_TEMPLATE, K.DESTRUCTOR, K.CONSTRUCTOR) and in_main(c, path.resolve())
              and c.extent.start.offset <= call.extent.start.offset <= c.extent.end.offset)
    u = use_after(fn, call)
    if u is not None: return "bug", u
    src = path.read_bytes()
    s, e = call.extent.start.offset, call.extent.end.offset
    j = e
    while j < len(src) and src[j:j + 1] in (b" ", b"\t"): j += 1
    if src[j:j + 1] == b";": e = j + 1
    ls = src.rfind(b"\n", 0, s) + 1
    le = src.find(b"\n", e); le = len(src) if le < 0 else le
    if src[ls:s].strip() == b"" and src[e:le].strip() == b"":
        src = src[:ls] + src[le + 1:]          # the whole line
    else:
        src = src[:s] + src[e:]
    path.write_bytes(src)
    return "dropped", None


marked_in = []


def whole_groups(a, out):
    """V97: some strings or containers changed and others stayed, and the result is not certified. Left alone altogether
    they may be ordinary code beside the TopStack code: when that is certified, it is the better result. Its report, or None."""
    import flow
    if not flow.split or flow.WHOLE: return None
    with tempfile.TemporaryDirectory() as d:
        t = Path(d) / out.name
        cmd = sys.argv[1:]; k = cmd.index("--") if "--" in cmd else len(cmd)
        own = [x for i, x in enumerate(cmd[:k]) if x not in ("-o", "--output", "--in-place") and not (i and cmd[i - 1] in ("-o", "--output"))]
        p = subprocess.run([sys.executable, os.path.abspath(__file__), *own, "-o", str(t), *cmd[k:]], capture_output=True, text=True, env={**os.environ, "TOPSTACK_WHOLE_GROUPS": "1"})
        if p.returncode or not t.exists() or "  verifier: " not in p.stdout or re.search(r"^  (verifier refused|not certified|the verifier gave no result)", p.stdout, re.M): return None
        out.write_bytes(t.read_bytes())
        return "  the strings and containers that could only partly change were left as they are: that way the program is certified\n" + p.stdout.replace(str(t), str(out)).rstrip()


def main():
    if os.environ.get("TOPSTACK_CONVERT_MEMORY"):                       # V78: in MB; a program of deep templates can want more than there is
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (int(os.environ["TOPSTACK_CONVERT_MEMORY"]) << 20,) * 2)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    argv = sys.argv[1:]
    flags = []
    if "--" in argv:
        i = argv.index("--"); flags = argv[i + 1:]; argv = argv[:i]
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("-o", "--output")
    ap.add_argument("--in-place", action="store_true")
    ap.add_argument("--scopes", help="topstack-scopes, to add the Scopes")
    ap.add_argument("--verify", help="the verifier's certify.py")
    ap.add_argument("--goose")
    ap.add_argument("--include", help="TopStack's include folder (for --verify)")
    ap.add_argument("--drop-refused-deletes", action="store_true")
    ap.add_argument("--hoist-print-args", action="store_true",
                    help="copy printf arguments that aren't plain locals into locals first")
    ap.add_argument("--auto-certify", action="store_true",
                    help="rewrite the program toward the certified subset (certify_rewrites.py): a void root "
                         "with a Scope, globals in a struct it owns, switch and do-while as if and while, ...")
    ap.add_argument("--verifier-flags", default="-fwrapv -fstack-clash-protection -ffp-contract=off -frounding-math")
    a = ap.parse_args(argv)
    if not a.output and not a.in_place: ap.error("give -o OUT or --in-place")
    # V69: the passes need TopStack's headers too: without them each one that uses TopStack was undone
    inc = a.include or (str(Path(__file__).resolve().parents[2] / "include"))
    if Path(inc, "topstack").is_dir() and not any(Path(f[2:]).resolve() == Path(inc).resolve() for f in flags if f.startswith("-I")):
        flags = [*flags, "-I" + str(Path(inc).resolve())]
    flags = [*flags, "-Wno-register"]         # `register`: an error for clang since C++17; old_spellings removes it
    src = Path(a.file)
    out = src if a.in_place else Path(a.output)
    if src.suffix == ".c" and out.suffix != ".c":        # V85: clang takes no -std=c++20 for a .c file
        out.write_bytes(src.read_bytes())
        flags = [*flags, f"-iquote{src.resolve().parent}"]; src = out

    public_names.learn(src, flags, inc)                       # V105: what other files of a project know of this one
    if a.auto_certify:                         # V73: OpenMP and old C first, both on the output file
        import old_c
        import parallel_loops
        for _ in range(8):                      # V104: `constexpr double LN2 = std::log(2.0);`: g++ takes it, clang does not
            names = {m[1] for e in old_c.errors(src, flags) if (m := re.search(r"constexpr variable '(\w+)' must be initialized by a constant expression", e))}
            t = src.read_text(errors="surrogateescape"); t2 = re.sub(r"\bconstexpr\b(?=[^;(){}=]*\b(\w+)\s*[={(])", lambda m: "const" if m[1] in names else m[0], t)
            if not names or t2 == t: break
            out.write_text(t2, errors="surrogateescape"); src = out
        was = src.read_bytes(); t = was.decode(errors="replace")
        marked, omp = parallel_loops.mark(t) if a.verify else (t, 0)       # V85: these loops get a chance at the end
        one = old_c.one_thread(marked)
        if one != t:
            print("  OpenMP removed: the converted program runs in one thread" + (f", but for the loops named below ({omp} to look at)" if omp else ""))
            out.write_text(one); src = out
            if omp: marked_in.append(out)
        import arenas, shapes                 # V77: what the program looks like, and an arena of its own
        t, k = arenas.standard(src.read_text(errors="replace"))             # V85
        if k:
            keep = src; out.write_text(t); src = out
            if old_c.errors(src, flags): src = keep; out.write_bytes(keep.read_bytes())
            else: print("  std::pmr: the arena goes, the Scope takes its place")
        first, plain = src.read_bytes(), src
        for own in (True, False):              # V78: without its macros if the arena they allocate from has to stay
            t, macs = arenas.macros(first.decode(errors="replace")) if own else (first.decode(errors="replace"), 0)
            rows = shapes.report(src, flags) if not old_c.errors(src, flags) else []
            if macs: out.write_text(t); src = out
            isc = old_c.errors(src, flags) and old_c.to_cpp(src, tmp := out.with_name(out.stem + "_cxx.cpp"), flags)
            if isc: out.write_text(tmp.read_text()); src = out
            out.with_name(out.stem + "_cxx.cpp").unlink(missing_ok=True); k = 0
            if not old_c.errors(src, flags):
                if not rows: rows = shapes.report(src, flags)
                if macs or any(s == "arena" for _, _, s, _ in rows):
                    if src != out: out.write_bytes(src.read_bytes())
                    k, names = arenas.lower(out, flags, macs)
                    if k: src = out
            if k or not macs: break
            if plain == out: out.write_bytes(first)
            src = plain
        if isc: print("  C brought to C++")
        got = shapes.roles(src, flags) if not old_c.errors(src, flags) else {}
        if rows: shapes.show(rows if k or not any(s == "arena" for _, _, s, _ in rows) else [(w, n, s, "stays (the program looks inside it)" if s == "arena" else d) for w, n, s, d in rows])
        shapes.show_roles(got)
        if k: print(f"  {k} allocation(s) from the arena {', '.join(names)} became ordinary ones: the Scope takes its place")
        if re.search(rb"\b[mc]alloc\s*\(", src.read_bytes()):
            if src != out: out.write_bytes(src.read_bytes())
            import certify_rewrites, array_rewrites                    # (the malloc may be in a macro)
            t = out.read_bytes(); array_rewrites.own_macros(out, flags)
            if old_c.errors(out, flags): out.write_bytes(t)
            k = old_c.nodes(out, flags)
            if k: src = out; print(f"  {k} malloc and free of single structs became new and delete")
            t = out.read_text(errors="replace")            # (what a macro put in parentheses)
            t2 = re.sub(r"(=\s*|\breturn\s+)\(\s*(new\s+[\w:]+(?:\(\))?|\([\w: ]+\*+\s*\)\s*[mc]alloc\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))\s*\)(\s*;)", r"\1\2\3", t)
            if t2 != t and src == out: out.write_text(t2)
        if src == out and not a.in_place and old_c.errors(src, flags): src = Path(a.file)
    if a.auto_certify and public_names.ALONE[0] and re.search(rb"\b(?:unique_ptr|shared_ptr)\s*<", src.read_bytes()):         # V78 (V105: in a project they stay)
        import smart_nodes
        if src != out: out.write_bytes(src.read_bytes())
        if b"template" in out.read_bytes():                                                         # V102: nodes in a class template are written out first
            import array_rewrites, text_fields, plain_forms
            was = out.read_bytes()
            plain_forms.early_templates(out, flags)
            if array_rewrites.write_instances(out, flags): text_fields.nested_structs(out, flags)
            if b"template" in out.read_bytes() and out.read_bytes() == was or parse(out, flags)[1]: out.write_bytes(was)
        if k := smart_nodes.smart_nodes(out, flags): src = out; print(f"  {k} unique_ptr and shared_ptr became plain pointers: the Scope owns the nodes")
    sw = Swap(src, flags)
    if sw.errors:
        print(f"{src}: does not parse; nothing changed")
        for d in sw.errors[:5]: print(f"  {d}")
        return 2
    text = sw.result()
    out.write_text(text)
    if sw.targets:
        from certify_rewrites import compiles
        if not compiles(out, flags):
            # e.g. a new in a template whose arguments heap_new cannot forward
            out.write_bytes(sw.src)
            if not compiles(out, flags): out.write_text(text)          # nor does the original
            else:
                print(f"{out}: the program with heap_new does not compile, so its new and delete are left as written")
                sw.counts = {"new": 0, "delete": 0}; sw.unsure = []
    print(f"{out}: {sw.counts['new']} new -> heap_new, {sw.counts['delete']} delete -> heap_delete")
    # --auto-certify turns many new[] arrays into GrowBufs later on: those are reported once it has run
    arrays = [(l, w) for l, w in sw.skipped if "HeapPool has no arrays" in w] if a.auto_certify else []
    for line, why in sorted(sw.skipped):
        if (line, why) not in arrays: print(f"  left as written, line {line}: {why}")
    if sw.unsure and not a.auto_certify:
        print(f"  check by hand: the new on line(s) {', '.join(map(str, sw.unsure))} was left as written and its "
              "result goes somewhere this tool can't follow; a converted heap_delete of it would abort")
    if a.hoist_print_args:
        import everyday2
        everyday2.shown_choices(out, flags)                # (before each printed value gets a variable of its own)
        k = hoist_print_args(out, flags)
        if k: print(f"  copied {k} printed value(s) into locals")
    if a.auto_certify:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import certify_rewrites
        done = certify_rewrites.apply_all(out, flags)
        # V105: what one rule leaves can be what an earlier one was waiting for (a struct made plain, and then a vector of them): once more, kept when less stays outside
        # TopStack
        def outside():
            t = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|#include[^\n]*', "", out.read_text(errors="replace"), flags=re.S)
            return len(re.findall(r"\bstd::(?:vector|list|forward_list|deque|queue|stack|priority_queue|(?:unordered_)?(?:multi)?(?:map|set)|array|optional)\s*<|\bstd::string\b|\bnew\s+[\w:(]", t))
        if (n := outside()):
            first = out.read_bytes(); more = certify_rewrites.apply_all(out, flags)
            if outside() < n and certify_rewrites.compiles(out, flags): done += [("once more:", 1)] + more
            else: out.write_bytes(first)
        if done: print("  rewrote toward the certified subset: " + ", ".join(f"{n} {k}" for n, k in done))
        if arrays:
            code = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', "", out.read_text(errors="replace"), flags=re.S)
            left = re.search(r"\bnew\b[^;({]*\[|\bdelete\s*\[", code)
            if not left: print(f"  {len(arrays)} new[] and delete[] became GrowBufs")
            else:
                for line, why in sorted(arrays): print(f"  left as written, or in part, line {line}: {why}")

    def scopes():
        if a.scopes:
            for w in run_scopes(a.scopes, out, flags):
                print("  scope:", re.sub(r"^.*?:(\d+): warning: ", r"line \1: ", w))
        if a.auto_certify:                                                    # V104: topstack-scopes does not know texts (this needs no other tool)
            import text_scopes
            if k := text_scopes.text_scopes(out, flags): print(f"  scope: {k} for texts that do not leave a function or a loop")

    scopes()
    uaf = find_uaf(out, flags)       # line numbers of the file as it now stands
    for line, fn, at, again in uaf:
        if again:
            print(f"  double delete in {fn}: the pointer deleted at line {line}, or a copy of it, is deleted again"
                  f" at line {at}; the original program has this bug too")
        else:
            print(f"  use after free in {fn}: the pointer deleted at line {line}, or a copy of it, is used"
                  f" at line {at}; the original program has this bug too")
    if not a.verify: return 1 if uaf else 0
    if not a.include: ap.error("--verify needs --include")
    vflags = a.verifier_flags.split()
    rounds = 16 if a.auto_certify else 8; tried = set()
    until = time.monotonic() + float(os.environ.get("TOPSTACK_CONVERT_SECONDS", "600"))      # V77: no new round after this
    for rnd in range(rounds):
        if rnd and time.monotonic() > until and rnd < rounds - 1:
            print("  stopped looking for a proof after TOPSTACK_CONVERT_SECONDS (600 unless set)"); rnd = rounds - 1
        problems, certified, raw = run_verify(a, out, vflags)
        if not problems and not certified:
            print("  the verifier gave no result:"); print("\n".join("    " + l for l in raw.splitlines()[-5:]))
            return 1
        dropped = 0
        if a.drop_refused_deletes and rnd < rounds - 1:
            for line, fn, kind, msg in sorted(problems, reverse=True):
                if any(u[0] == line for u in uaf): continue
                if a.auto_certify and fn != "topstack_main" and re.search(r"allocation form|heap_delete", msg) and \
                        not any(re.search(p_, msg) for p_, _, d_ in HINTS if not d_ and "heap_delete" not in p_):
                    # a helper's own `heap_delete` the checker refuses outright: the root's Scope frees
                    # the object anyway (drop_delete finds no delete on the line otherwise)
                    what, _ = drop_delete(out, flags, line, root_ok=True)
                    if what == "dropped":
                        print(f"  dropped the heap_delete at line {line} in {fn}: the root's Scope frees the object at its brace")
                        dropped += 1
                        continue
                for pat, hint, droppable in HINTS:
                    # in the root every object belongs to the root's Scope, so a delete of one it
                    # was not seen to make can wait for that Scope too
                    if fn == "topstack_main" and "was not made by topstack::heap_new" in pat: droppable = True
                    # a helper freeing an object it was handed: under --auto-certify the root's
                    # Scope frees it instead
                    helper = a.auto_certify and ("takes a local pointer variable" in pat or "was not made by" in pat)
                    if helper: droppable = True
                    if droppable and "heap_delete" in msg and re.search(pat, msg):
                        what, _ = drop_delete(out, flags, line, root_ok=helper)
                        if what == "dropped":
                            print(f"  dropped the heap_delete at line {line} in {fn}: the Scope above frees the object at its brace")
                            dropped += 1
                        break
        if a.auto_certify and rnd < rounds - 1:                    # V78: a second form, for the reasons the verifier gives, kept if it helps
            import second_forms
            what = second_forms.attempt(out, flags, problems, tried, lambda: run_verify(a, out, vflags)[:2])
            if what: print(f"  {what}"); continue
        if a.auto_certify and rnd < rounds - 1:
            for line, fn, kind, msg in sorted(problems):          # the first use first: its test settles the later ones
                m = re.match(r"`([\w.]+)` may be null here", msg)
                if m and add_null_guard(out, flags, line, m.group(1)):
                    print(f"  checked {m.group(1)} for null at line {line} in {fn}: the checker can't see that it is set there")
                    dropped += 1
                    continue
                # the verifier names a line by an identical statement elsewhere (two functions with
                # the same `out.push(n->val)`): look for the use in the function it names instead
                at = None
                if m and "." not in m.group(1):
                    span = fn_span(out, flags, fn)
                    if span and not (span[0] <= line <= span[1]):
                        lines = out.read_text().splitlines()
                        for L in range(span[0], span[1] + 1):
                            if f"{m.group(1)}->" in lines[L - 1] and add_null_guard(out, flags, L, m.group(1)):
                                at = L; break
                if at is not None:
                    print(f"  checked {m.group(1)} for null at line {at} in {fn}: the checker can't see that it is set there")
                    dropped += 1
                    continue
                if m and "." in m.group(1):
                    # `q.rear`: a field the checker saw through a method placed at a call on this
                    # line (V63): the test goes in the method, on its own field
                    at = method_field_use(out, flags, line, *m.group(1).split(".", 1))
                    if at and add_null_guard(out, flags, at, m.group(1).split(".", 1)[1]):
                        print(f"  checked {m.group(1).split('.', 1)[1]} for null at line {at}: the checker can't see that it is set there")
                        dropped += 1
                        continue
                # `x = y;` where x is known non-null there and y may be null: the same value, tested
                m = re.match(r"`(\w+)` is known to be non-null, and `(\w+)` may be null", msg)
                if m and split_null_assign(out, line, m.group(1), m.group(2)):
                    print(f"  tested {m.group(2)} before storing it in {m.group(1)} at line {line}: {m.group(1)} is known non-null there")
                    dropped += 1
                    continue
                # `x = p->f`: reading a pointer field gives a ... that may be null: p is the one to test
                m = re.match(r"`[^`]*?(\$u\d+_)?([\w.]+)->\w+`: reading a pointer field", msg) or \
                    re.match(r"`(\$u\d+_)?([\w.]+)->\w+` is not a pointer field of a pointer known to be non-null", msg)
                if m:
                    var = m.group(2)
                    at = line if not m.group(1) else unguarded_use(out, flags, var, fn)
                    if at and add_null_guard(out, flags, at, var):
                        print(f"  checked {var} for null at line {at} in {fn}: the checker can't see that it is set there")
                        dropped += 1
                        continue
                    if "." in var:
                        # `q.front->next` read in a method placed at its call (V63): test the field there
                        obj, fld = var.split(".", 1)
                        at = method_field_use(out, flags, line, obj, fld)
                        if at and add_null_guard(out, flags, at, fld):
                            print(f"  checked {fld} for null at line {at}: the checker can't see that it is set there")
                            dropped += 1
                            continue
                # V68, the proof about pointers: it names the line and the pointers followed there;
                # when those are tested already, an earlier one in the same loop is the one to test
                if kind == "NOT_PROVED" and re.match(r"cannot (?:show that .*not null here|show that every pointer|follow the pointers)", msg):
                    names = [x for x in re.findall(r"`([\w.]+)`", msg.split(";")[0])]
                    hit = next(((line, x) for x in names if add_null_guard(out, flags, line, x)), None)
                    # V77: every line the proof names gets its test in the same round (a proof is the slow part)
                    more = [hit] if hit else []
                    if not more and not dropped and not any("null here" in g or "every pointer" in g for _, _, _, g in problems[problems.index((line, fn, kind, msg)) + 1:]):
                        while len(more) < 6 and (h := next_null_test(out, flags)): more.append(h)
                    for h in more:
                        print(f"  checked {h[1]} for null at line {h[0]}: the checker can't see that it is set there")
                        dropped += 1
                    continue
                # Goose's own refusal names no variable: guard the first pointer Goose sees as optional
                if kind == "GOOSE_REJECT" and "optional value must be narrowed" in msg:
                    hit = maybe_null_use(out, flags, fn)
                    if hit and add_null_guard(out, flags, hit[0], hit[1]):
                        print(f"  checked {hit[1]} for null at line {hit[0]} in {fn}: Goose can't see that it is set there")
                        dropped += 1
                    continue
                # V86: `v.size() < n` compares as std::size_t: when that is refused, it says so
                m = re.match(r"`.*`: C\+\+ does this at type unsigned long(?: long)? and converts `([\w.]+)` \(an? (?:int|long|short)\) to it", msg) if kind == "CHECK_FAIL" else None
                if m and say_size(out, line, m.group(1)):
                    print(f"  wrote the conversion of {m.group(1)} to std::size_t at line {line}, which C++ does there anyway")
                    dropped += 1
                    continue
                # V86: a proof that names no place: the next pointer nothing has tested
                if kind == "GOOSE_REJECT" and "the direct proof could not follow this file" in msg and not dropped:
                    if h := next_null_test(out, flags) or next_null_test(out, flags, True):
                        print(f"  checked {h[1]} for null at line {h[0]}: the checker can't see that it is set there")
                        dropped += 1
                    continue
                # `$u0_p`: a variable of a helper the checker inlined into fn; the line is fn's
                m = re.match(r"`\$u\d+_(\w+)` may be null here", msg)
                if m:
                    at = unguarded_use(out, flags, m.group(1), fn)
                    if at and add_null_guard(out, flags, at, m.group(1)):
                        print(f"  checked {m.group(1)} for null at line {at}: the checker can't see that it is set there")
                        dropped += 1
        if rnd < rounds - 1:
            for line, fn, kind, msg in problems:
                if "ordinary code calls or references the certified helper" in msg:
                    r = add_root_scope(out, flags, line)
                    if r:
                        print(f"  gave {r} a Scope so it can call the certified helpers as a root")
                        dropped += 1
                        break
        if dropped:
            scopes()
            uaf = find_uaf(out, flags)
            continue
        if a.auto_certify and certified and not problems and not uaf:       # V77: nodes nothing frees go on the Scope's stack
            import shapes, small_links
            def still(limit=None):                                            # certified as it is now?
                was = os.environ.get("TOPSTACK_PROOF_SECONDS")
                if limit: os.environ["TOPSTACK_PROOF_SECONDS"] = limit
                try: p2, c2, _ = run_verify(a, out, vflags)
                finally:
                    if limit and was is None: del os.environ["TOPSTACK_PROOF_SECONDS"]
                    elif limit: os.environ["TOPSTACK_PROOF_SECONDS"] = was
                return c2 if c2 and not p2 else None
            heap = out.read_bytes(); k = shapes.place_nodes(out, flags); made = out.read_bytes()
            # V78: last, small links for the pointers between them; both at once first, a verification being the slow part
            n = small_links.small_links(out, flags) if b"topstack::make<" in made else 0
            c2 = still("60") if n else None
            if c2 is None:
                n = 0; out.write_bytes(made); c2 = still() if k else certified
                if c2 is None: k = 0; out.write_bytes(heap); c2 = certified
            certified = c2
            if k: print(f"  {k} heap_new became make: nothing frees these objects before their Scope")
            if n: print(f"  {n} pointer field(s) became OptRef16, 2 bytes each instead of 8")
        if a.auto_certify:                                                    # V85
            seen, last = (problems, certified), []
            def judge():
                last[:] = [run_verify(a, out, vflags)]; p2, c2, _ = last[0]
                bad = next((x for x in p2 if x[2] in ("PARALLEL", "FILE")), None)
                if bad: return bad[3]
                if not p2 and (c2 or not certified): return None
                if not problems: return f"the verifier: {p2[0][3]}" if p2 else "the verifier gave no result"
                return None if sum(1 for x in p2 if x[2] != "NOT_PROVED") <= sum(1 for x in problems if x[2] != "NOT_PROVED") and len(p2) <= len(problems) else f"the verifier: {next((x[3] for x in p2 if x[3] not in {y[3] for y in problems}), 'more lines are left')}"
            loops = parallel_loops.attempt(out, flags, bool(certified and all(x[2] == "NOT_PROVED" for x in problems)), judge)
            for line, yes, what in loops: print(f"  OpenMP loop at line {line}: " + (f"runs on every core, {what}" if yes else f"stays on one thread: {what}"))
            if any(yes for _, yes, _ in loops):
                p2, c2, _ = run_verify(a, out, vflags) if not all(yes for _, yes, _ in loops) or not last else last[0]
                problems, certified = p2, c2
        if a.auto_certify and problems and not uaf and (better := whole_groups(a, out)): print(better); return 0
        opened = []
        if not any(kind == "NOT_PROVED" for _, _, kind, _ in problems):
            for c in certified: print("  verifier:", c)
            for w in getattr(a, "warned", ()): print(f"  verifier: WARNING: {w}. The original program has this bug too: there it is a use after free")
        for line, fn, kind, msg in problems:
            hint = None if any(u[0] == line for u in uaf) else next((h for p, h, _ in HINTS if re.search(p, msg)), None)
            if kind == "NOT_PROVED": opened.append((line, fn, msg)); continue
            print(f"  verifier refused line {line} in {fn} ({kind}): {msg}")
            if hint: print(f"    what it means: {hint}")
        if opened:
            print("  not certified: nothing was added to the program for these lines. Each needs a test of yours, or a fix:")
            for line, fn, msg in opened: print(f"    line {line} in {fn}: not proved: {msg}")
        if a.auto_certify: shapes.show_result(got, certified, problems)
        return 1 if getattr(a, "warned", ()) else 0 if not problems and not uaf else 1
    return 1


if __name__ == "__main__":
    if "PYTHONHASHSEED" not in os.environ:                # V101: a set's order changes from run to run without it: one program, one result
        os.execve(sys.executable, [sys.executable, *sys.argv], dict(os.environ, PYTHONHASHSEED="0"))
    try: sys.exit(main())
    finally:                                   # V85: no mark stays behind, also where the tool gave up early
        for f in marked_in:
            import parallel_loops
            t = f.read_text(errors="replace")
            if parallel_loops.MARK.search(t): f.write_text(parallel_loops.MARK.sub("", t))

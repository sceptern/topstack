"""Small libclang helpers shared by certify.py and astcmp.py (V23: these replace the
mirror.py and selective.py modules of the old V1-V4 verifier).

TRUSTED: topstack_node() decides whether a file uses TopStack at all (an ORDINARY file
is compiled unchanged)."""
from __future__ import annotations
import gc
import re
import subprocess
from pathlib import Path
from clang import cindex as cl

K = cl.CursorKind


# Speed only. The libclang binding makes a new C callback for every node it is asked the children of, and the passes walk the same tree many times, most of
# it the compiler's own headers. A parsed tree never changes, so one callback serves all nodes, and a node remembers its children. Same nodes, same order.
@cl.callbacks["cursor_visit"]
def _collect(child, parent, out):
    out.append(child)
    return 1                                    # go on with the next child


def _children(self):
    got = self.__dict__.get("_children")
    if got is None:
        got = []
        cl.conf.lib.clang_visitChildren(self, _collect, got)
        tu = self._tu
        for c in got: c._tu = tu                # as the binding does: a node keeps its tree alive
        self._children = got = got or ()        # most have none
    return iter(got)


def _preorder(self):
    todo = [self]
    while todo:
        c = todo.pop()
        yield c
        todo.extend(reversed(list(_children(c))))


_root, _roots, _dropped = cl.TranslationUnit.cursor.fget, [], [0]


def _cursor(self):
    """The tree's root, the same node each time, for the last few trees. An older one forgets its nodes' children (they are only asked for again if it is
    still used): something that holds a single node would otherwise keep hundreds of megabytes."""
    for tu, c in _roots:
        if tu is self: return c
    c = _root(self)
    _roots.append((self, c))
    if len(_roots) > 2:
        todo = [_roots.pop(0)[1]]
        while todo: todo.extend(todo.pop().__dict__.pop("_children", ()))
        _dropped[0] += 1
        if _dropped[0] % 8 == 0: gc.collect()   # a run over many files: the trees themselves, held by loops of objects that nothing uses any more
    return c


cl.Cursor.get_children, cl.Cursor.walk_preorder = _children, _preorder
cl.TranslationUnit.cursor = property(_cursor)
gc.set_threshold(100_000, 10, 10)              # a tree is a few hundred thousand objects that all stay: looking through them again and again finds nothing


def is_scope(t):
    """V102 (TRUSTED): whether t is topstack::Scope, which is `using Scope = BasicScope<Stack>`: the one instance the model calls a Scope.
    A BasicScope of another stack (a CompactStack) is not. Asked of the template argument, not of the spelling: clang spells an explicit
    specialization the way it was written, so `BasicScope<Stack>` could name another Stack."""
    t = t.get_canonical(); d = t.get_declaration(); p = d.semantic_parent
    return (d.spelling == "BasicScope" and p is not None and p.kind == K.NAMESPACE and p.spelling == "topstack"
            and p.semantic_parent.kind == K.TRANSLATION_UNIT and t.get_num_template_arguments() == 1
            and t.get_template_argument_type(0).get_canonical().spelling == "topstack::Stack")


def kids(c):
    return list(c.get_children())


def ts(c):
    return "".join(t.spelling for t in c.get_tokens() if t.kind != cl.TokenKind.COMMENT)


def walk(c):
    yield c
    for x in kids(c):
        yield from walk(x)


GCC_OWN = re.compile(r"/lib(?:64|32|exec)?/gcc/[^/]+/[^/]+/include(?=/|$)")      # the headers that come with gcc itself: <emmintrin.h>, <stddef.h>
_CLANG_OWN = []


def gcc_own(tu):
    """Does an error of this parse lie in a header that only gcc can read?"""
    return any(d.severity >= cl.Diagnostic.Error and d.location.file is not None and GCC_OWN.search(d.location.file.name) for d in tu.diagnostics)


def clang_own(dirs):
    """The same search list with clang's own headers in the place of gcc's own, as clang++ reads them (V106)."""
    for c in ("clang++-18", "clang++"):
        try: d = Path(subprocess.run([c, "-print-resource-dir"], text=True, capture_output=True, check=True).stdout.strip()) / "include"
        except (OSError, subprocess.CalledProcessError): continue
        if d.is_dir(): return [str(d) if GCC_OWN.search(str(Path(x).resolve())) else x for x in dirs]
    return dirs


def use_clang_own(): _CLANG_OWN[:] = [True]                                       # for the rest of this run


def system_includes(cxx, native=False):
    p = subprocess.run([cxx, "-E", "-x", "c++", "-", "-v"], input="", text=True, capture_output=True, check=True)
    b = p.stderr.split("#include <...> search starts here:")[1].split("End of search list.")[0]
    dirs = [x for l in b.splitlines() if l.strip() for x in ("-isystem", l.strip())]
    return clang_own(dirs) if _CLANG_OWN and not native else dirs


def topstack_node(c, include):
    # Type and declaration identity both matter: aliases and operator overloads are also
    # recognized. Only resolved TopStack header declarations count.
    if "topstack::" in c.type.get_canonical().spelling: return True
    r = c.referenced
    if r is not None and r.location.file:
        try:
            if Path(r.location.file.name).resolve().is_relative_to(include / "topstack"): return True
        except OSError: return True
    return False

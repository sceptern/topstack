"""V104, speed only: the libclang binding builds a node's children, and the places a node starts and ends, again each time they are asked for, and some 500 passes ask
for the same tree. A parsed tree never changes: a node remembers its children, a range its two ends, and the root which nodes the file itself wrote. (The verifier's
clangutil.py does the same for its own passes.) Same nodes, same order."""
from clang import cindex as cl


@cl.callbacks["cursor_visit"]
def _collect(child, parent, out):
    out.append(child)
    return 1


def _children(self):
    got = self.__dict__.get("_children")
    if got is None:
        got = []
        cl.conf.lib.clang_visitChildren(self, _collect, got)
        tu = self._tu
        for c in got: c._tu = tu
        self._children = got = got or ()
    return iter(got)


_root = cl.TranslationUnit.cursor.fget


def _cursor(self):
    c = self.__dict__.get("_topstack_root")
    if c is None: c = self.__dict__["_topstack_root"] = _root(self)
    return c


def own(c):
    """The children of the root c that stand in the file itself, not in a header."""
    got = c.__dict__.get("_own")
    if got is None: got = c._own = [x for x in _children(c) if x.location.file is not None and x.location.file.name == c.spelling]
    return got


def forget(tu):
    """A tree that nothing will ask about again lets go of its nodes: they and it hold each other."""
    c = tu.__dict__.pop("_topstack_root", None); todo = [c] if c is not None else []
    while todo:
        d = todo.pop().__dict__; d.pop("_own", None); todo.extend(d.pop("_children", ()))


_start, _end = cl.SourceRange.start.fget, cl.SourceRange.end.fget


def _first(self):
    v = self.__dict__.get("_first")
    if v is None: v = self._first = _start(self)
    return v


def _last(self):
    v = self.__dict__.get("_last")
    if v is None: v = self._last = _end(self)
    return v


cl.Cursor.get_children = _children
cl.TranslationUnit.cursor = property(_cursor)
cl.SourceRange.start, cl.SourceRange.end = property(_first), property(_last)

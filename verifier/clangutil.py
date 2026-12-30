"""Small libclang helpers shared by certify.py and astcmp.py (V23: these replace the
mirror.py and selective.py modules of the old V1-V4 verifier).

TRUSTED: topstack_node() decides whether a file uses TopStack at all (an ORDINARY file
is compiled unchanged)."""
from __future__ import annotations
import subprocess
from pathlib import Path
from clang import cindex as cl

K = cl.CursorKind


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


def system_includes(cxx):
    p = subprocess.run([cxx, "-E", "-x", "c++", "-", "-v"], input="", text=True, capture_output=True, check=True)
    b = p.stderr.split("#include <...> search starts here:")[1].split("End of search list.")[0]
    return [x for l in b.splitlines() if l.strip() for x in ("-isystem", l.strip())]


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

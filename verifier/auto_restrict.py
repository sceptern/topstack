"""V32: add `__restrict` to every buffer and pool reference parameter that certified code may
mark (README, "The certified subset": a function's or method's non-const `GrowBuf` or
`SlotPool` reference parameter), so nobody has to work out where it is allowed.

UNTRUSTED. The launcher certifies the rewritten copy and compiles exactly that copy, so a
wrong insertion here can only make the copy fail to certify (the launcher then compiles the
original, certified without it). It never weakens what CERTIFIED means: astcmp's E20 and the
checker's alias rule decide, as they do for a `__restrict` written by hand.

What is marked: parameters of functions at namespace scope and of methods of plain structs
and classes (also defined outside the class), on every declaration of them. Not marked:
constructors, templates and their members, lambdas, `const` references, pointers, and
anything spelled through a macro or a reference alias."""
from __future__ import annotations
import re
import sys
from pathlib import Path
from clang import cindex as cl

K = cl.CursorKind
BUF_REF = re.compile(r"topstack::(GrowBuf|SlotPool)<.*> &")
FUNCS = (K.FUNCTION_DECL, K.CXX_METHOD)
SCOPES = (K.NAMESPACE, K.STRUCT_DECL, K.CLASS_DECL, K.LINKAGE_SPEC, K.UNEXPOSED_DECL)


def _in_main(c, path):
    return c.location.file is not None and c.location.file.name == str(path)


def _functions(node, path):
    """Functions and methods declared in this file, never looking inside a function body
    (so lambdas, local classes and closures are left out) or into templates."""
    for c in node.get_children():
        if not _in_main(c, path):
            continue
        if c.kind in FUNCS:
            yield c
        elif c.kind in SCOPES:
            yield from _functions(c, path)


def _eligible(fn):
    if fn.kind == K.CXX_METHOD:
        cls = fn.semantic_parent
        if cls is None or cls.kind not in (K.STRUCT_DECL, K.CLASS_DECL):
            return False
        # A member of a class template, or of a class inside one.
        p = cls
        while p is not None and p.kind != K.TRANSLATION_UNIT:
            if p.kind in (K.CLASS_TEMPLATE, K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION, K.FUNCTION_TEMPLATE):
                return False
            p = p.semantic_parent
    return True


def insertion_points(tu, path):
    """Byte offsets just after the `&` of each parameter to mark."""
    points = set()
    for fn in _functions(tu.cursor, path):
        if not _eligible(fn):
            continue
        for prm in fn.get_arguments():
            spelled = prm.type.get_canonical().spelling
            if "__restrict" in spelled or spelled.startswith("const ") or not BUF_REF.fullmatch(spelled):
                continue
            toks = [t for t in prm.get_tokens()]
            if not toks or any(t.location.file is None or t.location.file.name != str(path) for t in toks):
                continue
            name_at = prm.location.offset if prm.spelling else None
            amps = [t for t in toks if t.spelling == "&" and (name_at is None or t.extent.end.offset <= name_at)]
            if len(amps) != 1:
                continue          # `&&`, a reference alias, or a shape not worth guessing at
            points.add(amps[0].extent.end.offset)
    return sorted(points)


def rewrite(path: Path, parse_args) -> tuple[str | None, int]:
    """The source with `__restrict` added, and how many parameters were marked; None when
    there is nothing to mark or the file does not parse."""
    tu = cl.Index.create().parse(str(path), args=list(parse_args))
    if any(d.severity >= cl.Diagnostic.Error for d in tu.diagnostics):
        return None, 0
    points = insertion_points(tu, path)
    if not points:
        return None, 0
    data = path.read_bytes()
    out, last = [], 0
    for at in points:
        out += [data[last:at], b" __restrict"]
        last = at
    out.append(data[last:])
    return b"".join(out).decode(), len(points)


if __name__ == "__main__":
    # python auto_restrict.py file.cpp [clang args...]  prints the rewritten file
    from clangutil import system_includes
    text, n = rewrite(Path(sys.argv[1]).resolve(), sys.argv[2:] + system_includes("g++"))
    sys.stdout.write(text if text is not None else Path(sys.argv[1]).read_text())
    print(f"auto_restrict: {n} parameter(s) marked", file=sys.stderr)

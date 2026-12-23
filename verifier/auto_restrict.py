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
anything spelled through a macro or a reference alias.

V69: `__restrict` only works on parameters, so a loop that writes a byte buffer which is a
local of its function is first moved into a function of its own (split_loops), where the buffers
are parameters: `loop` becomes `f_loop12(a, b, n);`. A write of a char may change anything as
far as the compiler knows, the buffers' own pointers too, so such a loop is not vectorized
without this. Only loops that index buffers and compute numbers are moved."""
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


BYTES = re.compile(r"topstack::GrowBuf<(char|signed char|unsigned char)>")
ANY_BUF = re.compile(r"topstack::GrowBuf<([\w ]+)>")
NUMBERS = {"int", "char", "bool", "unsigned int", "long", "long long", "unsigned long", "unsigned long long", "short",
           "unsigned short", "signed char", "unsigned char", "float", "double"}
LOOPS = (K.FOR_STMT, K.WHILE_STMT)
INNER = (K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR, K.COMPOUND_STMT, K.DECL_STMT, K.IF_STMT,
         K.BREAK_STMT, K.CONTINUE_STMT, K.BINARY_OPERATOR, K.UNARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR, K.PAREN_EXPR,
         K.UNEXPOSED_EXPR, K.INTEGER_LITERAL, K.CHARACTER_LITERAL, K.FLOATING_LITERAL, K.CXX_BOOL_LITERAL_EXPR,
         K.CONDITIONAL_OPERATOR, K.TYPE_REF, K.NAMESPACE_REF, K.TEMPLATE_REF, K.NULL_STMT, *LOOPS)


def _spelled(t):
    return t.get_canonical().spelling


def _bare(c):
    while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(list(c.get_children())) == 1:
        c = next(iter(c.get_children()))
    return c


def _movable(loop, path):
    """(buffers, numbers read, number written or None) when the loop can be a function, else None."""
    lo, hi = loop.extent.start.offset, loop.extent.end.offset
    bufs, nums, written, byte_write = {}, {}, {}, False
    for x in loop.walk_preorder():
        if x.location.file is None or x.location.file.name != str(path): return None
        if x.kind in INNER: pass
        elif x.kind == K.VAR_DECL:
            if _spelled(x.type) not in NUMBERS: return None
        elif x.kind == K.CALL_EXPR:
            if x.spelling not in ("operator[]", "size") or x.referenced is None \
                    or not str(x.referenced.location.file or "").endswith("topstack/grow_buf.hpp"): return None
        elif x.kind == K.MEMBER_REF_EXPR:
            if x.spelling != "size": return None
        elif x.kind == K.DECL_REF_EXPR:
            r = x.referenced
            if r is not None and r.spelling == "operator[]": continue
            if r is None or r.kind not in (K.VAR_DECL, K.PARM_DECL): return None
            if lo <= r.location.offset < hi and r.location.file.name == str(path): continue
            if r.semantic_parent is None or r.semantic_parent.kind not in FUNCS: return None
            t = _spelled(r.type)
            if (m := ANY_BUF.fullmatch(t)) and (m[1] in NUMBERS) and r.kind == K.VAR_DECL: bufs[r.spelling] = (r.location.offset, t)
            elif t.removeprefix("const ") in NUMBERS: nums[r.spelling] = (r.location.offset, t.removeprefix("const "))
            else: return None
        else:
            return None
        tgt = None
        if x.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR):
            a, b = list(x.get_children())
            op = [t.spelling for t in x.get_tokens() if t.extent.start.offset >= a.extent.end.offset][:1]
            if not op: return None                                       # (spelled by a macro)
            if x.kind == K.COMPOUND_ASSIGNMENT_OPERATOR or op == ["="]: tgt = _bare(a)
        elif x.kind == K.UNARY_OPERATOR:
            ks = [t.spelling for t in x.get_tokens()]
            if not ks: return None                                       # (spelled by a macro)
            if {"++", "--"} & {ks[0], ks[-1]}: tgt = _bare(next(iter(x.get_children())))
        if tgt is not None and tgt.kind == K.DECL_REF_EXPR and tgt.referenced is not None \
                and not lo <= tgt.referenced.location.offset < hi: written[tgt.spelling] = True
        elif tgt is not None and tgt.kind == K.CALL_EXPR and re.fullmatch(r"(signed |unsigned )?char", _spelled(tgt.type)): byte_write = True
    if not byte_write or len(written) > 1 or not any(BYTES.fullmatch(t) for _, t in bufs.values()): return None
    if any(w not in nums for w in written): return None
    return bufs, nums, next(iter(written), None)


def split_loops(tu, path, data: bytes):
    """V69: the source with those loops as functions of their own (each on one line, so the
    others keep their line numbers), and how many."""
    macros = {m.decode() for m in re.findall(rb"^[ \t]*#[ \t]*define[ \t]+(\w+)", data, re.M)}
    cuts, taken = [], {t.spelling for t in tu.cursor.get_tokens() if t.kind == cl.TokenKind.IDENTIFIER}
    for fn in _functions(tu.cursor, path):
        if not fn.is_definition() or not _eligible(fn): continue
        top = fn
        while top.semantic_parent is not None and top.semantic_parent.kind in (K.STRUCT_DECL, K.CLASS_DECL): top = top.semantic_parent
        def find(c):
            for x in c.get_children():
                if x.kind in LOOPS and (got := _movable(x, path)) is not None: yield x, got
                else: yield from find(x)
        for loop, (bufs, nums, out) in find(fn):
            toks = [t for t in loop.get_tokens()]
            if not toks or any(t.location.file is None or t.location.file.name != str(path) for t in toks): continue
            if any(t.spelling in macros for t in toks): continue           # (it may write what is not seen here)
            name = f"{fn.spelling}_loop{loop.location.line}"
            if name in taken: continue
            taken.add(name)
            args = sorted([(*v, n) for n, v in {**bufs, **nums}.items()])
            prm = ", ".join(t + ("& " if n in bufs else " ") + n for _, t, n in args)
            code = " ".join(t.spelling for t in toks if t.kind != cl.TokenKind.COMMENT)
            rt = nums[out][1] if out else "void"
            text = f"static {rt} {name}({prm}) {{ {code}{'' if code.rstrip().endswith(('}', ';')) else ';'}{f' return {out};' if out else ''} }} "
            end = loop.extent.end.offset
            if data[end:end + 1] == b";": end += 1
            old = data[loop.extent.start.offset:end]
            call = f"{out + ' = ' if out else ''}{name}({', '.join(n for _, _, n in args)});"
            cuts.append((top.extent.start.offset, top.extent.start.offset, text.encode()))
            cuts.append((loop.extent.start.offset, end, call.encode() + b"\n" * old.count(b"\n")))
    if not cuts: return None, 0
    out, last = [], 0
    for a, b, new in sorted(cuts, key=lambda c: c[0]):
        out += [data[last:a], new]; last = b
    return b"".join(out + [data[last:]]), len(cuts) // 2


def rewrite(path: Path, parse_args, *, loops=False) -> tuple[str | None, int]:
    """The source with `__restrict` added, and how many parameters were marked; None when
    there is nothing to mark or the file does not parse."""
    tu = cl.Index.create().parse(str(path), args=list(parse_args))
    if any(d.severity >= cl.Diagnostic.Error for d in tu.diagnostics):
        return None, 0
    data = path.read_bytes()
    if loops:
        moved, n = split_loops(tu, path, data)
        if moved is None: return None, 0
        tu = cl.Index.create().parse(str(path), args=list(parse_args), unsaved_files=[(str(path), moved.decode())])
        if any(d.severity >= cl.Diagnostic.Error for d in tu.diagnostics): return None, 0
        data = moved
    points = insertion_points(tu, path)
    if not points:
        return None, 0
    out, last = [], 0
    for at in points:
        out += [data[last:at], b" __restrict"]
        last = at
    out.append(data[last:])
    return b"".join(out).decode(), len(points)


if __name__ == "__main__":
    # python auto_restrict.py file.cpp [clang args...]  prints the rewritten file
    from clangutil import system_includes
    P, A = Path(sys.argv[1]).resolve(), sys.argv[2:] + system_includes("g++")
    text, n = rewrite(P, A, loops=True)
    if text is None: text, n = rewrite(P, A)
    sys.stdout.write(text if text is not None else Path(sys.argv[1]).read_text())
    print(f"auto_restrict: {n} parameter(s) marked", file=sys.stderr)

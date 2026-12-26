"""V86: structs with an array in them, in a buffer, for files with parallel calls: `struct Counts { int n[256] = {}; };`, one per part of the work.

TRUSTED. It works on the copy parallel.py makes, in which the parallel calls are ordinary loops, before the checker sees it. The checked subset has no
array fields in a buffer's structs, so each such field becomes a buffer of its own that holds the arrays one after another:

    parts[p].n[b]            topstack_parts_n[p * 256 + b]
    parts.push(Counts{})     the same, and 256 zeros on topstack_parts_n

These name the same objects as long as p is in range and b is in 0 to 255. `b` out of that range would reach a neighbour here and be undefined in the
program, so it has to be proved, not tested: the index also reads place b of an array of 256 and element p of `parts`, times 0. The checker has to
show that both reads are in range, whatever they are multiplied with.

What a program does with such a buffer in any other way is refused: elements by value, by reference or by pointer, push of anything but `S{}`, clear,
truncate, a field of a struct. Every use of the buffer's name is looked at, and every variable, parameter and result of these types."""
from __future__ import annotations
import re
from pathlib import Path
from clang import cindex as cl

K, TK = cl.CursorKind, cl.TypeKind
ZERO = {TK.FLOAT: "0.0f", TK.DOUBLE: "0.0", TK.BOOL: "false", TK.INT: "0", TK.UINT: "0u", TK.LONG: "0l", TK.LONGLONG: "0ll", TK.ULONG: "0ul", TK.ULONGLONG: "0ull", TK.CHAR_S: "'\\0'", TK.UCHAR: "0", TK.SHORT: "0", TK.USHORT: "0", TK.SCHAR: "0"}
MOST = 4096


class Refused(Exception):
    def __init__(self, node, why): super().__init__(why); self.line = node.location.line; self.why = why


def kids(c): return list(c.get_children())


def walk(c, up=()):
    yield c, up
    for k in c.get_children(): yield from walk(k, (*up, c))


def canon(t): return t.get_canonical()
def noref(t): t = canon(t); return canon(t.get_pointee()) if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t


def element(t):
    """S of a topstack::GrowBuf<S>, S a struct."""
    t = noref(t)
    if t.kind != TK.RECORD or not re.fullmatch(r"(?:const )?topstack::GrowBuf<.*>", t.spelling): return None
    e = canon(t.get_template_argument_type(0))
    return e.get_declaration().get_definition() if e.kind == TK.RECORD else None


def arrays(d):
    return [f for f in kids(d) if f.kind == K.FIELD_DECL and canon(f.type).kind == TK.CONSTANTARRAY] if d is not None else []


def flatten(path: Path, args) -> str | None:
    """The file with such fields as buffers of their own, line for line; None when it has none."""
    src = path.read_bytes()
    tu = cl.Index.create().parse(str(path), args=args, options=cl.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    if any(d.severity >= cl.Diagnostic.Error for d in tu.diagnostics): return None                # certify says what is wrong
    top = [c for c in kids(tu.cursor) if c.location.file is not None and c.location.file.name == str(path)]
    nodes = [x for c in top for x in walk(c)]
    text = lambda c: src[c.extent.start.offset:c.extent.end.offset].decode(errors="replace")
    types = {}
    for c, _ in nodes:
        d = element(c.type) if c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) else None
        if arrays(d): types[d.hash] = d
    if not types: return None
    if re.search(rb"\btopstack_(?:len_|pad\b|flat_)", src): raise Refused(top[0], "names that start with `topstack_len_`, `topstack_flat_` or `topstack_pad` are the verifier's")
    edits = []
    for d in types.values():
        if d.semantic_parent.kind != K.TRANSLATION_UNIT or d.location.file.name != str(path): raise Refused(d, "a struct with an array, in a buffer, has to be one of this file, outside namespaces")
        o = d.extent.end.offset - 1
        for f in kids(d):
            if f.kind != K.FIELD_DECL or f.is_bitfield() or f.is_mutable_field(): raise Refused(f, f"`{d.spelling}` has an array and lies in a buffer: then it may only have fields, numbers and arrays of numbers")
            t = canon(f.type)
            if t.kind != TK.CONSTANTARRAY:
                if t.kind not in ZERO: raise Refused(f, f"`{d.spelling}` has an array and lies in a buffer: its other fields have to be numbers")
                continue
            e = canon(t.element_type)
            if e.kind not in ZERO or e.is_const_qualified() or f.type.is_const_qualified(): raise Refused(f, "only arrays of numbers, with one dimension")
            if not 1 <= t.element_count <= MOST: raise Refused(f, f"an array of more than {MOST} elements")
            if not re.fullmatch(r"[\w:]+(?:\s+[\w:]+)*\s+\w+\s*\[[^\[\]]*\]\s*(?:=\s*)?\{\s*0?\s*\}", text(f)): raise Refused(f, f"write `{e.spelling} {f.spelling}[{t.element_count}] = {{}};`, a declaration of its own that starts at zero")
            m = re.compile(rb"\s*;").match(src, f.extent.end.offset)
            edits.append((f.extent.start.offset, m.end(), ""))
        edits.append((o, o, " int topstack_pad = 0; "))
    if any(c.kind == K.MACRO_DEFINITION for c in top): raise Refused(top[0], "no macros in a file with arrays in a buffer's structs")
    fields = {h: [(f.spelling, canon(canon(f.type).element_type).spelling, canon(f.type).element_count, ZERO[canon(canon(f.type).element_type).kind]) for f in arrays(d)] for h, d in types.items()}
    flat = lambda v, f: f"topstack_flat_{v}_{f}"
    held, lens, n = {}, {}, 0
    # the variables
    for c, up in nodes:
        if c.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL, K.FUNCTION_DECL, K.CXX_METHOD, K.CONVERSION_FUNCTION):
            t = c.result_type if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONVERSION_FUNCTION) else c.type
            d = element(t)
            if d is None or d.hash not in types:
                if any(re.search(rf"(?<![\w:]){re.escape(x.spelling)}(?!\w)", canon(t).spelling) for x in types.values()): raise Refused(c, "a struct with an array, in a buffer, can only be used in place: `parts[i].n[k]`")
                continue
            if c.kind == K.VAR_DECL:
                if len(up) < 2 or up[-1].kind != K.DECL_STMT or len(kids(up[-1])) != 1 or c.type.kind == TK.LVALUEREFERENCE or c.storage_class == cl.StorageClass.STATIC: raise Refused(c, "a buffer of structs with an array has to be a local variable, declared on its own")
                m = re.compile(rb"\s*;").match(src, c.extent.end.offset)
                if not m or not re.fullmatch(rf"[^=(){{}}]*\b{c.spelling}", text(c)): raise Refused(c, "declare the buffer empty: `topstack::GrowBuf<T> parts;`")
                edits.append((m.end(), m.end(), "".join(f" topstack::GrowBuf<{T}> {flat(c.spelling, f)};" for f, T, _, _ in fields[d.hash])))
            elif c.kind == K.PARM_DECL:
                if canon(c.type).kind != TK.LVALUEREFERENCE or not c.spelling or canon(c.type).get_pointee().is_const_qualified(): raise Refused(c, "pass a buffer of structs with an array as `topstack::GrowBuf<T>& parts`")
                edits.append((c.extent.end.offset, c.extent.end.offset, "".join(f", topstack::GrowBuf<{T}>& {flat(c.spelling, f)}" for f, T, _, _ in fields[d.hash])))
            else: raise Refused(c, "a buffer of structs with an array has to be a local variable or a parameter")
            held[c.hash] = d
    def plain(c):
        """Reading c again gives the same and does nothing: names, fields, elements, sizes and arithmetic."""
        for x, _ in walk(c):
            if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR, K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.INTEGER_LITERAL, K.CHARACTER_LITERAL, K.CXX_STATIC_CAST_EXPR, K.TYPE_REF, K.NAMESPACE_REF): 
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.hash in held: return False
                continue
            if x.kind == K.BINARY_OPERATOR and re.search(r"(?<![=!<>])=(?!=)", text(x)) is None: continue
            if x.kind == K.CALL_EXPR and x.spelling in ("operator[]", "size") and x.referenced is not None and x.referenced.semantic_parent.spelling == "GrowBuf": continue
            return False
        return canon(c.type).kind in ZERO and canon(c.type).kind not in (TK.FLOAT, TK.DOUBLE, TK.BOOL)
    # every use
    for c, up in nodes:
        if c.kind != K.DECL_REF_EXPR or c.referenced is None or c.referenced.hash not in held: continue
        d, v = held[c.referenced.hash], c.spelling
        if text(c) != v: raise Refused(c, f"`{v}` is used inside a macro: write it out")
        ps = [p for p in reversed(up) if p.kind not in (K.UNEXPOSED_EXPR, K.PAREN_EXPR)]
        p = ps[0] if ps else None
        why = f"`{v}` holds structs with an array: use it as `{v}[i].field[k]`, `{v}.size()` and `if (!{v}.push({d.spelling}{{}})) return;`"
        if p is None: raise Refused(c, why)
        if p.kind == K.MEMBER_REF_EXPR and p.spelling == "size" and ps[1].kind == K.CALL_EXPR: continue
        if p.kind == K.MEMBER_REF_EXPR and p.spelling == "push" and ps[1].kind == K.CALL_EXPR:
            call, neg, st = ps[1], ps[2], ps[3] if len(ps) > 3 else None
            a = list(call.get_arguments())
            if neg.kind != K.UNARY_OPERATOR or not text(neg).startswith("!") or st is None or st.kind != K.IF_STMT or len(kids(st)) != 2 or len(a) != 1 or re.sub(r"\s", "", text(a[0])) != d.spelling + "{}": raise Refused(c, why)
            then = kids(st)[1]; t = text(then).strip().rstrip(";").strip()
            if then.kind == K.COMPOUND_STMT: t = t.strip("{} \n\t").rstrip(";").strip()
            if not re.fullmatch(r"return(?:\s+[\w.:()-]+)?|std::abort\(\)", t): raise Refused(st, f"when `{v}.push` fails, `return` or `std::abort()`")
            e = st.extent.end.offset; m = re.compile(rb"\s*;").match(src, e)
            if src[e - 1:e] not in (b"}", b";"): e = m.end()
            out = ""
            for f, _, N, z in fields[d.hash]:
                n += 1; k = f"topstack_len_k{n}"
                out += f" for (int {k} = 0; {k} < {N}; ++{k}) {{ if (!{flat(v, f)}.push({z})) {t}; }}"
            if len(up) < 1 or not any(q.kind == K.COMPOUND_STMT and any(s.hash == st.hash for s in kids(q)) for q in up): raise Refused(st, "write this `if` as a statement of its own, in braces")
            edits.append((e, e, out)); continue
        if p.kind == K.CALL_EXPR and p.spelling == "operator[]" and list(p.get_arguments())[0].extent == c.extent:
            m = ps[1] if len(ps) > 1 else None
            if m is None or m.kind != K.MEMBER_REF_EXPR or m.referenced is None or m.referenced.kind != K.FIELD_DECL: raise Refused(c, why)
            F = next((x for x in fields[d.hash] if x[0] == m.spelling), None)
            if F is None: continue                                                               # a number beside the array
            s = ps[2] if len(ps) > 2 else None
            if s is None or s.kind != K.ARRAY_SUBSCRIPT_EXPR or kids(s)[0].extent != m.extent: raise Refused(c, why)
            q = ps[3] if len(ps) > 3 else None
            if q is not None and (q.kind == K.UNARY_OPERATOR and text(q).startswith("&") or q.kind == K.VAR_DECL and canon(q.type).kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE)
                                  or q.kind == K.CALL_EXPR and any(canon(z.type).kind == TK.LVALUEREFERENCE for z in (q.referenced.get_arguments() if q.referenced is not None else ()))): raise Refused(s, f"no pointer or reference to a place of the array: read or write `{text(s)}` itself")
            i, k = list(p.get_arguments())[1], kids(s)[1]
            if not plain(i) or not plain(k): raise Refused(s, "work the indexes out into variables first")
            fn = next(q for q in up if q.kind in (K.FUNCTION_DECL, K.CXX_METHOD)); N = F[2]; lens.setdefault(fn.hash, (fn, set()))[1].add(N)
            I, X = text(i), text(k)
            edits.append((s.extent.start.offset, s.extent.end.offset, f"{flat(v, F[0])}[static_cast<std::size_t>({I}) * {N} + static_cast<std::size_t>({X}) + 0 * static_cast<std::size_t>(topstack_len_{N}[{X}] + {v}[{I}].topstack_pad)]")); continue
        if p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.FUNCTION_DECL and p.referenced.location.file is not None and p.referenced.location.file.name == str(path) and any(a.extent == c.extent for a in p.get_arguments()):
            edits.append((c.extent.end.offset, c.extent.end.offset, "".join(f", {flat(v, f)}" for f, *_ in fields[d.hash]))); continue
        raise Refused(c, why)
    # no other way to an element or its type
    for c, up in nodes:
        if c.kind in (K.TYPE_REF,) and c.referenced is not None and c.referenced.hash in types:
            if not any(p.kind in (K.VAR_DECL, K.PARM_DECL) and p.hash in held for p in up) and not any(p.kind == K.CALL_EXPR and p.spelling == "push" for p in up): raise Refused(c, f"`{c.referenced.spelling}` has an array and lies in a buffer: it can only be named in `topstack::GrowBuf<{c.referenced.spelling}>` and in `push({c.referenced.spelling}{{}})`")
    for fn, Ns in lens.values():
        b = next(k for k in kids(fn) if k.kind == K.COMPOUND_STMT).extent.start.offset + 1
        edits.append((b, b, "".join(f" int topstack_len_{N}[{N}] = {{}};" for N in sorted(Ns))))
    edits.sort(key=lambda e: (e[0], e[1]))
    for a, b in zip(edits, edits[1:]):
        if a[1] > b[0]: raise Refused(top[0], "work the indexes out into variables first")
    out = src
    for a, b, t in reversed(edits): out = out[:a] + t.encode() + b"\n" * src[a:b].count(b"\n") + out[b:]
    return out.decode(errors="replace")

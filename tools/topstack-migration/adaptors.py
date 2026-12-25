"""V78: std::stack, std::queue and std::deque of numbers, structs or strings (those of pointers: ptr_bufs) become vectors.

    std::stack<T> s;   s.push(x) s.top() s.pop()          std::vector<T> s;   s.push_back(x) s.back() s.pop_back()
    std::queue<T> q;   q.push(x)                          std::vector<T> q; unsigned q_head = 0;   q.push_back(x)
        q.front()                                             q[q_head]
        q.pop();                                              q_head++; if (q_head >= n) { q.clear(); q_head = 0; }
        q.empty()  q.size()                                   (q_head >= n)  (n - q_head)          n is static_cast<unsigned>(q.size())

A queue is taken where it is a local or a field and its methods are all that is used of it; a deque where nothing is pushed or
inserted in front. A drained queue starts over, so its vector grows only with what is waiting."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _semi_end, _indent_at, _mine
from array_rewrites import Unit, refused

TK = cl.TypeKind
STACK = {"push": "push_back", "emplace": "emplace_back", "top": "back", "pop": "pop_back", "size": "size", "empty": "empty"}
QUEUE = ("push", "emplace", "push_back", "emplace_back", "front", "back", "pop", "pop_front", "pop_back", "empty", "size", "clear", "at")


def _of(t):
    """('stack' | 'queue' | 'deque', element type) of a type or a reference to it."""
    t = t.get_canonical()
    if t.kind == TK.LVALUEREFERENCE: t = t.get_pointee().get_canonical()
    d = t.get_declaration()
    if d is None or d.spelling not in ("stack", "queue", "deque") or t.get_num_template_arguments() < 1 or not t.spelling.replace("const ", "").startswith("std::"): return None
    e = t.get_template_argument_type(0)
    return None if e.get_canonical().kind == TK.POINTER else (d.spelling, e)


def _blank(t): return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', lambda m: re.sub(r"[^\n]", " ", m[0]), t, flags=re.S)


def adaptors(path, flags):
    src = path.read_bytes()
    if not re.search(rb"\b(?:stack|queue|deque)\s*<", src): return 0
    return _stacks(path, flags) + _queues(path, flags)


def _types(src, name):
    """Where `std::name<T>` is written: (from, to, T)."""
    t = _blank(src.decode("latin-1")); out = []
    for m in re.finditer(rf"(?<![\w:])(?:std\s*::\s*)?{name}\s*<", t):
        d, e = 1, m.end()
        while d and e < len(t): d += {"<": 1, ">": -1}.get(t[e], 0); e += 1
        T = src[m.end():e - 1].decode()
        if "*" not in T: out.append((m.start(), e, T.strip()))
    return out


def _stacks(path, flags):
    u = Unit(path, flags)
    if u.errs: return 0
    edits, n = [], 0
    for x, p in _walk(u.tu.cursor):
        if x.kind != K.MEMBER_REF_EXPR or not _mine(x, path) or not _kids(x): continue
        o = _of(_kids(x)[0].type)
        if o is None or o[0] != "stack": continue
        if x.spelling not in STACK: return 0
        e = x.extent.end.offset; edits.append((e - len(x.spelling), e, STACK[x.spelling]))
    for a, b, T in _types(u.src, "stack"):
        if "," in re.sub(r"<[^<>]*>", "", T): return 0
        edits.append((a, b, f"std::vector<{T}>")); n += 1
    if not n: return 0
    if b"#include <vector>" not in u.src: edits.append((0, 0, "#include <vector>\n"))
    _apply(path, u.src, sorted(set(edits)))
    if refused(path, u.src, flags, "adaptors"): return 0
    return n


def _queues(path, flags):
    n = 0; skip = set()
    while n < 60:
        u = Unit(path, flags)
        if u.errs: return n
        hit = None
        for v, par in _walk(u.tu.cursor):
            if v.kind not in (K.VAR_DECL, K.FIELD_DECL) or not _mine(v, path) or (v.spelling, v.extent.start.line) in skip or v.type.kind == TK.LVALUEREFERENCE: continue
            o = _of(v.type)
            if o is None or o[0] == "stack": continue
            e = _queue(u, v, par, o)
            if e: hit = v, e; break
            skip.add((v.spelling, v.extent.start.line))
        if hit is None: return n
        _apply(path, u.src, sorted(set(hit[1])))
        if refused(path, u.src, flags, "adaptors"): skip.add((hit[0].spelling, hit[0].extent.start.line)); continue
        n += 1
    return n


def _queue(u, v, par, o):
    if v.kind == K.VAR_DECL and (par is None or par.kind != K.DECL_STMT or len(_kids(par)) != 1 or u.fn(v) is None): return None
    ty = [t for t in _types(u.src, o[0]) if v.extent.start.offset <= t[0] and t[1] <= v.location.offset]
    if len(ty) != 1 or v.storage_class == cl.StorageClass.STATIC: return None
    h = f"{v.spelling}_head"
    if re.search(rb"\b" + h.encode() + rb"\b", u.src): return None
    decl = par if v.kind == K.VAR_DECL else v; end = _semi_end(u.src, decl.extent.end.offset)
    tail = u.src[v.location.offset + len(v.spelling):end].decode(errors="replace").strip()
    if tail not in (";", "{};"): return None
    edits = [(ty[0][0], ty[0][1], f"std::vector<{ty[0][2]}>"), (end, end, f" unsigned {h} = 0;")]
    uses = [x for x, _ in _walk(u.tu.cursor) if x.kind in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) and x.referenced is not None and x.referenced.hash == v.hash]
    for x in uses:
        q = u.text(x); hd = re.sub(rf"\b{re.escape(v.spelling)}$", h, q); m = u.up(x)
        if x.kind == K.MEMBER_REF_EXPR and not re.fullmatch(r"(?:\w+\s*(?:->|\.)\s*)*\w+", q): return None
        N = f"static_cast<unsigned>({q}.size())"
        if m is not None and m.kind == K.CALL_EXPR and m.spelling == "operator[]" and o[0] == "deque":
            i = list(m.get_arguments())[1]; edits.append((i.extent.start.offset, i.extent.start.offset, f"{hd} + ")); continue
        c = u.up(m) if m is not None and m.kind == K.MEMBER_REF_EXPR else None
        if c is None or c.kind != K.CALL_EXPR or m.spelling not in QUEUE: return None
        w, a, b = m.spelling, c.extent.start.offset, c.extent.end.offset; args = [u.text(z) for z in c.get_arguments()]
        name = lambda s: edits.append((m.extent.end.offset - len(w), m.extent.end.offset, s))
        if w in ("push", "emplace"): name(w + "_back")
        elif w in ("push_back", "emplace_back", "back"): pass
        elif w == "front": edits.append((a, b, f"{q}[{hd}]"))
        elif w == "at": edits.append((a, b, f"{q}[{hd} + {args[0]}]"))
        elif w == "empty": edits.append((a, b, f"({hd} >= {N})"))
        elif w == "size": edits.append((a, b, f"({N} - {hd})"))
        elif w in ("pop", "pop_front"):
            if not u.is_stmt(c): return None
            ind = _indent_at(u.src, a)
            edits.append((a, _semi_end(u.src, b), f"{hd}++;\n{ind}if ({hd} >= {N}) {{ {q}.clear(); {hd} = 0; }}"))
        elif w == "clear":
            if not u.is_stmt(c): return None
            edits.append((a, _semi_end(u.src, b), f"{q}.clear(); {hd} = 0;"))
        elif w == "pop_back":
            if not u.is_stmt(c): return None
            ind = _indent_at(u.src, a); edits.append((a, _semi_end(u.src, b), f"{q}.pop_back();\n{ind}if ({hd} >= {N}) {{ {q}.clear(); {hd} = 0; }}"))
    if v.kind == K.FIELD_DECL:                                 # an object that is copied or built from a list takes its head along by itself
        s = v.semantic_parent
        if s is None or any(k.kind in (K.CXX_BASE_SPECIFIER,) for k in _kids(s)): return None
    if b"#include <vector>" not in u.src: edits.append((0, 0, "#include <vector>\n"))
    return edits

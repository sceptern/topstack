"""V78: nodes held by std::unique_ptr or std::shared_ptr become plain nodes, which the Scope owns.

    std::unique_ptr<N> l;                 N* l = nullptr;
    std::make_unique<N>(k)                new N(k)
    a = std::move(b);                     { N* t = b; b = nullptr; a = t; }        in the order unique_ptr does it
    p.get()  p.reset()  p.reset(q)        p   p = nullptr   p = q
    const std::unique_ptr<N>& p           N* p             (a parameter; a `&` that is not const stays one: N*& p)

A node then lives until the Scope ends and not until its last owner lets go. So N (and, V102, any class derived from it) may have no destructor of its own that does something, and nothing may ask who owns it:
use_count, weak_ptr, release, custom deleters and enable_shared_from_this keep everything as it is."""
import re
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _strip, _apply, _indent_at, _mine
from array_rewrites import Unit, fresh, refused

TK = cl.TypeKind
PTR = r"(?:std\s*::\s*)?(?:unique_ptr|shared_ptr)\s*<\s*(?:struct\s+)?([\w:]+)\s*>"
MADE = r"(?:std\s*::\s*)?make_(?:unique|shared)\s*<\s*(?:struct\s+)?([\w:]+)\s*>\s*\("


def _sp(t):
    """N of a unique_ptr<N> or shared_ptr<N>, or of a reference to one."""
    t = t.get_canonical()
    if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): t = t.get_pointee().get_canonical()
    d = t.get_declaration()
    if d is None or d.spelling not in ("unique_ptr", "shared_ptr") or t.get_num_template_arguments() < 1: return None
    e = t.get_template_argument_type(0).get_canonical()
    return e if e.kind == TK.RECORD else None


def _peel(e):
    e = _strip(e)
    while True:
        k = _kids(e)
        if e.kind == K.UNEXPOSED_EXPR and k: e = _strip(k[0]); continue
        if e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(k) == 1: e = _strip(k[0]); continue
        return e


def _quiet_family(u, path, flags):
    """V102: every class of the file that has a base or is one is written there, and none has anything to do at its end."""
    for c, _ in _walk(u.tu.cursor):
        if c.kind not in (K.STRUCT_DECL, K.CLASS_DECL) or not c.is_definition() or not _mine(c, path): continue
        bases = [k for k in _kids(c) if k.kind == K.CXX_BASE_SPECIFIER]
        if any(not _mine(b.type.get_canonical().get_declaration(), path) for b in bases): return False
        if (bases or any(k.kind == K.CXX_METHOD and k.is_virtual_method() for k in _kids(c))) and any(k.kind == K.DESTRUCTOR and not re.search(r"=\s*default\s*$|\{\s*\}\s*$", u.text(k)) for k in _kids(c)): return False
    return True


def smart_nodes(path, flags):
    src0 = path.read_bytes()
    code = re.sub(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', b"", src0, flags=re.S)
    if not re.search(rb"\b(?:unique_ptr|shared_ptr)\s*<", code) or re.search(rb"\b(?:weak_ptr|use_count|release|enable_shared_from_this|dynamic_pointer_cast|static_pointer_cast|owner_before|unique_lock)\b", code): return 0
    u = Unit(path, flags)
    if u.errs or u.templates and any(re.search(r"unique_ptr|shared_ptr", u.text(t)) for t in u.templates): return 0
    names = {m.group(1).decode() for m in re.finditer(PTR.encode(), code)}
    total = len(re.findall(rb"\b(?:unique_ptr|shared_ptr)\s*<", code))
    if total != len(re.findall(PTR.encode(), code)): return 0                       # arrays, deleters, const N
    for c, _ in _walk(u.tu.cursor):                                                  # N: a struct of the file with nothing to do at its end
        if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and _mine(c, path) and c.spelling in {n.split("::")[-1] for n in names}:
            if any(k.kind == K.DESTRUCTOR and not re.search(r"=\s*default|\{\s*\}", u.text(k)) for k in _kids(c)): return 0
            if any(k.kind == K.CXX_BASE_SPECIFIER or k.kind == K.CXX_METHOD and k.is_virtual_method() for k in _kids(c)) and not _quiet_family(u, path, flags): return 0
            names.discard(c.spelling)
    if any("::" not in n and n for n in names): return 0
    # 1. moves, each a statement's own
    done = 0
    while done < 300:
        u = Unit(path, flags)
        if u.errs: path.write_bytes(src0); return 0
        edit = None
        for c, _ in _walk(u.tu.cursor):
            if c.kind != K.CALL_EXPR or c.spelling != "move" or not _mine(c, path) or len(list(c.get_arguments())) != 1: continue
            a = _strip(list(c.get_arguments())[0]); N = _sp(a.type)
            if N is None: continue
            st = u.stmt(c); t = u.text(a)
            if st is None or u.maybe(c, st) or not re.fullmatch(r"[\w\s.>*()\[\]+-]+", t): path.write_bytes(src0); return 0
            if st.kind == K.RETURN_STMT and _peel(_kids(st)[0]).hash == c.hash: edit = [(c.extent.start.offset, c.extent.end.offset, t)]; break
            v, ind = fresh(u.src, "o"), _indent_at(u.src, st.extent.start.offset); S = N.get_declaration().spelling
            edit = [(st.extent.start.offset, st.extent.start.offset, f"{S}* {v} = TSGET({t}); TSNUL({t});\n{ind}"), (c.extent.start.offset, c.extent.end.offset, f"TSRAW({v}, {t})")]; break
        if edit is None: break
        if done == 0: edit.append((0, 0, MARK))
        _apply(path, u.src, edit); done += 1
        if Unit(path, flags).errs: path.write_bytes(src0); return 0
    # 2. the rest is spelling
    t = path.read_text(errors="surrogateescape").replace(MARK, "")
    t = re.sub(r"TSGET\(((?:[^()]|\([^()]*\))*)\)", r"\1", t); t = re.sub(r"TSNUL\(((?:[^()]|\([^()]*\))*)\)", r"\1 = nullptr", t); t = re.sub(r"TSRAW\((\w+), (?:[^()]|\([^()]*\))*\)", r"\1", t)
    u = None
    holders = _holders(src0, path, flags)
    if holders is None: path.write_bytes(src0); return 0
    parts = re.split(r'(//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*")', t, flags=re.S)
    for i in range(0, len(parts), 2):
        s = parts[i]
        s = re.sub(rf"\bconst\s+{PTR}\s*&", r"\1*", s); s = re.sub(rf"{PTR}\s*&&", r"\1*", s)
        s = re.sub(r"\bconst\s+auto\s*&(?=\s*\w+\s*:)", "const auto&", s)
        s = re.sub(MADE, r"new \1(", s)
        s = re.sub(rf"(?<=[(,=\s]){PTR}\s*\(\s*(new\b[^;]*?\))\s*\)", r"\2", s); s = re.sub(rf"(?<=[(,=\s]){PTR}\s*(?:\(\s*\)|\{{\s*\}}|\(\s*nullptr\s*\))", "nullptr", s)
        s = re.sub(rf"{PTR}(\s*)(\w+)\s*\(\s*(new\b[^;]*)\)\s*;", r"\1*\2\3 = \4;", s)
        s = re.sub(rf"({PTR}\s+\w+)\s*;", r"\1 = nullptr;", s); s = re.sub(rf"({PTR}\s+\w+)\s*\{{\s*\}}\s*;", r"\1 = nullptr;", s)
        m = re.search(rf"{PTR}\s+\w+(?:\s*,\s*\w+)+\s*;", s)
        while m:
            vs = [x.strip() for x in re.sub(PTR, "", m[0], count=1).strip(" ;\n").split(",")]
            s = s[:m.start()] + " ".join(f"{m[1]}* {v} = nullptr;" for v in vs) + s[m.end():]; m = re.search(rf"{PTR}\s+\w+(?:\s*,\s*\w+)+\s*;", s)
        # an array of them starts as all null
        s = re.sub(rf"({PTR}\s+\w+\s*(?:\[[^\]]*\]\s*)+);", r"\1 = {};", s)
        s = re.sub(rf"((?:std::)?array\s*<\s*{PTR}\s*,[^;{{}}]*>\s*\w+)\s*;", r"\1{};", s)
        s = re.sub(rf"(new\s+{PTR}\s*\[[^\]]*\])(?!\s*[({{])", r"\1()", s)
        s = re.sub(PTR, r"\1*", s)
        for h in sorted(holders, key=len, reverse=True):
            w = rf"((?:[A-Za-z_]\w*\s*(?:->|\.)\s*)*(?<![\w]){h}(?:\[[^\[\]]*\])?)"
            s = re.sub(rf"{w}\s*\.\s*get\s*\(\s*\)", r"\1", s); s = re.sub(rf"{w}\s*\.\s*reset\s*\(\s*(?:nullptr)?\s*\)", r"\1 = nullptr", s)
            s = re.sub(rf"{w}\s*\.\s*reset\s*\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)", r"\1 = \2", s)
        parts[i] = s
    path.write_text("".join(parts), errors="surrogateescape")
    if refused(path, src0, flags, "smart_nodes"): return 0
    left = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', "", path.read_text(errors="replace"), flags=re.S)
    if re.search(r"\b(?:unique_ptr|shared_ptr|make_unique|make_shared)\b", left): path.write_bytes(src0); return 0
    return total


MARK = "#include <memory>\ntemplate <class P> auto TSGET(P& p) { return p.get(); }\ntemplate <class P> void TSNUL(P& p) { (void)p.get(); }\ntemplate <class T, class P> P TSRAW(T*, P&) { return P(); }\n"


def _holders(src, path, flags):
    """The names of the variables, fields and parameters that hold one."""
    now = path.read_bytes(); path.write_bytes(src); u = Unit(path, flags); path.write_bytes(now)
    if u.errs: return None
    out = {c.spelling for c, _ in _walk(u.tu.cursor) if c.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(c, path) and (_sp(c.type) is not None or re.search(r"(?:unique|shared)_ptr", c.type.get_canonical().spelling))}
    return {x for x in out if x}

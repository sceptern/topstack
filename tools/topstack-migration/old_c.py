"""V73: a C program, brought to C++ before anything else runs.

Only for a file that does not parse as C++ and holds nothing that is C++ already. What changes is spelling,
never what the program computes, and the result is used only if it then parses without errors:

  * the parts of `#ifdef X` that are off for this build go (X a macro of the program's own)
  * `f(a, b) int a; char* b; { ... }` gets its parameter types in the brackets, a missing return type is int
  * a name that C++ keeps for itself (`new`, `class`, `this`, ...) gets a `_`
  * the program's own declarations of library functions go; its own function with a library function's name
    gets another one
  * `f();` as a declaration says which parameters; a function called before it is declared is declared
  * a void* that C converts by itself gets the cast; a variable declared twice is declared once
  * sqrt(x) and abs(x) of a float compute what they do in C: in double, and in int
"""
import public_names
import re
import subprocess
import tempfile
from pathlib import Path
import clang.cindex as cl

K, TK = cl.CursorKind, cl.TypeKind
C23 = set("bool true false nullptr constexpr thread_local alignas alignof static_assert".split())
WORDS = ("and and_eq bitand bitor bool catch class compl const_cast constexpr decltype delete dynamic_cast explicit export false friend mutable "
         "namespace new noexcept not not_eq nullptr operator or or_eq private protected public reinterpret_cast requires static_assert "
         "static_cast template this throw true try typeid typename using virtual xor xor_eq concept consteval constinit co_await co_return "
         "co_yield thread_local char8_t char16_t char32_t wchar_t alignas alignof").split()
LIB = {"stdlib.h": "malloc calloc realloc free atoi atol atof abs labs exit abort rand srand random srandom drand48 srand48 lrand48 qsort bsearch getenv strtol strtod system",
       "stdio.h": "printf fprintf sprintf scanf fscanf sscanf fopen fclose fgets gets puts putchar getchar fputs fread fwrite fflush feof perror getc putc fputc fgetc",
       "string.h": "strlen strcmp strncmp strcpy strncpy strcat strncat strchr strrchr strstr memcpy memset memmove memcmp strdup strtok bcopy bzero",
       "math.h": "sqrt pow exp log log10 sin cos tan asin acos atan atan2 sinh cosh tanh fabs floor ceil fmod",
       "time.h": "time clock ctime", "unistd.h": "getopt close read write sleep", "fcntl.h": "open"}
LIBOF = {f: h for h, fs in LIB.items() for f in fs.split()}
MATH = set(LIB["math.h"].split())
KEYS = set("if while for switch return sizeof do else case goto defined".split())


def _blank(t):
    """t with comments and strings blanked, every offset kept."""
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'', lambda m: re.sub(r"[^\n]", " " if m[0][0] == "/" else "_", m[0]), t, flags=re.S)


def _code(t):
    """_blank, with directives (and their continued lines) blanked too."""
    return re.sub(r"^[ \t]*#(?:[^\n]*\\\n)*[^\n]*", lambda m: re.sub(r"[^\n]", " ", m[0]), _blank(t), flags=re.M)


def _depths(b):
    d, out = 0, []
    for ch in b:
        if ch == "}": d -= 1
        out.append(d)
        if ch == "{": d += 1
    return out


def _put(t, edits):
    for a, b, s in sorted(set(edits), reverse=True): t = t[:a] + s + t[b:]
    return t


# ---------------------------------------------------------------- directives
def settle_ifs(t, flags):
    """Drops the parts of #if blocks that this build leaves out, where the condition speaks only of
    macros of the program's own. A block that decides about anything else stays."""
    lines = t.split("\n"); b = _blank(t).split("\n"); stack, blocks = [], []
    for i, l in enumerate(b):
        m = re.match(r"\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)", l)
        if not m: continue
        w, c = m.groups()
        if w in ("if", "ifdef", "ifndef"): stack.append([(i, c)])
        elif not stack: return t
        else:
            stack[-1].append((i, c))
            if w == "endif": blocks.append(stack.pop())
    if stack or not blocks: return t
    marks = list(lines)
    for i in sorted({i for bl in blocks for i, _ in bl}, reverse=True): marks.insert(i + 1, f"TS_AT_{i}_")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d, "x.c"); p.write_text("\n".join(marks))
        r = subprocess.run(["clang-18", "-E", "-P", "-w", *[f for f in flags if f[:2] in ("-I", "-D", "-U")], str(p)], capture_output=True, text=True)
    if r.returncode: return t
    on = {int(x) for x in re.findall(r"TS_AT_(\d+)_", r.stdout)}; drop = set()
    for bl in blocks:
        cond = " ".join(c for _, c in bl[:-1]); names = [n for n in re.findall(r"[A-Za-z_]\w*", cond) if n != "defined"]
        if any(n.startswith("_") or n in ("linux", "unix", "WIN32", "NULL", "RAND_MAX") for n in names): continue
        if len(bl) == 2 and re.match(r"\s*#\s*define\s+" + (names[0] if names else "$") + r"\s*$", b[bl[0][0] + 1] if bl[0][0] + 1 < len(b) else ""): continue
        if bl[0][0] not in on and bl[-1][0] not in on: continue                       # inside a part that goes anyway
        for (i, _), (j, _) in zip(bl, bl[1:]): drop |= {i} if i in on else set(range(i, j))
        drop.add(bl[-1][0])
    return "\n".join(l for i, l in enumerate(lines) if i not in drop)


# ---------------------------------------------------------------- text
def _functions(t):
    """(start of the head, name start, name, '(' , ')', '{') of each function definition."""
    b = _code(t); dep = _depths(b); out = []
    for m in re.finditer(r"([A-Za-z_]\w*)\s*\(", b):
        if dep[m.start()] or m[1] in KEYS: continue
        e, n = m.end() - 1, 0
        for j in range(e, len(b)):
            n += (b[j] == "(") - (b[j] == ")")
            if not n: break
        k = b.find("{", j); tail = b[j + 1:k] if k > 0 else ";x"
        if k < 0 or dep[k]: continue
        if tail.strip() and not (tail.strip().endswith(";") and re.fullmatch(r"[\w\s*,;\[\]]*", tail) and re.match(r"\s*[A-Za-z_]", tail)
                                 and re.fullmatch(r"[\w\s,]*", b[e + 1:j]) and b[e + 1:j].strip() and "typedef" not in tail and "extern" not in tail): continue
        names = {x.strip() for x in b[e + 1:j].split(",")}
        if tail.strip():
            got = {re.sub(r"[\s*]|\[[^\]]*\]", " ", y).split()[-1] for s in tail.split(";") if s.strip() for y in s.split(",")}
            if not got <= names: continue
        s = max(b.rfind(";", 0, m.start()), b.rfind("}", 0, m.start())) + 1
        out.append((s + len(b[s:m.start()]) - len(b[s:m.start()].lstrip()), m.start(), m[1], e, j, k))
    return out


TYPES = "void int char short long float double unsigned signed bool".split()


def _close(b, k):
    n = 0
    for j in range(k, len(b)):
        n += (b[j] == "{") - (b[j] == "}")
        if not n: return j
    return len(b)


def _params(t, f):
    s, a, n, e, j, k = f; b = _code(t); tail = b[j + 1:k].strip()
    if not tail:
        ps = " ".join(b[e + 1:j].split()); one = ps.split(",") if ps else []; end = _close(b, k)
        # `f(seed) { ... seed ... }`: C's default type
        if one and all(re.fullmatch(r"\s*[a-z_]\w*\s*", x) and x.strip() not in TYPES and re.search(rf"\b{x.strip()}\b(?!\s*[*\w])", b[k:end])
                       and not re.search(rf"\btypedef\b[^;]*\b{x.strip()}\s*;", b) for x in one): return ", ".join("int " + x.strip() for x in one)
        return ps
    ty = {}
    for d in tail.split(";"):
        if not d.strip(): continue
        parts = d.split(","); m = re.match(r"\s*((?:const\s+|unsigned\s+|signed\s+|long\s+|short\s+|register\s+)*(?:struct\s+|enum\s+|union\s+)?\w+(?=\s*[\w*]))", parts[0])
        if not m: return None
        base = m[1]; parts[0] = parts[0][m.end():]
        for p in parts:
            x = re.search(r"(\w+)\s*((?:\[[^\]]*\]\s*)*)$", p.strip())
            if not x: return None
            ty[x[1]] = " ".join(base.split()) + " " + "".join(p.split())
    return ", ".join(ty.get(x.strip(), "int " + x.strip()) for x in b[e + 1:j].split(","))


def heads(t):
    ed = []
    for f in _functions(t):
        s, a, n, e, j, k = f; b = _code(t)
        if not b[s:a].strip(): ed.append((a, a, "int "))
        elif re.fullmatch(r"\s*(static|extern)\s*", b[s:a]): ed.append((a, a, "int "))
        p = _params(t, f)
        if p is None: return t
        if b[j + 1:k].strip(): ed.append((e, k, f"({p})\n"))
        elif p != " ".join(b[e + 1:j].split()): ed.append((e, j + 1, f"({p})"))
    return _put(t, ed)


def renames(t):
    c = _code(t); have = set(re.findall(r"[A-Za-z_]\w*", _blank(t))); fs = {f[2] for f in _functions(t)}; m = {}
    for w in have:
        if w in WORDS:
            if re.search(rf"#\s*define\s+{w}\b", _blank(t)): continue
            # V77: C23 has these words too; only a program that gives one a meaning of its own keeps its own
            if w in C23 and not re.search(rf"\btypedef\b[^;]*\b{w}\s*;|\benum\b[^;{{]*\{{[^}}]*\b{w}\b", c): continue
            m[w] = w + "_"
        elif w in fs and w in LIBOF: m[w] = "own_" + w
        while w in m and m[w] in have: m[w] += "_"
    b = _blank(t)
    # `true` and `false` come from <stdbool.h>, and mean the same in C++
    if "stdbool.h" in t:
        for w in ("true", "false", "bool"): m.pop(w, None)
    return _put(t, [(x.start(), x.end(), m[x[0]]) for x in re.finditer(r"[A-Za-z_]\w*", b) if x[0] in m]) if m else t


def declarations(t):
    """The program's own declarations of library functions go; `f();` gets f's parameters."""
    b = _code(t); dep = _depths(b); fs = {f[2]: f for f in _functions(t)}; ed, need = [], set()
    for m in re.finditer(r"(?<=[;{}\n])[ \t]*((?:extern\s+|static\s+)?(?:const\s+|unsigned\s+|long\s+|struct\s+)*\w+[\s*]+)([A-Za-z_]\w*)\s*\(([^();{}]*)\)\s*(;|,)", b):
        pre = b[:m.start()].rstrip()
        if pre and pre[-1] not in ";{}" or m[1].split()[0] in ("return", "else", "goto", "case", "typedef") or m[4] == ",": continue
        if m[2] in LIBOF and m[2] not in fs: ed.append((m.start(), m.end(), "")); need.add(LIBOF[m[2]])
        elif m[2] in fs and not dep[m.start(2)]:
            p = _params(t, fs[m[2]])
            if p is None: continue
            f = fs[m[2]]; ed.append((m.start(1), m.end(), " ".join(b[f[0]:f[1]].split()) + f" {m[2]}({p});"))
    ed += [(m.end(1), m.end(1), " int") for m in re.finditer(r"(?<=[;}\n])[ \t]*((?:extern|static))\s+[A-Za-z_]\w*\s*(?:,\s*\w+\s*)*;", b) if not dep[m.start(1)]]     # `extern n;`
    t = _put(t, ed)
    return "".join(f"#include <{h}>\n" for h in sorted(need) if not re.search(rf"#\s*include\s*<{re.escape(h)}>", t)) + t


def protos(t, names):
    """Declares these functions of the program before the first definition of any."""
    fs = _functions(t); out = []
    if not fs: return t
    b = _code(t)
    for f in fs:
        if f[2] in names:
            p = _params(t, f)
            if p is not None: out.append(" ".join(b[f[0]:f[1]].split()) + f" {f[2]}({p});")
    at = t.rfind("\n", 0, fs[0][0]) + 1
    return t[:at] + "\n".join(out) + "\n\n" + t[at:] if out else t


# ---------------------------------------------------------------- what the compiler points at
def _parse(p, flags):
    from topstack_heap_convert import system_includes
    return cl.Index.create().parse(str(p), args=[*flags, *system_includes(), "-ferror-limit=0"])


def _wrap(t, r, ty):
    a, b = r.start.offset, r.end.offset; x = t[a:b].decode(errors="replace")
    return [(a, a, f"({ty})" if re.fullmatch(r"[\w\s*()\[\],.>+/-]*", x) and not re.search(r"[+/<>-](?!>)", re.sub(r"\([^()]*\)|->", "", x)) else f"({ty})("), (b, b, "" if re.fullmatch(r"[\w\s*()\[\],.>+/-]*", x) and not re.search(r"[+/<>-](?!>)", re.sub(r"\([^()]*\)|->", "", x)) else ")")]


def repair(p, flags):
    """One round over the compiler's errors; how many it could answer."""
    raw = p.read_bytes(); tu = _parse(p, flags); ed, undeclared, inc = [], set(), set()
    enums = {c.spelling for c in tu.cursor.get_children() if c.kind == K.ENUM_DECL or c.kind == K.TYPEDEF_DECL and c.type.get_canonical().kind == TK.ENUM} - {""}
    for d in tu.diagnostics:
        if d.severity < 3 or d.location.file is None: continue
        own = Path(d.location.file.name) == p; o, s = d.location.offset, d.spelling
        if not own:                                       # <stdlib.h> against the program's own declaration
            for n in d.children:
                if n.location.file and Path(n.location.file.name) == p and "previous declaration" in n.spelling:
                    a = max(raw.rfind(c, 0, n.location.offset) for c in (b";", b"}", b"\n")) + 1; e = raw.find(b";", n.location.offset) + 1
                    if raw[a:e].count(b"{") == 0: ed.append((a, e, ""))
            continue
        m = re.search(r"(?:assigning to|cannot initialize (?:a variable|a parameter|return object|a member subobject) of type|cannot initialize an array element of type) '([^']+)'(?: \(aka '[^']+'\))? (?:from incompatible type|with an? [lr]value of type) '([^']+)'(?: \(aka '([^']+)'\))?", s)
        rs = [r for r in d.ranges if r.start.file]
        if m and rs and "(" not in m[1] and ("*" in (m[3] or m[2]) or "*" in m[1] or m[1].replace("enum ", "") in enums):
            r = rs[-1]
            ed += _wrap(raw, r, ("(unsigned long)" if 0 else "") + m[1].replace("const ", "const "))
        elif (m := re.search(r"cast from pointer to smaller type '([^']+)'", s)):
            c = raw.find(b")", o) + 1; ed.append((c, c, "(unsigned long)"))
        elif (m := re.search(r"use of undeclared identifier '(\w+)'", s)):
            (inc.add(LIBOF[m[1]]) if m[1] in LIBOF else undeclared.add(m[1]))
        elif (m := re.search(r"call to '(\w+)' is ambiguous", s)):      # V75: a function with a name of the C++ library's
            if any(f.kind == K.FUNCTION_DECL and f.spelling == m[1] and f.location.file and Path(f.location.file.name) == p for f in tu.cursor.get_children()):
                for x in re.finditer(rb"(?<![\w.>\"])" + m[1].encode() + rb"(?=\s*\()", raw): ed.append((x.start(), x.end(), m[1] + "_"))
            elif m[1] in ("div", "abs"):                   # the library's: C had the int one only
                a = raw.index(b"(", o) + 1; k, dd = a, 1; cut = [a]
                while dd and k < len(raw):
                    ch = raw[k:k + 1]; dd += {b"(": 1, b")": -1}.get(ch, 0)
                    if ch == b"," and dd == 1: cut.append(k + 1)
                    k += 1
                for i, c0 in enumerate(cut): c1 = cut[i + 1] - 1 if i + 1 < len(cut) else k - 1; ed += [(c0, c0, "(int)("), (c1, c1, ")")]
        elif "initializer-string for char array is too long" in s:      # V77: char a[4] = "four": no room for the zero, which C allows
            m = re.match(rb'"(?:[^"\\\n]|\\.)*"(?:\s*"(?:[^"\\\n]|\\.)*")*', raw[o:])
            if m:
                q = "".join(z[1:-1] for z in re.findall(r'"(?:[^"\\\n]|\\.)*"', m[0].decode(errors="replace")))
                cs = re.findall(r"\\x[0-9a-fA-F]+|\\[0-7]{1,3}|\\.|[^\\]", q)
                if cs and all(ord(z[0]) < 128 for z in cs):
                    ed.append((o, o + len(m[0]), "{" + ", ".join("'\\''" if z == "'" else f"(char)'{z}'" if len(z) > 2 else f"'{z}'" for z in cs) + "}"))
        elif re.search(r"must use '(struct|union|enum)' tag to refer to type", s): ed.append((o, o, "struct "))
        elif "default initialization of an object of const type" in s:   # V77: C fills it with zeros
            e = re.match(rb"\w+\s*(?:\[[^\]]*\]\s*)*", raw[o:])
            if e: ed.append((o + len(e[0].rstrip()), o + len(e[0].rstrip()), " = {}"))
        elif "cannot be narrowed" in s:                       # V75: {i, 2.0} with an int i for a double
            for f in [f for z in [d, *d.children] for f in z.fixits]: ed.append((f.range.start.offset, f.range.end.offset, f.value))
        elif (m := re.search(r"redefinition of '(\w+)'", s)):
            a = max(raw.rfind(c, 0, o) for c in (b";", b"}", b"\n")) + 1; e = raw.find(b";", o)
            if re.fullmatch(rb"\s*(?:static\s+)?[\w\s*]+" + m[1].encode() + rb"\s*(\[[^\]]*\]\s*)*", raw[a:e]): ed.append((a, e + 1, "")) 
    for a, b, s in sorted({(a, b, s) for a, b, s in ed if s != "" or b > a}, key=lambda z: (z[0], z[1]), reverse=True): raw = raw[:a] + s.encode() + raw[b:]
    t = raw.decode(errors="replace")
    if undeclared: t = protos(t, undeclared)
    t = "".join(f"#include <{h}>\n" for h in sorted(inc)) + t
    p.write_text(t); return len(ed) + len(undeclared) + len(inc)


def c_math(p, flags):
    """<math.h> has a float sqrt and an abs of doubles in C++; the C program called neither."""
    raw = p.read_bytes(); tu = _parse(p, flags); ed = []
    for x in tu.cursor.walk_preorder():
        if x.kind != K.CALL_EXPR or x.location.file is None or Path(x.location.file.name) != p: continue
        a = list(x.get_arguments())
        if x.spelling in MATH and a and x.type.get_canonical().kind == TK.FLOAT:
            ed += [(a[0].extent.start.offset, a[0].extent.start.offset, "(double)("), (a[0].extent.end.offset, a[0].extent.end.offset, ")")]
        elif x.spelling == "abs" and a and x.type.get_canonical().kind in (TK.FLOAT, TK.DOUBLE, TK.LONG, TK.LONGLONG):
            ed += [(a[0].extent.start.offset, a[0].extent.start.offset, "(int)("), (a[0].extent.end.offset, a[0].extent.end.offset, ")")]
    for a, b, s in sorted(set(ed), key=lambda z: (z[0], z[2] == ")"), reverse=True): raw = raw[:a] + s.encode() + raw[b:]
    p.write_bytes(raw); return len(ed) // 2


def nodes(p, flags):
    """`(T*)malloc(sizeof(T))` is `new T()`, and `free(q)` of a T* is `delete q`. For a struct T that the
    program only ever allocates one at a time: free of an array of them is something else."""
    raw = p.read_bytes(); tu = _parse(p, flags)
    if any(d.severity >= 3 for d in tu.diagnostics): return 0
    b = _blank(raw.decode(errors="replace")); b = b if len(b) == len(raw) else raw.decode("latin-1")
    one, many, frees = {}, set(), []
    kids = lambda c: list(c.get_children())
    rec = lambda t: (lambda q: q.get_declaration() if q.kind == TK.RECORD else None)(t.get_canonical().get_pointee().get_canonical()) if t.get_canonical().kind == TK.POINTER else None
    seen = set()
    for x in tu.cursor.walk_preorder():
        if x.location.file is None or Path(x.location.file.name) != p: continue
        if x.kind in (K.CSTYLE_CAST_EXPR, K.CXX_STATIC_CAST_EXPR):
            c = next((y for y in kids(x) if y.kind in (K.CALL_EXPR, K.UNEXPOSED_EXPR, K.PAREN_EXPR)), None)
            while c is not None and c.kind != K.CALL_EXPR: c = next(iter(kids(c)), None)
            if c is None or c.spelling not in ("malloc", "calloc", "realloc"): continue
            r = rec(x.type); a = [raw[y.extent.start.offset:y.extent.end.offset].decode(errors="replace") for y in c.get_arguments()]
            if r is None: continue
            if public_names.LIBRARY[0] or public_names._from_project((r.get_definition() or r).location.file, p): continue                # V105: another file may free it
            u = r.get_usr(); n = " * ".join(a) if c.spelling != "realloc" else "?"
            m = re.fullmatch(r"(?:\(?\s*1\s*\)?\s*\*\s*)?\(?\s*sizeof\s*\(?\s*(?:struct\s+)?(\*?\s*\w+)\s*\)?\s*\)?(?:\s*\*\s*1)?", n)
            names = {r.spelling.split("::")[-1]} | set(re.findall(r"\w+", x.type.get_canonical().get_pointee().spelling)) - {"struct"} | {t.spelling for t in tu.cursor.get_children() if t.kind == K.TYPEDEF_DECL and t.underlying_typedef_type.get_canonical() == r.type.get_canonical()}
            if m and (m[1] in names or m[1].startswith("*")): one.setdefault(u, []).append((x.extent.start.offset, x.extent.end.offset, r, x.type.get_canonical().get_pointee().spelling)); seen.add(c.extent.start.offset)
            else: many.add(u)
        elif x.kind == K.CALL_EXPR and x.spelling == "free":
            a = list(x.get_arguments())
            while a and a[0].kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR) and kids(a[0]): a = [kids(a[0])[-1]]
            if a: frees.append((x, a[0]))
    ed = []
    for u, xs in one.items():
        if u in many: continue
        for a, e, r, ty in xs: ed.append((a, e, f"new {re.sub(r'^struct ', '', ty)}()"))
    ok = {u for u in one if u not in many}
    for x, a in frees:
        r = rec(a.type)
        if r is not None and r.get_usr() in ok: ed.append((x.extent.start.offset, x.extent.end.offset, "delete " + raw[a.extent.start.offset:a.extent.end.offset].decode(errors="replace")))
    if not ed: return 0
    new = raw
    for a, e, s in sorted(set(ed), reverse=True): new = new[:a] + s.encode() + new[e:]
    p.write_bytes(new)
    if errors(p, flags): p.write_bytes(raw); return 0
    return len(ed)


def errors(p, flags):
    tu = _parse(p, flags)
    return [str(d) for d in tu.diagnostics if d.severity >= 3]


def one_thread(t):
    """OpenMP goes: the checked code runs in one thread, and does what the program does when it is built
    without -fopenmp. None where the program needs more of OpenMP than these."""
    b = _blank(t)
    if not re.search(r"#\s*pragma\s+omp|\bomp_\w+\s*\(|\bomp_\w+_t\b", b) and "omp.h" not in t: return t
    left = set(re.findall(r"\bomp_\w+", _code(t))) - {"omp_get_wtime", "omp_set_num_threads", "omp_get_max_threads", "omp_get_num_threads", "omp_get_thread_num", "omp_get_num_procs"}
    if left: return t
    ed = [(m.start(), m.end(), "") for m in re.finditer(r"^[ \t]*#\s*(?:pragma\s+omp|include\s*[<\"]omp\.h)(?:[^\n]*\\\n)*[^\n]*\n?", re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), t, flags=re.S), flags=re.M)]
    for m in re.finditer(r"\bomp_set_num_threads\s*\([^;]*\)\s*;", b): ed.append((m.start(), m.end(), ";"))
    for m in re.finditer(r"\bomp_get_(max_threads|num_threads|thread_num|num_procs)\s*\(\s*\)", b): ed.append((m.start(), m.end(), "0" if m[1] == "thread_num" else "1"))
    ed = [x for x in ed if not any(y != x and y[0] <= x[0] and x[1] <= y[1] for y in ed)]
    clock = "omp_get_wtime" in _code(t); t = _put(t, ed)
    if clock:
        t = re.sub(r"\bomp_get_wtime\b", "wall_seconds", t)
        t = ("#include <sys/time.h>\n\n// (was omp_get_wtime)\nstatic double wall_seconds() {\n    struct timeval now;\n    gettimeofday(&now, nullptr);\n"
             "    return (double)now.tv_sec + (double)now.tv_usec * 1e-6;\n}\n\n") + t
    return t


def tag_names(p, flags):
    """C keeps `struct node` and a variable `node` apart; C++ code that says `node` for the struct
    cannot. The variable gets a `_`."""
    raw = p.read_bytes(); tu = _parse(p, flags); ed = []
    tags = {c.spelling for c in tu.cursor.get_children() if c.kind == K.STRUCT_DECL}
    for x in tu.cursor.walk_preorder():
        if x.location.file is None or Path(x.location.file.name) != p: continue
        n = x.spelling if x.kind in (K.VAR_DECL, K.PARM_DECL) else x.referenced.spelling if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind in (K.VAR_DECL, K.PARM_DECL) else None
        if n in tags and raw[x.location.offset:x.location.offset + len(n)] == n.encode(): ed.append((x.location.offset, x.location.offset + len(n), n + "_"))
    if not ed: return
    new = raw
    for a, b, s in sorted(set(ed), reverse=True): new = new[:a] + s.encode() + new[b:]
    p.write_bytes(new)
    if errors(p, flags): p.write_bytes(raw)


def is_c(t):
    b = _code(t)
    return not re.search(r"::|\btemplate\s*<|\bcout\b|\bcin\b|\bnamespace\s+\w+\s*[{;]|\bclass\s+\w+\s*[:{]|\boperator\s*(?:\(\s*\)|\[\s*\]|[-+*/%<>=!&|^~]+)\s*\(|\bnew\s+[A-Za-z_]\w*\s*[;(\[]|\bpublic\s*:", b)


def words_c99(t):
    """V77: `restrict`, `_Bool`, `_Alignof` and `f(int n, char s[static 3])` have other names, or none, in C++."""
    t = re.sub(r"\btypedef\s+_Bool\s+bool\s*;", "", t)
    b = _blank(t); b = b if len(b) == len(t) else t; ed = []
    for x in re.finditer(r"\btypeof\b", b): ed.append((x.start(), x.end(), "__typeof__"))
    for x in re.finditer(r"\bregister\s+(?=[A-Za-z_])", b): ed.append((x.start(), x.end(), ""))
    if not re.search(r"\bdefine\s+unreachable\b|\w\s+unreachable\s*\([^)]*\)\s*\{", b):
        for x in re.finditer(r"\bunreachable\s*\(\s*\)", b): ed.append((x.start(), x.end(), "__builtin_unreachable()"))
    for x in re.finditer(r"__*(?=[A-Za-z])", b):                       # "a"NAME"b": strings are blanked to underscores
        e = x.end()
        if t[e - 1] == '"' and t[x.start()] == '"': ed.append((e, e, " "))
    for x in re.finditer(r"\b(restrict|_Alignof|_Noreturn|_Static_assert)\b", b):
        if not re.search(rf"#\s*define\s+{x[1]}\b", b):
            ed.append((x.start(), x.end(), {"restrict": "", "_Alignof": "alignof", "_Noreturn": "[[noreturn]]", "_Static_assert": "static_assert"}[x[1]]))
    for x in re.finditer(r"\[\s*static\s+(\w+)\s*\]", b): ed.append((x.start(), x.end(), f"[{x[1]}]"))
    return _put(t, ed) if ed else t


def inner_types(t):
    """V77: C gives a type and its enumerators that are written inside a struct, or in front of a function's name, the scope of the
    file. Here they are written there: `struct S { enum { A, B } k; };` is `enum { A, B }; struct S { unsigned int k; };`,
    `static enum E { A } f(void)` is `enum E { A }; static enum E f(void)`, and `struct { int n; } *p` gets a name, which a cast can say."""
    n = 0
    for _ in range(200):
        b = _code(t); dep = _depths(b); ed = None
        for x in re.finditer(r"\b(enum|struct|union)\b\s*([A-Za-z_]\w*)?\s*\{", b):
            e = _close(b, x.end() - 1) + 1; after = b[e:e + 200]; body = t[x.end() - 1:e]; kind, tag = x[1], x[2]
            if dep[x.start()] == 0:
                h = re.match(r"[\s*]*[A-Za-z_]\w*\s*\(", after); s0 = max(b.rfind(ch, 0, x.start()) for ch in ";}") + 1
                if h and re.fullmatch(r"\s*(?:static|extern|inline|\s)*", b[s0:x.start()]):
                    if not tag: n += 1; tag = f"own_type{n}"
                    s0 += len(b[s0:x.start()]) - len(b[s0:x.start()].lstrip())
                    t = t[:s0] + f"{kind} {tag} {body};\n" + t[s0:x.start()] + f"{kind} {tag}" + t[e:]; ed = True; break
                continue
            d, k = 0, x.start()                           # the brace around it
            while k > 0:
                k -= 1
                if b[k] == "}": d += 1
                elif b[k] == "{":
                    if d == 0: break
                    d -= 1
            outer = re.search(r"\b(struct|union)\b\s*(?:[A-Za-z_]\w*\s*)?$", b[:k])
            if kind == "enum" and outer:
                top = next((i for i in range(k, -1, -1) if dep[i] == 0 and b[i] == "{"), k)
                if not re.search(r"\b(struct|union)\b\s*(?:[A-Za-z_]\w*\s*)?$", b[:top]): continue
                s0 = max(b.rfind(ch, 0, top) for ch in ";}") + 1; s0 += len(b[s0:top]) - len(b[s0:top].lstrip())
                own = f"enum {tag}" if tag else "int" if "-" in body else "unsigned int"
                t = t[:s0] + f"{'enum ' + tag if tag else 'enum'} {body};\n" + t[s0:x.start()] + own + t[e:]; ed = True; break
            if kind != "enum" and not tag and re.match(r"\s*\*", after) and not re.search(r"\btypedef\s*$", b[:x.start()]) and not outer:
                n += 1; i = x.start() + len(kind); t = t[:i] + f" own_type{n}" + t[i:]; ed = True; break
        if not ed: return t
    return t


brought = []                      # what to_cpp wrote in this run: the program is C


def to_cpp(src, out, flags):
    """Writes the C program src to out as C++. False, and nothing usable, if it did not work."""
    t = Path(src).read_text(errors="replace")
    if not is_c(t) or re.search(r"\bsizeof\s*\(?\s*'", t): return False
    t = words_c99(t)
    t = settle_ifs(t, flags); t = inner_types(t); t = renames(t); t = _put(t, [(x.start(), x.end(), "bool") for x in re.finditer(r"\b_Bool\b", _blank(t))]); t = heads(t); t = declarations(t)
    out = Path(out); out.write_text(t)
    for _ in range(8):
        if not errors(out, flags): break
        if not repair(out, flags): return False
    if errors(out, flags): return False
    c_math(out, flags); tag_names(out, flags)
    if errors(out, flags): return False
    brought.append(str(out)); return True


if __name__ == "__main__":
    import sys
    print(to_cpp(sys.argv[1], sys.argv[2], ["-std=c++20", "-w", "-Wno-register"])); [print(d) for d in errors(Path(sys.argv[2]), ["-std=c++20", "-w", "-Wno-register"])[:12]]

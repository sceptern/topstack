"""V96: which functions of a refused file are proved, and what stops the others (in certify.py's report; --functions).

It decides nothing: the file's own verdict stays what certify.py says. A function is `proved` here only if

- the verifier follows the whole file, and every line it could not prove is in other functions: `in this program`; or
- a copy of the file is CERTIFIED by the ordinary, unchanged verifier. In the copy, the functions that are not proved
  are blanked out, and each function that nothing calls any more gets a caller, which hands it any values: numbers
  that are read, buffers and texts of any length, lists of any length, an object after any calls of its methods.

Both say the function is safe as long as the rest of the program keeps to C++'s rules: code that is not proved could
write anywhere. It's a report about parts, never a certificate of the file.
"""
from __future__ import annotations
import re, tempfile, time
from pathlib import Path
from clang import cindex as cl

K = cl.CursorKind
TK = cl.TypeKind
BODY = (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR, K.FUNCTION_TEMPLATE)
LOOSE = (K.VAR_DECL, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL)
ROUNDS = 40
READS = {"int": "int", "unsigned int": "unsigned", "long long": "long long", "unsigned long long": "unsigned long long",
         "long": "long long", "unsigned long": "unsigned long long", "double": "double", "float": "float"}
SMALL = {"char", "signed char", "unsigned char", "short", "unsigned short"}


class NoCaller(Exception): pass


def _kids(c): return list(c.get_children())
def _mine(c, path): return c.location.file is not None and c.location.file.name == str(path)


def functions(tu, path) -> list:
    """Every function, method, constructor and destructor written with a body in the file."""
    out = []
    def go(c):
        for d in c.get_children():
            if not _mine(d, path): continue
            if d.kind in BODY and d.is_definition() and any(k.kind in (K.COMPOUND_STMT, K.CXX_TRY_STMT) for k in d.get_children()): out.append(d)
            elif d.kind in (K.NAMESPACE, K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE, K.UNEXPOSED_DECL, K.LINKAGE_SPEC): go(d)
    go(tu.cursor)
    return out


def owner(f):
    p = f.semantic_parent
    return p if p is not None and p.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE) else None


def shown(f) -> str:
    o = owner(f)
    n = re.sub(r"<.*", "", f.spelling) if f.kind in (K.CONSTRUCTOR, K.DESTRUCTOR) else f.spelling
    return f"{o.spelling}::{n}" if o is not None else n


def bare(t) -> str:
    t = t.get_canonical()
    if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE): t = t.get_pointee().get_canonical()
    return re.sub(r"\bconst\b|\bvolatile\b|\b(?:struct|class) ", "", t.spelling).replace("(anonymous namespace)::", "").strip().replace(" *", "*").replace(" &", "&")


def changes(f) -> tuple:
    """(USRs of the fields and globals f may change, names it uses that clang leaves open). Anything but a plain
    read counts: a read is wrapped in an implicit conversion, which libclang shows as UNEXPOSED_EXPR."""
    out, names = set(), set()
    if f.kind == K.CONSTRUCTOR and owner(f) is not None: out |= {k.get_usr() for k in _kids(owner(f)) if k.kind == K.FIELD_DECL}
    def go(c, up):
        d = c.referenced if c.kind in (K.MEMBER_REF_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF) else None
        if d is not None and (d.kind == K.FIELD_DECL or d.kind == K.VAR_DECL and d.semantic_parent is not None and d.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE, K.STRUCT_DECL, K.CLASS_DECL)):
            if up is None or up.kind != K.UNEXPOSED_EXPR or d.type.get_canonical().kind in (TK.CONSTANTARRAY, TK.INCOMPLETEARRAY): out.add(d.get_usr())
        elif d is None and c.kind in (K.MEMBER_REF_EXPR, K.OVERLOADED_DECL_REF, K.DECL_REF_EXPR): names.add(c.spelling)
        for k in c.get_children(): go(k, c)
    go(f, None)
    return out, names


class Callers:
    """The text of the callers, made as they are needed. `line` maps each of its lines to what it was written for."""
    def __init__(self, tu, path, dropped):
        self.structs = {}
        for c in tu.cursor.walk_preorder():
            if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and _mine(c, path): self.structs[c.spelling] = c
        self.dropped, self.made, self.lines, self.for_, self.n, self.busy, self.cannot = dropped, {}, [], [], 0, [], {}
        self.head = ["static int ts_any() { int x = 0; if (!(std::cin >> x)) std::abort(); return x; }"]      # before the file's text
        self.insert = {}                                          # offset: text to put there, without new lines
        self.changed = set()                                      # structs with a ts_change method

    def base(self, key, text, targets=(None,)):
        self.made[key] = True; self.lines += text.split("\n"); self.for_ += targets

    def new(self) -> str:
        self.n += 1; return f"ts_v{self.n}"

    def number(self, t) -> str:
        """An expression for any value of the scalar type t; its helper reads it."""
        t = READS[t]
        if t == "int": return "ts_any()"
        f = "ts_any_" + t.replace(" ", "_")
        if f not in self.made: self.made[f] = True; self.head.append(f"static {t} {f}() {{ {t} x = 0; if (!(std::cin >> x)) std::abort(); return x; }}")
        return f + "()"

    def scalar(self, t) -> tuple:
        """(statements, value) for any value of the scalar type t."""
        v = self.new()
        if t in READS: return f"{READS[t]} {v} = {self.number(t)}; ", v
        if t == "bool": return f"int {v} = ts_any(); ", f"{v} > 0"
        return f"int {v} = ts_any(); ", f"static_cast<{t}>({v})"

    def is_scalar(self, t): return t in READS or t in SMALL or t == "bool"

    def text(self) -> str:
        if "text" not in self.made:
            self.base("text", "static topstack::Str ts_text() { topstack::Str s; int m = ts_any(); for (int i = 0; i < m; i++) { int c = ts_any(); s += static_cast<char>(c); } return s; }")
        return "ts_text()"

    def fill(self, e) -> str:
        """A function that pushes any number of any elements of type e."""
        key = "fill " + e
        if key not in self.made:
            f = f"ts_fill{self.new()[4:]}"; self.made[key] = f
            st, x = self.value(e)
            x = f"{x}.copy()" if e == "topstack::Str" else x
            self.base(key, f"static void {f}(topstack::GrowBuf<{e}>& b) {{ int m = ts_any(); for (int i = 0; i < m; i++) {{ {st}if (!b.push({x})) std::abort(); }} }}")
            self.made[key] = f
        return self.made[key]

    def fields(self, s) -> list:
        c = self.structs.get(s)
        if c is None: raise NoCaller(f"the type {s}")
        if any(k.kind == K.CXX_BASE_SPECIFIER for k in _kids(c)): raise NoCaller(f"{s}, which has a base class")
        return [k for k in _kids(c) if k.kind == K.FIELD_DECL]

    def plain(self, s) -> bool:
        """A struct without private parts or a constructor: any values can be in its fields."""
        c = self.structs.get(s)
        return c is not None and not any(k.kind in (K.CONSTRUCTOR, K.CXX_BASE_SPECIFIER) for k in _kids(c)) \
            and all(k.access_specifier == cl.AccessSpecifier.PUBLIC for k in _kids(c) if k.kind == K.FIELD_DECL)

    def set_fields(self, s, o, link=None) -> str:
        """Statements that put any values in the fields of the object o (`o.` or `o->`). link: the pointer to another s."""
        st = ""
        for f in self.fields(s):
            t = bare(f.type)
            if f.type.is_const_qualified(): raise NoCaller(f"{s}, which has a const field")
            if self.is_scalar(t): a, x = self.scalar(t); st += f"{a}{o}{f.spelling} = {x}; "
            elif t == "topstack::Str": v = self.new(); st += f"topstack::Str {v} = {self.text()}; {o}{f.spelling} = {v}.copy(); "
            elif t.startswith("topstack::GrowBuf<"): st += f"{self.fill(t[18:-1].strip())}({o}{f.spelling}); "
            elif t == s + "*" and link: st += f"{o}{f.spelling} = {link[0]}; "; link = link[1:] + link[:1]
            elif t.endswith("*") and t[:-1] in self.structs: v = self.new(); st += f"{t} {v} = {self.pointer(t[:-1])}; {o}{f.spelling} = {v}; "
            else: raise NoCaller(f"{s}, which has a field of type {t}")
        return st

    def pointer(self, s) -> str:
        """A function whose result is null or any object of any number of linked ones."""
        key = "ptr " + s
        if key in self.busy: raise NoCaller(f"{s}, whose pointers lead back to it through other types")
        if key not in self.made:
            if not self.plain(s): raise NoCaller(f"a pointer to {s}, which has a constructor, a base or private fields")
            self.busy.append(key)
            try:
                vals = []
                for f in self.fields(s):
                    t = bare(f.type)
                    vals.append("nullptr" if t.endswith("*") else "false" if t == "bool" else "static_cast<char>(0)" if t == "char" else "0.0" if t == "double" else "0.0f" if t == "float" else "0" if self.is_scalar(t) else None)
                if None in vals: raise NoCaller(f"a pointer to {s}, which has a field that is not a number or a pointer")
                f = f"ts_ptr{self.new()[4:]}"; st = self.set_fields(s, "n->", ["p", "q"])
                text = (f"static {s}* {f}() {{ {s}* p = nullptr; {s}* q = nullptr; int m = ts_any(); for (int i = 0; i < m; i++) {{ {s}* n = topstack::heap_new<{s}>({s}{{{', '.join(vals)}}}); "
                        f"{st}int c = ts_any(); if (c > 0) {{ q = p; }} if (c > 1) {{ q = nullptr; }} p = n; if (c < 0) {{ p = nullptr; }} }} return p; }}")
            finally: self.busy.remove(key)
            self.base(key, text); self.made[key] = f
        return self.made[key] + "()"

    def value(self, t) -> tuple:
        """(statements, name or value) for any value of type t."""
        if self.is_scalar(t): return self.scalar(t)
        v = self.new()
        if t == "topstack::Str": return f"topstack::Str {v} = {self.text()}; ", v
        if t.startswith("topstack::GrowBuf<"): return f"topstack::GrowBuf<{t[18:-1].strip()}> {v}; {self.fill(t[18:-1].strip())}({v}); ", v
        if t.endswith("*") and t[:-1] in self.structs: return f"{t} {v} = {self.pointer(t[:-1])}; ", v
        if t in self.structs:
            if self.plain(t) and not self.methods(t): return f"{t} {v}; {self.set_fields(t, v + '.')}", v
            return self.object(t, v), v
        raise NoCaller(f"the type {t}")

    def argument(self, p) -> tuple:
        """(statements, argument) for the parameter p: any value, in a variable where p is a reference."""
        t = bare(p.type); st, x = self.value(t)
        if p.type.get_canonical().kind == TK.LVALUEREFERENCE and self.is_scalar(t) and not re.fullmatch(r"ts_v\d+", x):
            v = self.new(); return f"{st}{t} {v} = {x}; ", v
        if t == "topstack::Str" and p.type.get_canonical().kind != TK.LVALUEREFERENCE: x += ".copy()"
        return st, x

    def methods(self, s) -> list:
        return [m for m in _kids(self.structs[s]) if m.kind == K.CXX_METHOD and m.get_usr() not in self.dropped and not m.is_static_method()
                and m.access_specifier == cl.AccessSpecifier.PUBLIC and not m.spelling.startswith("operator")]

    def call(self, f, o="") -> str:
        st, xs = "", []
        for p in f.get_arguments(): a, x = self.argument(p); st += a; xs.append(x)
        r = f.result_type.get_canonical(); c = f"{o}{f.spelling}({', '.join(xs)})"
        if r.kind == TK.VOID: return f"{st}{c}; "
        t = bare(f.result_type)
        ref = "&" if r.kind == TK.LVALUEREFERENCE else ""
        return f"{st}{'const ' if ref and r.get_pointee().is_const_qualified() else ''}{t}{ref} {self.new()} = {c}; "

    def object(self, s, v) -> str:
        """Statements for an object v of s after any calls of its public methods, with any arguments."""
        c = self.structs[s]
        ctors = [k for k in _kids(c) if k.kind == K.CONSTRUCTOR]
        if len(ctors) > 1: raise NoCaller(f"{s}, which has several constructors")
        st, xs = "", []
        for p in (ctors[0].get_arguments() if ctors else []): a, x = self.argument(p); st += a; xs.append(x)
        st += f"{s} {v}{'(' + ', '.join(xs) + ')' if xs else ''}; "
        if not ctors and self.plain(s): st += self.set_fields(s, v + ".")
        return st + (f"{self.driver(s)}({v}); " if self.methods(s) or s in self.changed else "")

    def driver(self, s) -> str:
        key = "drive " + s
        if key in self.busy: raise NoCaller(f"{s}, whose methods take objects of the same type")
        if key not in self.made:
            self.busy.append(key)
            try:
                f = f"ts_drive{self.new()[4:]}"; st = ""
                ms = []
                if s in self.changed: st = "if (k < 0) { o.ts_change(); } "
                for m in self.methods(s):
                    if m.get_usr() in self.cannot: continue
                    try: st += f"if (k == {len(ms) + 1}) {{ {self.call(m, 'o.')}}}\n"; ms.append(m.get_usr())
                    except NoCaller as e: self.cannot[m.get_usr()] = str(e)       # it is tried only through what calls it
                text = f"static void {f}({s}& o) {{ int m = ts_any(); for (int i = 0; i < m; i++) {{ int k = ts_any();\n{st}}} }}"
            finally: self.busy.remove(key)
            self.base(key, text, [("drive", s), *ms, ("drive", s)]); self.made[key] = f
        return self.made[key]

    def any_change(self, t, x) -> str:
        """Statements after which x, of type t, may hold any other value of its type."""
        if self.is_scalar(t): a, v = self.scalar(t); return f"{a}{x} = {v}; "
        if t.endswith("*"): v = self.new(); return f"int {v} = ts_any(); if ({v} > 0) {{ {x} = nullptr; }} "
        if t.startswith("topstack::GrowBuf<") and self.is_scalar(t[18:-1].strip()):
            a, v = self.scalar(t[18:-1].strip()); m, i, n = self.new(), self.new(), self.new()
            return (f"int {n} = ts_any(); if ({n} >= 0 && {n} < static_cast<int>({x}.size())) {{ {x}.truncate(static_cast<std::size_t>({n})); }} "
                    f"int {m} = ts_any(); for (int {i} = 0; {i} < {m}; {i}++) {{ {a}if (!{x}.push({v})) std::abort(); }} ")
        if (m := re.fullmatch(r"std::array<(.+), ?(\d+)(?:UL)?>|(.+?) ?\[(\d+)\]", t)) and self.is_scalar(m[1] or m[3]):
            a, v = self.scalar(m[1] or m[3]); i = self.new()
            return f"for (int {i} = 0; {i} < {m[2] or m[4]}; {i}++) {{ {a}{x}[{i}] = {v}; }} "
        raise NoCaller(f"{x} ({t}), which a function that isn't proved may change")

    def open_struct(self, s, fields):
        """Gives the struct s a method that changes these fields to any values: code that isn't in the copy may do so."""
        c = self.structs[s]
        st = "".join(self.any_change(bare(f.type), f.spelling) for f in fields)
        self.insert[c.extent.end.offset - 1] = f" public: void ts_change() {{ {st}}} "
        self.changed.add(s)

    def caller(self, target, body: str):
        self.lines.append(f"void ts_call{self.new()[4:]}() {{ topstack::Scope ts_scope; {body}}}"); self.for_.append(target)


def struct_faults(probe, tu, path) -> list:
    """(line, reason) for each struct of the file that is outside the certified subset. probe(struct, names) gives
    (reason, lines): None, or the reason and, where it is the signature of methods, a (line, reason) for each."""
    out = []
    ss = [c for c in tu.cursor.walk_preorder() if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and c.is_definition() and _mine(c, path) and c.spelling]
    for c in ss:
        w, at = probe(c, {x.spelling for x in ss})
        if w is not None and at is not None: out += at
        elif w is not None:
            m = re.match(r"line (\d+): (.*)", w, re.S)
            out.append((int(m[1]) if m else c.location.line, m[2] if m else w))
    return out


def report(certify, path: Path, include: Path, goose: str, cxx, flags, rep: dict, parse, probe, budget=300.0, quick=False) -> dict | None:
    """{"proved": [...], "open": [{"function", "line", "why"}]}; None where the file does not even parse."""
    tu = parse(path)
    if any(d.severity >= cl.Diagnostic.Error for d in tu.diagnostics): return None
    src = path.read_bytes()
    fs = [f for f in functions(tu, path) if f.spelling != "main"]       # main is ordinary C++: it only starts the rest
    if not fs: return None
    by_usr = {f.get_usr(): f for f in fs}
    why = {}                                                      # usr: (line, reason)
    every = functions(tu, path)
    change_of = {f.get_usr(): changes(f) for f in every}
    globals_ = [c for c in tu.cursor.walk_preorder() if c.kind == K.VAR_DECL and _mine(c, path) and c.semantic_parent is not None and c.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE)]
    def covers(line): return [f for f in fs if f.extent.start.line <= line <= f.extent.end.line]
    # A template's instance, a method of a template's instance: the pattern's.
    def pattern(r):
        d = r.get_definition()
        if d is None: d = r
        if d.get_usr() in by_usr: return d.get_usr()
        x = cl.conf.lib.clang_getSpecializedCursorTemplate(d)
        if x is not None and x.get_usr() in by_usr: return x.get_usr()
        return next((f.get_usr() for f in fs if f.location.offset == d.location.offset and _mine(d, path)), None)
    mains = [f for f in functions(tu, path) if f.spelling == "main"]
    all_ = {**by_usr, **{f.get_usr(): f for f in mains}}
    calls = {u: set() for u in all_}
    unresolved = {u: set() for u in all_}
    for u, f in all_.items():
        for x in f.walk_preorder():
            if x.kind == K.OVERLOADED_DECL_REF or x.kind in (K.CALL_EXPR, K.MEMBER_REF_EXPR) and x.referenced is None: unresolved[u].add(x.spelling)
            r = x.referenced if x.kind in (K.CALL_EXPR, K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) else None
            v = pattern(r) if r is not None and r.kind in BODY else None
            if v is not None and v != u: calls[u].add(v)
            elif r is None: calls[u] |= {w for w, g in by_usr.items() if g.spelling and g.spelling in unresolved[u] and w != u}

    def twice(c) -> bool:
        """A call that hands one variable to two reference parameters."""
        ps = list(c.referenced.get_arguments()); seen = set()
        for p, a in zip(ps, c.get_arguments()):
            if p.type.get_canonical().kind != TK.LVALUEREFERENCE: continue
            v = next((x.referenced.get_usr() for x in [a, *a.walk_preorder()] if x.kind == K.DECL_REF_EXPR and x.referenced is not None), None)
            if v is not None and v in seen: return True
            seen.add(v)
        return False
    for f in every:
        for x in f.walk_preorder():
            if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind in BODY and (u := pattern(x.referenced)) is not None and u not in why and twice(x):
                why[u] = (x.location.line, "a call hands it the same variable twice, by reference")
    def refuse(line, reason, function=None) -> bool:
        """Blames the functions the line is in; several on one line are all blamed."""
        hit = [f for f in covers(line) if f.get_usr() not in why] or [f for f in fs if not covers(line) and function and f.get_usr() not in why and function.split("::")[-1] == f.spelling and f.kind != K.CONSTRUCTOR]
        for f in hit: why[f.get_usr()] = (line, re.sub(r"^outside the certified subset: ", "not supported: ", reason))
        if hit: return True
        for c in tu.cursor.walk_preorder():                       # a struct's own part: none of its methods can stay
            if c.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE) and c.is_definition() and _mine(c, path) and c.extent.start.line <= line <= c.extent.end.line and c.get_usr() not in gone:
                gone.add(c.get_usr())
                for f in fs:
                    if owner(f) is not None and owner(f).get_usr() == c.get_usr() and f.get_usr() not in why: why[f.get_usr()] = (line, f"its struct {c.spelling}: {reason}")
                return True
        for c in tu.cursor.walk_preorder():                       # a global, or another name for a type: so must what uses it
            if c.kind in LOOSE and _mine(c, path) and c.semantic_parent is not None and c.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE) \
                    and c.extent.start.line <= line <= c.extent.end.line and c.get_usr() not in gone:
                gone.add(c.get_usr())
                for f in fs:
                    if f.get_usr() not in why and any(x.kind in (K.DECL_REF_EXPR, K.TYPE_REF) and x.referenced is not None and x.referenced.get_usr() == c.get_usr() for x in f.walk_preorder()):
                        why[f.get_usr()] = (f.location.line, f"uses `{c.spelling}`: {reason}")
                return True
        return False
    gone = set()
    def faults(r) -> list:
        out = [(x["line"], x["function"], x.get("detail", ""), x["status"]) for x in r["roots"] if x["status"] != "CERTIFIED"
               and "is a root (called by ordinary code)" not in x.get("detail", "")                 # nothing calls it yet
               and "can be any value here: one test where it comes in" not in x.get("detail", "")]  # advice, beside the lines themselves
        seen = {l for l, *_ in out}
        for p in r["problems"]:
            m = re.match(r"(?:\S+ )?line (\d+): (.*)", p, re.S)
            if m and ("is a root (called by ordinary code)" in m[2] or "can be any value here: one test where it comes in" in m[2]): continue
            if m and int(m[1]) not in seen and not re.match(r"TopStack is used outside", m[2]): out.append((int(m[1]), None, m[2], "PROBLEM"))
        return out
    def result(note=None):
        ok = [f for f in fs if f.get_usr() not in why]
        o = {"proved": [{"function": shown(f), "line": f.location.line} for f in ok],
             "open": [{"function": shown(by_usr[u]), "line": by_usr[u].location.line, "at": l, "why": w} for u, (l, w) in sorted(why.items(), key=lambda x: by_usr[x[0]].location.line)]}
        if note: o["note"] = note
        return o
    def ordinary(r, limit=10**9):
        for l in (r.get("ordinary") or {}).get("lines", []):
            if l <= limit: refuse(l, "ordinary C++, which the proof doesn't cover")

    if rep["result"] == "CERTIFIED" or rep["roots"] and all(x["status"] in ("CERTIFIED", "NOT_PROVED") for x in rep["roots"]) \
            and all(o.get("kind") in ("index", "division", "shift", "input") for o in rep.get("open", ())) and (rep["result"] == "CERTIFIED" or rep.get("open")) \
            and all(re.match(r"line \d+: [^:]*(?:::[^:]*)?: NOT_PROVED", p) for p in rep["problems"]):
        # The whole file is followed, and so are its pointers: what is open is listed line by line.
        for o in rep.get("open", ()):
            if o.get("kind") != "input": refuse(o["line"], o["detail"], o["function"])
        ordinary(rep)
        named = {c for r in rep["roots"] for c in [r["function"]]}
        reached, grow = set(), [u for u, f in by_usr.items() if f.kind == K.FUNCTION_DECL and f.spelling in named]
        while grow:
            u = grow.pop()
            if u not in reached: reached.add(u); grow += calls[u]
        for u, f in by_usr.items():
            if u not in reached and u not in why and f.kind not in (K.CONSTRUCTOR, K.DESTRUCTOR): why[u] = (f.location.line, "nothing that is proved calls it")
        return dict(result(), how="in this program")

    if quick: return None
    end = time.monotonic() + budget
    r, last, why0 = rep, 0, None
    judged = set()                                                # structs whose own faults are known more exactly
    if not any(f.kind in (K.CXX_METHOD, K.DESTRUCTOR) and f.is_virtual_method() for f in fs):
        own = struct_faults(probe, tu, path)
        for l, m in own: refuse(l, m)
        for c in tu.cursor.walk_preorder():
            if c.kind in (K.STRUCT_DECL, K.CLASS_DECL) and _mine(c, path) and any(c.extent.start.line <= l <= c.extent.end.line for l, _ in own): judged.add(c.spelling)
    for l, fn, d, st in faults(rep):
        if fn not in judged or covers(l): refuse(l, d, fn)
    ntext = src.count(b"\n") + 1
    for _ in range(ROUNDS):
        if time.monotonic() > end:
            for u, f in by_usr.items(): why.setdefault(u, (f.location.line, "the time for this report ran out"))
            break
        grew = True                                               # what calls a refused function cannot stay either
        while grew:
            grew = False
            for u, f in by_usr.items():
                bad = [v for v in calls[u] if v in why]
                if u not in why and bad: why[u] = (f.location.line, f"calls {shown(by_usr[bad[0]])}, which isn't proved"); grew = True
        left = [f for f in fs if f.get_usr() not in why]
        if not left: break
        text = bytearray(src)
        def blank(b, e):
            for i in range(b, e):
                if text[i:i + 1] != b"\n": text[i:i + 1] = b" "
        def cut(c):
            e = c.extent.end.offset
            m = re.match(rb"\s*;", src[e:]); blank(c.extent.start.offset, e + (m.end() if m else 0))
        for c in tu.cursor.walk_preorder():
            if c.kind in BODY and _mine(c, path) and (c.get_usr() in why or c.spelling == "main" and c.kind == K.FUNCTION_DECL): cut(c)
            if c.get_usr() in gone and _mine(c, path) and c.kind in (K.STRUCT_DECL, K.CLASS_DECL, K.CLASS_TEMPLATE, *LOOSE): cut(c)
        cs = Callers(tu, path, set(why))
        # What the functions that are not in the copy may change can hold anything: a global, a field of a struct with
        # methods. (A plain struct's fields are any values in every caller already.)
        moved, named = set(), set()
        out = lambda f: f.get_usr() in why or f.get_usr() not in by_usr
        for f in every:
            if out(f): a, b = change_of[f.get_usr()]; moved |= a; named |= b
        stop = False
        for s, c in cs.structs.items():
            if c.get_usr() in gone or cs.plain(s): continue       # a plain struct starts with any values in every caller
            mv, nm = set(), set()                                 # what anything but the struct's own proved methods may change
            for f in every:
                if out(f) or owner(f) is None or owner(f).get_usr() != c.get_usr(): a, b = change_of[f.get_usr()]; mv |= a; nm |= b
            fl = [k for k in _kids(c) if k.kind == K.FIELD_DECL and (k.get_usr() in mv or k.spelling in nm)]
            up, bs = [], [c]
            while bs:
                for k in _kids(bs.pop()):
                    d = k.type.get_declaration().get_definition() if k.kind == K.CXX_BASE_SPECIFIER else None
                    if d is not None: bs.append(d); up += [x for x in _kids(d) if x.kind == K.FIELD_DECL]
            if any(k.get_usr() in mv or k.spelling in nm for k in up):
                gone.add(c.get_usr()); stop = True
                for f in left:
                    if owner(f) is not None and owner(f).get_usr() == c.get_usr(): why[f.get_usr()] = (f.location.line, "it relies on a field of its base class, which other code may change")
                continue
            if not fl: continue
            try: cs.open_struct(s, fl)
            except NoCaller as e:
                gone.add(c.get_usr()); stop = True
                for f in left:
                    if owner(f) is not None and owner(f).get_usr() == c.get_usr(): why[f.get_usr()] = (f.location.line, f"it relies on {e}")
        gl = ""
        for g in globals_:
            if g.get_usr() not in moved and g.spelling not in named or g.type.is_const_qualified(): continue
            try: gl += cs.any_change(bare(g.type), g.spelling)
            except NoCaller as e:
                for f in left:
                    if any(x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.get_usr() == g.get_usr() for x in f.walk_preorder()):
                        why[f.get_usr()] = (f.location.line, f"it relies on {e}"); stop = True
        if stop: continue
        if gl: cs.lines.append(f"void ts_change_globals() {{ topstack::Scope ts_scope; {gl}}}"); cs.for_.append(None)
        # Roots the program itself has: a void function of plain values stays its own root. The rest need a caller.
        called = {v for f in left for v in calls[f.get_usr()]}
        outside = {v for u in all_ if u in why or u not in by_usr for v in calls[u]}      # called by code that isn't proved, with any values
        todo, seen = [], set()
        def reach(u):
            if u in seen: return
            seen.add(u)
            for v in calls[u]: reach(v)
        for f in left:
            if owner(f) is not None or f.get_usr() in called and f.get_usr() not in outside: continue
            todo.append(f); reach(f.get_usr())
        for f in left:                                            # functions that only call each other
            if owner(f) is None and f.get_usr() not in seen: todo.append(f); reach(f.get_usr())
        tried = False
        for f in left:
            if owner(f) is not None and f.kind == K.CXX_METHOD and f.get_usr() in outside and f.access_specifier != cl.AccessSpecifier.PUBLIC:
                why[f.get_usr()] = (f.location.line, "a method that isn't proved calls it, and nothing else can: it can't be checked for any values"); tried = True
        for f in todo:
            u = f.get_usr()
            if f.kind == K.FUNCTION_TEMPLATE: why[u] = (f.location.line, "a template that nothing proved uses"); tried = True; continue
            keep = len(cs.lines), dict(cs.made)
            try: cs.caller(u, cs.call(f))
            except NoCaller as e:
                cs.lines, cs.for_ = cs.lines[:keep[0]], cs.for_[:keep[0]]; cs.made = keep[1]
                why[u] = (f.location.line, f"it can't be checked on its own: no values can be made up for {e}"); tried = True
        for s, c in cs.structs.items():
            if c.get_usr() in gone or not any(owner(f) is not None and owner(f).get_usr() == c.get_usr() and f.get_usr() not in seen for f in left): continue
            keep = len(cs.lines), dict(cs.made)
            try: cs.caller(("drive", s), cs.object(s, "ts_object"))
            except NoCaller as e:
                cs.lines, cs.for_ = cs.lines[:keep[0]], cs.for_[:keep[0]]; cs.made = keep[1]
                for m in left:
                    if owner(m) is not None and owner(m).get_usr() == c.get_usr() and m.get_usr() not in seen: why[m.get_usr()] = (m.location.line, f"it can't be checked on its own: no values can be made up for {e}"); tried = True
        for u, e in cs.cannot.items():
            if u in by_usr and u not in why and u not in seen and not any(u in calls[f.get_usr()] for f in left if f.get_usr() != u):
                why[u] = (by_usr[u].location.line, f"it can't be checked on its own: no values can be made up for {e}"); tried = True
        if tried: continue
        need = [h for h in ("cstdlib", "iostream", "topstack/grow_buf.hpp", "topstack/str.hpp", "topstack/stack.hpp", "topstack/heap_pool.hpp")
                if not re.search(rb"#\s*include\s*<" + h.encode() + rb">", src) and (h != "topstack/str.hpp" or "text" in cs.made)]
        head = "".join(f"#include <{h}>\n" for h in ("cstdlib", "iostream")) + "\n".join(cs.head) + "\n" + "".join(f"#include <{h}>\n" for h in need if h not in ("cstdlib", "iostream"))
        off = head.count("\n")                                    # the lines of the copy are the file's, plus off
        for o, t in sorted(cs.insert.items(), reverse=True): text[o:o] = t.encode()
        body = head.encode() + bytes(text) + b"\n" + "\n".join(cs.lines).encode() + b"\nint main() { return 0; }\n"
        with tempfile.TemporaryDirectory(prefix="ts_part") as d:
            f2 = Path(d) / path.name; f2.write_bytes(body)
            def line_of(l): return l - off
            t2 = parse(f2)
            errs = [(line_of(x.location.line), "it needs something that isn't proved: " + x.spelling) for x in t2.diagnostics if x.severity >= cl.Diagnostic.Error]
            hit, r = False, {"problems": []}
            if errs: bad = [(l, None, m, "PARSE") for l, m in errs]
            else:
                r = certify(f2, include, goose, cxx, list(flags) + ["-iquote", str(path.parent)] if '#include "' in src.decode(errors="replace") else flags)
                if r["result"] == "CERTIFIED":
                    n = len(why); ordinary({"ordinary": {"lines": [line_of(l) for l in (r.get("ordinary") or {}).get("lines", [])]}}, ntext)
                    # Only what a caller reaches was checked: the functions called there, and what they call.
                    got, grow = set(), [t for t in cs.for_ if isinstance(t, str)]
                    ds = {t[1] for t in cs.for_ if isinstance(t, tuple)}
                    grow += [f.get_usr() for f in left if f.kind in (K.CONSTRUCTOR, K.DESTRUCTOR) and owner(f) is not None and owner(f).spelling in ds]
                    while grow:
                        u = grow.pop()
                        if u in got or u not in by_usr: continue
                        got.add(u); grow += calls[u]
                    for f in left:
                        if f.get_usr() not in got and f.get_usr() not in why: why[f.get_usr()] = (f.location.line, "nothing that is proved calls it, and it can't be called on its own")
                    if len(why) == n: return dict(result(), how="on their own")
                    continue
                bad = [(line_of(l), fn, m, st) for l, fn, m, st in faults(r)]
                exact = [x for x in bad if ntext < x[0] <= ntext + len(cs.for_) and isinstance(cs.for_[x[0] - ntext - 1], str)]
                own = [(line_of(l), None, m, "STRUCT") for l, m in struct_faults(probe, t2, f2)]
                if own: bad = [x for x in bad if x[0] <= ntext] + own
                elif exact: bad = [x for x in bad if x[0] <= ntext or x in exact]      # one method's line, before its whole struct
            for l, fn, m, st in bad:
                if l > ntext:                                     # in a caller: the function it is for can't be tried
                    t = cs.for_[l - ntext - 1] if l - ntext - 1 < len(cs.for_) else None
                    m = f"its generated caller was refused ({m[:120]})"
                    if isinstance(t, tuple):
                        for g in left:
                            if owner(g) is not None and owner(g).spelling == t[1] and g.get_usr() not in why: why[g.get_usr()] = (g.location.line, m); hit = True
                    elif t is not None and t not in why: why[t] = (by_usr[t].location.line, m); hit = True
                elif refuse(l, m, fn): hit = True
            if not hit:
                note = "; ".join(m for _, _, m, _ in bad)[:300] or "; ".join(r["problems"])[:300]
                for u, f in by_usr.items(): why.setdefault(u, (f.location.line, "couldn't be separated from the rest: " + note))
                break
    else:
        for u, f in by_usr.items(): why.setdefault(u, (f.location.line, "couldn't be separated from the rest"))
    return dict(result(), how="on their own")

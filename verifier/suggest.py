"""V98: which tests are enough? Untrusted: advice beside the verdict, which it never changes.

The verifier names each line it cannot show to be safe, and a test for it. Here those tests go into a copy of the file, and the copy is
verified: lines that turn up only then get theirs too, and tests that turn out not to be needed are left out again. So the report can say
"with these two tests the file certifies". Nobody's file is changed: which tests to add, where, and what to do when one fails, is up to
whoever writes the program."""
from __future__ import annotations
import os
import re
import tempfile
import time
from pathlib import Path
from clang import cindex as cl

K, TK = cl.CursorKind, cl.TypeKind
LOOPS = (K.FOR_STMT, K.WHILE_STMT, K.DO_STMT)


def lo(c): return c.extent.start.offset
def hi(c): return c.extent.end.offset
def kids(c): return list(c.get_children())
def walk(c, up=()):
    yield c, up
    for x in c.get_children(): yield from walk(x, (*up, c))
def core(e):
    while e.kind == K.UNEXPOSED_EXPR and len(kids(e)) == 1: e = kids(e)[0]
    return e
def words(s): return re.sub(r"\s+", "", s)
def after(src, s):
    m = re.match(rb"\s*;", src[hi(s):]) if src[hi(s) - 1:hi(s)] not in (b";", b"}") else None
    return hi(s) + (m.end() if m else 0)


# The whole range of each type: powers of two, which a float holds exactly. So the test only stops what C++ leaves undefined (and, for an unsigned type, -0.5).
I64 = ("-9223372036854775808.0", "9223372036854775808.0")
FITS = {TK.INT: ("-2147483648.0", "2147483648.0"), TK.UINT: ("0.0", "4294967296.0"), TK.LONG: I64, TK.LONGLONG: I64, TK.ULONG: ("0.0", "18446744073709551616.0"), TK.ULONGLONG: ("0.0", "18446744073709551616.0")}


class Trial:
    def __init__(self, path, parse):
        self.path, self.parse, self.text = path, parse, path.read_text(errors="replace"); self.tests, self.n, self.asked, self.names = {}, 0, set(), 0

    def shown(self, tu, line):
        def on(c, up):
            if c.extent.start.line <= line <= c.extent.end.line: return True
            if c.extent.start.line < line: return False                                          # V105: further down in a statement that begins on the line
            for a, b in zip(up, (*up[1:], c)):
                if a.kind == K.COMPOUND_STMT and b.extent.start.line == line and (b.kind.is_expression() or b.kind in (K.DECL_STMT, K.RETURN_STMT)) or \
                   a.kind in (K.IF_STMT, K.WHILE_STMT) and a.extent.start.line == line and b == kids(a)[0]: return True
            return False
        return [(c, up) for c, up in walk(tu.cursor) if c.location.file is not None and c.location.file.name == str(self.copy) and on(c, up)]

    def places(self, tu, o):
        """Where the expression of [o] stands on its line: (expression, its parents)."""
        want = words(o["expr"]); out = []
        for c, up in self.shown(tu, o["line"]):
            if o["kind"] == "index" and (c.kind == K.ARRAY_SUBSCRIPT_EXPR or c.kind == K.CALL_EXPR and c.spelling == "operator[]") and words(self.now(c)) == want: out.append((c, up))
            elif o["kind"] == "division" and c.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and len(kids(c)) == 2:
                a, b = kids(c)
                if self.text.encode()[hi(a):lo(b)].decode().strip("() \n") in ("/", "%", "/=", "%=") and words(self.now(b)).strip("()") == want.strip("()"): out.append((c, up))
            elif o["kind"] == "pointer" and kids(c) and words(self.now(kids(c)[0])) == want and (c.kind == K.MEMBER_REF_EXPR or
                    c.kind == K.UNARY_OPERATOR and self.text.encode()[lo(c):lo(c) + 1] == b"*"): out.append((c, up))
        return out

    def now(self, c): return re.sub(r"/\*<\d+\*/.*?/\*\d+>\*/", "", self.text.encode()[lo(c):hi(c)].decode(errors="replace"), flags=re.S)

    def joins(self, x): return x.kind == K.BINARY_OPERATOR and self.text.encode()[hi(kids(x)[0]):lo(kids(x)[1])].strip(b" \n()") in (b"&&", b"||")
    def maybe(self, x):
        """Are parts of it not always worked out? A test put here before does not count."""
        return x.kind in (K.CONDITIONAL_OPERATOR, K.LAMBDA_EXPR) or self.joins(x) and not re.search(rb"/\*<\d+\*/\(*$", self.text.encode()[:lo(x)])

    def stop(self, f):
        body = kids(f)[-1]
        plain = f.result_type.get_canonical().kind == TK.VOID and any(c.kind == K.RETURN_STMT and not kids(c) for c, _ in walk(body))
        return "return;" if plain else "std::abort();"

    def add(self, o, edits):
        """The test for [o], as edits of the copy; None if there is no simple place for it."""
        test, how = o["test"], o["detail"]
        me = (o["line"], o["expr"], test); again = me in self.asked
        if not test or again and (*me, "k") in self.asked: return False                        # it is there already, and didn't help
        self.asked.add((*me, "k") if again else me)
        here = self.places(self.tu, o)
        if not here: return False
        for c, up in here:
            f = next((x for x in up[::-1] if x.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)), None)
            if f is None: return False
            chain = [*up, c]; i = max(j for j, x in enumerate(chain) if x.kind == K.COMPOUND_STMT or j and chain[j - 1].kind in (K.IF_STMT, *LOOPS, K.SWITCH_STMT) and x == kids(chain[j - 1])[-1] or
                                      j and chain[j - 1].kind == K.IF_STMT and x != kids(chain[j - 1])[0] and x.kind.is_statement())
            j = i + 1 if chain[i].kind == K.COMPOUND_STMT else i
            if j >= len(chain): return False
            s = chain[j]; inner = chain[j + 1] if j + 1 < len(chain) else None
            named = re.search(r"put it in a variable first, `int (k) = (.*?);`, and use k", how)
            first = s.kind == K.IF_STMT and inner is not None and inner.kind.is_expression() and not any(self.maybe(x) for x in chain[j + 1:-1])      # V105: an if's condition, where this is always worked out
            if again and not named:                                                              # `x - 1` may wrap, so each time it is worked out it is another number to the prover: one variable for both
                e = kids(c)[-1] if o["kind"] in ("index", "division") else None
                x = self.now(e) if e is not None else ""
                plain = re.fullmatch(r"\w*", x.strip("() ")) or test.count(x) < 1
                if plain and not first: return False
                if not plain: test = test.replace(x, "k"); named = (None, "k", x)
            head = s.kind in (K.IF_STMT, *LOOPS) and inner is not None and inner.kind.is_expression()
            if head and s.kind == K.IF_STMT and any(x.kind == K.CALL_EXPR and x.spelling in ("push", "resize", "put", "emplace") for x in chain[j:]): head = False        # `if (!b.push(a[i])) ...`
            if first and (again or named): head = False
            if s.kind == K.FOR_STMT and head: head = lo(inner) < self.text.encode().index(b";", lo(inner)) or None
            if head is None: return False
            if head or any(x.kind == K.CONDITIONAL_OPERATOR for x in chain[j:-1]):
                if named: return False
                at = j + 1                                                                # the smallest part of the condition that is true or false by itself
                for t in range(j + 1, len(chain)):
                    if chain[t].type.get_canonical().kind == TK.BOOL and chain[t].kind.is_expression(): at = t
                src = self.text.encode(); ends = lambda x: x.kind not in (K.UNEXPOSED_EXPR, K.PAREN_EXPR)
                while (t := next((t for t in range(at - 1, j, -1) if ends(chain[t])), None)) and chain[t].kind == K.UNARY_OPERATOR and src[lo(chain[t]):lo(chain[t]) + 1] == b"!": at = t      # V105: `!(n % p)`: in front of the `!`, not behind it
                e = chain[at]
                if e.type.get_canonical().kind != TK.BOOL: return False
                over = next((x for x in chain[at - 1:j:-1] if x.kind != K.UNEXPOSED_EXPR), None)      # what it stands in may bind tighter than the `&&`
                tight = over is not None and over.kind != K.PAREN_EXPR and not self.joins(over)
                key = (lo(e), hi(e), test)
                if key in edits: continue
                edits[key] = (o, [(lo(e), "(" * tight + f"({test}) && ("), (hi(e), ")" + ")" * tight)], "in the condition")
            else:
                if named:
                    x = named[2]; k = f"k_{o['line']}_{self.names}"; self.names += 1; e = kids(c)[-1]; t = core(e).type.get_canonical().spelling.replace("const ", "")
                    if words(self.now(e)) != words(x): return False
                    wrap = chain[i].kind != K.COMPOUND_STMT
                    edits[(lo(s), lo(e), test)] = (dict(o, test=test), [(lo(s), "{ " * wrap + f"{t} {k} = {self.now(e)}; if (!({re.sub(r'(?<![.>\w])k(?!\w)', k, test)})) {self.stop(f)} "), (lo(e), hi(e), k)] + [(after(self.text.encode(), s), " }")] * wrap, "before the statement, with the value in a variable"); continue
                key = (lo(s), 0, test)
                if key in edits: continue
                own = chain[i].kind != K.COMPOUND_STMT
                semi = re.match(rb"\s*;", self.text.encode()[hi(s):])
                edits[key] = (o, [(lo(s), ("{ " if own else "") + f"if (!({test})) {self.stop(f)} "), *([(hi(s) + (semi.end() if semi else 0), " }")] if own else [])], "before the statement")
        return True

    def convert(self, o, edits):
        """V105: a float or double becomes an integer on this line: the value in a variable, and the conversion where the variable is known to fit."""
        done = False; here = self.shown(self.tu, o["line"])
        floats = lambda ps: [(c, up) for c, up in ps if c.kind in (K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) and kids(c) and c.type.get_canonical().kind in FITS
                             and core(kids(c)[-1]).type.get_canonical().kind in (TK.FLOAT, TK.DOUBLE)]
        if not floats(here):                                                                     # the line is the function's: every conversion in it that no test stands around
            whole = next((c for c, _ in here if c.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR) and c.is_definition()), None)
            here = [(c, (whole, *up)) for x in kids(whole)[-1:] for c, up in walk(x)] if whole is not None else []
            def tested(c, up):
                v = core(kids(c)[-1])
                return v.kind == K.DECL_REF_EXPR and any(x.kind == K.IF_STMT and re.search(rf"\b{v.spelling} >= ", self.now(kids(x)[0])) for x in up)
            here = [x for x in floats(here) if not tested(*x)]
        for c, up in here:
            if c.kind not in (K.CXX_STATIC_CAST_EXPR, K.CSTYLE_CAST_EXPR, K.CXX_FUNCTIONAL_CAST_EXPR) or not kids(c): continue
            to, e = c.type.get_canonical(), core(kids(c)[-1]); t = e.type.get_canonical().spelling.replace("const ", "")
            if to.kind not in FITS or t not in ("float", "double"): continue
            f = next((x for x in up[::-1] if x.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.CONSTRUCTOR, K.DESTRUCTOR)), None); chain = [*up, c]
            i = max((j for j, x in enumerate(chain) if x.kind == K.COMPOUND_STMT), default=None)
            if f is None or i is None or i + 1 >= len(chain): continue
            own = next((j for j in range(len(chain) - 1, i, -1) if j and chain[j - 1].kind in (K.IF_STMT, *LOOPS) and chain[j] == kids(chain[j - 1])[-1]), None) if chain[i + 1].kind in (K.IF_STMT, *LOOPS) else None
            s = chain[own or i + 1]; cond = s.kind == K.IF_STMT
            if s.kind in LOOPS or any(self.maybe(x) for x in chain[(own or i + 1):-1]): continue       # not worked out each time, or more than once
            if cond and not any(x == kids(s)[0] for x in chain): continue
            x = self.now(e); low, high = FITS[to.kind]; n = f"{c.extent.start.line}_{self.names}"; self.names += 1; whole = to.spelling
            key = (lo(c), hi(c), "cast")
            if key in edits or (c.extent.start.line, words(x), "cast") in self.asked: continue
            self.asked.add((c.extent.start.line, words(x), "cast")); test = f"x >= {low} && x < {high}"
            edits[key] = (dict(o, expr=x, test=test, line=c.extent.start.line), [(lo(s), "{ " * bool(own) + f"{t} x_{n} = {x}; {whole} n_{n} = 0; if (x_{n} >= {low} && x_{n} < {high}) {{ n_{n} = static_cast<{whole}>(x_{n}); }} else {{ {self.stop(f)} }} "),
                                                       (lo(c), hi(c), f"n_{n}")] + ([(after(self.text.encode(), s), " }")] if own else []), "around the conversion")
            done = True
        return done

    def own(self, o, edits):
        """V105: a division inside ordinary C++, where it isn't checked: into a variable of its own. The next round asks about its divisor."""
        done = False
        for c, up in self.shown(self.tu, o["line"]):
            if c.kind != K.BINARY_OPERATOR or c.type.get_canonical().kind not in (*FITS, TK.SHORT, TK.USHORT) or len(kids(c)) != 2: continue
            a, b = kids(c)
            if self.text.encode()[hi(a):lo(b)].decode().strip("() \n") not in ("/", "%") or core(b).kind == K.INTEGER_LITERAL: continue
            chain = [*up, c]; i = max((j for j, x in enumerate(chain) if x.kind == K.COMPOUND_STMT), default=None)
            if i is None or i + 1 >= len(chain) or chain[i + 1].kind in (K.IF_STMT, *LOOPS) and not (chain[i + 1].kind == K.IF_STMT and chain[i + 2] == kids(chain[i + 1])[0]): continue
            if chain[-2].kind == K.VAR_DECL or any(self.maybe(x) for x in chain[i + 1:-1]): continue
            s = chain[i + 1]; key = (lo(c), hi(c), "own")
            if any(lo(c) < k[1] and k[0] < hi(c) for k in edits if k[2] == "own"): continue           # one inside another: the next round
            q = f"q_{c.extent.start.line}_{self.names}"; self.names += 1
            edits[key] = (dict(o, expr=self.now(c), test=f"q = {self.now(c)}", line=c.extent.start.line),
                          [(lo(s), f"{c.type.get_canonical().spelling.replace('const ', '')} {q} = {self.now(c)}; "), (lo(c), hi(c), q)], "in a variable of its own"); done = True
        return done

    def at_input(self, o, edits):
        """A test for each value that comes in, right after it does."""
        f = next((c for c, _ in walk(self.tu.cursor) if c.kind == K.FUNCTION_DECL and c.is_definition() and c.location.file is not None and c.location.file.name == str(self.copy) and c.spelling == o["function"].split("@")[0]), None)
        if f is None: return False
        body, src, found = kids(f)[-1], self.text.encode(), {}
        for v in o["expr"].split(", "):
            m = re.search(rf"\b{re.escape(v)} < (-?\d+) \|\| {re.escape(v)} > (\d+)", o["test"])
            if not m: return False
            test = f"{v} < {m[1]} || {v} > {m[2]}"
            if v in [x.spelling for x in f.get_arguments()]: found[v] = (test, [lo(body) + 1]); continue
            reads = rf">>\s*{re.escape(v)}\b|&\s*{re.escape(v)}\b|\b{re.escape(v)}\s*=(?!=)[^;]*(?:topstack_in\d|ato[il]|sto[il]|strtol|argv|getchar|rand)"; at = []
            for c, up in walk(body):                                                     # the innermost statements that read it
                if (up and up[-1].kind == K.COMPOUND_STMT) and re.search(reads, src[lo(c):hi(c)].decode(errors="replace")) and \
                   not any(re.search(reads, src[lo(x):hi(x)].decode(errors="replace")) for b, _ in walk(c) if b.kind == K.COMPOUND_STMT for x in kids(b)):
                    m = re.match(rb"\s*;", src[hi(c):]) if src[hi(c) - 1:hi(c)] != b";" else None; at.append(hi(c) + (m.end() if m else 0))
            if not at: return False
            found[v] = (test, at)
        for v, (test, at) in found.items():
            if (v, test) in self.asked: return False
            self.asked.add((v, test)); edits[(at[0], v, test)] = (dict(o, expr=v, test=test), [(a, f" if ({test}) {self.stop(f)} ") for a in at], "where it comes in")
        return True

    def apply(self, edits):
        cuts = []
        # V105: what stands at one place goes from the inside out: `i` of `a[b[i] - 1]` is tested before `b[i] - 1` is worked out
        for (o, parts, place) in sorted(edits.values(), key=lambda x: ("variable" in x[2], x[1][0][-1].split(";")[0].count("["))):
            self.n += 1; whole = all(len(p) == 2 for p in parts)
            self.tests[self.n] = dict(line=o["line"], function=o["function"], kind=o["kind"], test=o["test"], place=place, value=o["expr"], loose=whole)
            for p in parts: cuts.append((p[0], p[1] if len(p) == 3 else p[0], (f"/*<{self.n}*/{p[-1]}/*{self.n}>*/" if whole else p[-1]), self.n))
        src = self.text.encode()
        for a, b, t, _ in sorted(cuts, key=lambda x: (x[0], x[3]), reverse=True): src = src[:a] + t.encode() + src[b:]
        self.text = src.decode(errors="replace")

    def without(self, n): return re.sub(rf"/\*<{n}\*/.*?/\*{n}>\*/", "", self.text, flags=re.S)


def each(opened, asked=()):
    """A line that names two places gets a test for each. V105: `a[b[i] - 1]`: `b[i]` first, and then, in a variable, what is worked out from it."""
    out = []
    for o in opened:
        m = re.fullmatch(r"cannot show that the index in (.*) is in range here", o["detail"])
        if not m: out.append(dict(o, test=f"{o['expr']} != nullptr") if o["kind"] == "pointer" and not o["test"] and re.fullmatch(r"[A-Za-z_]\w*", o["expr"]) else o); continue
        rows = {}
        for x in re.findall(r"`([^`]*)`", m[1]):
            b, i = re.fullmatch(r"(.*?)\[(.*)\]", x, re.S).groups()
            if re.fullmatch(r"k_\d+_\d+", i): continue                                      # has its test already
            if not re.search(r"[\[?/%]|[A-Za-z_]\w*\s*\((?!\))", re.sub(r"static_cast<[^<>]*>\(|\.size\(\)", "", i)):
                rows.setdefault(0, []).append(dict(o, expr=x, test=f"{i} < {b}.size()" if i.isdigit() else f"{i} >= 0 && {i} < {b}.size()", detail=""))
            elif "?" not in i: rows.setdefault(1 + i.count("["), []).append(dict(o, expr=x, test=f"k >= 0 && k < {b}.size()", detail=f"put it in a variable first, `int k = {i};`, and use k: "))
        for d in sorted(rows):
            if fresh := [x for x in rows[d] if (x["line"], x["expr"], x["test"]) not in asked]: out += fresh; break
        else: out += rows.get(0, ())
    return out


CAST = re.compile(r"line (\d+): (.*?): CHECK_FAIL: .*?converting a float or double to an integer is undefined", re.S)


def casts(r):
    """V105: the lines refused only for a conversion that may not fit."""
    return [dict(line=int(m[1]), function=m[2], kind="cast", expr="", test="", detail="") for p in r["problems"] if (m := CAST.match(p))]


OWN = re.compile(r"line (\d+): this division is in ordinary C\+\+")


def owns(r): return [dict(line=int(m[1]), function="", kind="own", expr="", test="", detail="") for p in r["problems"] if (m := OWN.match(p))]


def followed(r):
    """Is every line that is open an index, a division or a pointer with a test of its own?"""
    if r["result"] == "NOT_CERTIFIED" and casts(r) + owns(r): return all(CAST.match(p) or OWN.match(p) or re.match(r"line \d+: .*?: NOT_PROVED", p, re.S) for p in r["problems"])
    return r["result"] == "NOT_CERTIFIED" and r.get("open") and all(o.get("kind") in ("index", "division", "pointer", "input") for o in r["open"]) \
        and all(re.match(r"line \d+: .*?: NOT_PROVED", p, re.S) for p in r["problems"])


def enough(certify, path: Path, include, goose, cxx, flags, rep, parse, budget=None):
    """The tests that make a copy of the file certify: [{line, function, test, place}], or None."""
    budget = budget or float(os.environ.get("TOPSTACK_SUGGEST_SECONDS") or 300)
    if budget <= 0 or not followed(rep): return None
    end = time.monotonic() + budget; t = Trial(path, parse); r = rep; ordinary = set((rep.get("ordinary") or {}).get("lines", ()))
    with tempfile.TemporaryDirectory(prefix="topstack-tests-") as d:
        t.copy = Path(d) / path.name; fl = [*flags, "-iquote" + str(path.parent)]
        def judge(text):
            t.copy.write_text(re.sub(r"/\*<?\d+>?\*/", "", text)); r = certify(t.copy, include, goose, cxx, fl)
            if r["result"] != "CERTIFIED": ordinary.update((r.get("ordinary") or {}).get("lines", ()))
            elif {x["line"] for x in t.tests.values()} & set((r.get("ordinary") or {}).get("lines", ())) - ordinary: r = dict(r, result="NOT_CERTIFIED", problems=["V105: a function became ordinary C++"], open=[])
            return r
        for _ in range(8):
            if time.monotonic() > end: return None
            t.copy.write_text(t.text); t.tu = t.parse(t.copy); edits = {}; todo = r.get("open") or []
            inputs = [o for o in todo if o["kind"] == "input"]
            if not (inputs and all(t.at_input(o, edits) for o in inputs)):
                edits = {}
                if not ([t.add(o, edits) for o in each(todo, t.asked) if o["kind"] != "input"] + ([t.own(o, edits) for o in owns(r)] or [t.convert(o, edits) for o in casts(r)])).count(True): return None
            t.apply(edits); r = judge(t.text)
            if r["result"] == "CERTIFIED": break
            if not followed(r): return None
        else: return None
        if len(t.tests) <= 40:
            for n in sorted(t.tests, reverse=True):
                if len(t.tests) == 1 or time.monotonic() > end: break
                if t.tests[n]["loose"] and judge(t.without(n))["result"] == "CERTIFIED": t.text = t.without(n); del t.tests[n]
    return [{k: v for k, v in x.items() if k != "loose"} for x in t.tests.values()]

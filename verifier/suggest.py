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


class Trial:
    def __init__(self, path, parse):
        self.path, self.parse, self.text = path, parse, path.read_text(errors="replace"); self.tests, self.n, self.asked = {}, 0, set()

    def shown(self, tu, line):
        return [(c, up) for c, up in walk(tu.cursor) if c.location.file is not None and c.location.file.name == str(self.copy) and c.extent.start.line <= line <= c.extent.end.line]

    def places(self, tu, o):
        """Where the expression of [o] stands on its line: (expression, its parents)."""
        want = words(o["expr"]); out = []
        for c, up in self.shown(tu, o["line"]):
            if o["kind"] == "index" and (c.kind == K.ARRAY_SUBSCRIPT_EXPR or c.kind == K.CALL_EXPR and c.spelling == "operator[]") and words(self.now(c)) == want: out.append((c, up))
            elif o["kind"] == "division" and c.kind in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR) and len(kids(c)) == 2:
                a, b = kids(c)
                if self.text.encode()[hi(a):lo(b)].decode().strip("() \n") in ("/", "%", "/=", "%=") and words(self.now(b)).strip("()") == want.strip("()"): out.append((c, up))
            elif o["kind"] == "pointer" and c.kind == K.MEMBER_REF_EXPR and kids(c) and words(self.now(kids(c)[0])) == want: out.append((c, up))
        return out

    def now(self, c): return re.sub(r"/\*<\d+\*/.*?/\*\d+>\*/", "", self.text.encode()[lo(c):hi(c)].decode(errors="replace"), flags=re.S)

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
            if again and not named:                                                              # `x - 1` may wrap, so each time it is worked out it is another number to the prover: one variable for both
                e = kids(c)[-1] if o["kind"] in ("index", "division") else None
                x = self.now(e) if e is not None else ""
                if re.fullmatch(r"\w*", x.strip("() ")) or test.count(x) < 1: return False
                test = test.replace(x, "k"); named = (None, "k", x)
            head = s.kind in (K.IF_STMT, *LOOPS) and inner is not None and inner.kind.is_expression()
            if head and s.kind == K.IF_STMT and any(x.kind == K.CALL_EXPR and x.spelling in ("push", "resize", "put", "emplace") for x in chain[j:]): head = False        # `if (!b.push(a[i])) ...`
            if s.kind == K.FOR_STMT and head: head = lo(inner) < self.text.encode().index(b";", lo(inner)) or None
            if head is None: return False
            if head or any(x.kind == K.CONDITIONAL_OPERATOR for x in chain[j:-1]):
                if named: return False
                at = j + 1                                                                # the smallest part of the condition that is true or false by itself
                for t in range(j + 1, len(chain)):
                    if chain[t].type.get_canonical().kind == TK.BOOL and chain[t].kind.is_expression(): at = t
                e = chain[at]
                if e.type.get_canonical().kind != TK.BOOL: return False
                key = (lo(e), hi(e), test)
                if key in edits: continue
                edits[key] = (o, [(lo(e), f"({test}) && ("), (hi(e), ")")], "in the condition")
            else:
                if named:
                    x = named[2]; k = f"k_{o['line']}_{len(edits)}"; e = kids(c)[-1]; t = core(e).type.get_canonical().spelling.replace("const ", "")
                    if words(self.now(e)) != words(x): return False
                    edits[(lo(s), lo(e), test)] = (dict(o, test=test), [(lo(s), f"{t} {k} = {self.now(e)}; if (!({re.sub(r'(?<![.>\w])k(?!\w)', k, test)})) {self.stop(f)} "), (lo(e), hi(e), k)], "before the statement, with the value in a variable"); continue
                key = (lo(s), 0, test)
                if key in edits: continue
                own = chain[i].kind != K.COMPOUND_STMT
                semi = re.match(rb"\s*;", self.text.encode()[hi(s):])
                edits[key] = (o, [(lo(s), ("{ " if own else "") + f"if (!({test})) {self.stop(f)} "), *([(hi(s) + (semi.end() if semi else 0), " }")] if own else [])], "before the statement")
        return True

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
        for (o, parts, place) in edits.values():
            self.n += 1; whole = all(len(p) == 2 for p in parts)
            self.tests[self.n] = dict(line=o["line"], function=o["function"], kind=o["kind"], test=o["test"], place=place, value=o["expr"], loose=whole)
            for p in parts: cuts.append((p[0], p[1] if len(p) == 3 else p[0], (f"/*<{self.n}*/{p[-1]}/*{self.n}>*/" if whole else p[-1]), self.n))
        src = self.text.encode()
        for a, b, t, _ in sorted(cuts, key=lambda x: (x[0], x[3]), reverse=True): src = src[:a] + t.encode() + src[b:]
        self.text = src.decode(errors="replace")

    def without(self, n): return re.sub(rf"/\*<{n}\*/.*?/\*{n}>\*/", "", self.text, flags=re.S)


def each(opened):
    """A line that names two places gets a test for each."""
    out = []
    for o in opened:
        m = re.fullmatch(r"cannot show that the index in (.*) is in range here", o["detail"])
        for x in re.findall(r"`([^`]*)`", m[1]) if m else ():
            b, i = re.fullmatch(r"(.*?)\[(.*)\]", x, re.S).groups()
            if not re.search(r"[\[?/%]|[A-Za-z_]\w*\s*\((?!\))", re.sub(r"static_cast<[^<>]*>\(|\.size\(\)", "", i)):
                out.append(dict(o, expr=x, test=f"{i} < {b}.size()" if i.isdigit() else f"{i} >= 0 && {i} < {b}.size()", detail=""))
        if not m: out.append(o)
    return out


def followed(r):
    """Is every line that is open an index, a division or a pointer with a test of its own?"""
    return r["result"] == "NOT_CERTIFIED" and r.get("open") and all(o.get("kind") in ("index", "division", "pointer", "input") for o in r["open"]) \
        and all(re.match(r"line \d+: .*?: NOT_PROVED", p, re.S) for p in r["problems"])


def enough(certify, path: Path, include, goose, cxx, flags, rep, parse, budget=None):
    """The tests that make a copy of the file certify: [{line, function, test, place}], or None."""
    budget = budget or float(os.environ.get("TOPSTACK_SUGGEST_SECONDS") or 90)
    if budget <= 0 or not followed(rep): return None
    end = time.monotonic() + budget; t = Trial(path, parse); r = rep
    with tempfile.TemporaryDirectory(prefix="topstack-tests-") as d:
        t.copy = Path(d) / path.name; fl = [*flags, "-iquote" + str(path.parent)]
        def judge(text):
            t.copy.write_text(re.sub(r"/\*<?\d+>?\*/", "", text)); r = certify(t.copy, include, goose, cxx, fl)
            return r["_copy"] if r.get("outside") and r.get("_copy") else r       # a line that was open must be shown, not land in the ordinary C++ beside the proof
        for _ in range(8):
            if time.monotonic() > end: return None
            t.copy.write_text(t.text); t.tu = t.parse(t.copy); edits = {}
            inputs = [o for o in r["open"] if o["kind"] == "input"]
            if not (inputs and all(t.at_input(o, edits) for o in inputs)):
                edits = {}
                if not [t.add(o, edits) for o in each(r["open"]) if o["kind"] != "input"].count(True): return None
            t.apply(edits); r = judge(t.text)
            if r["result"] == "CERTIFIED": break
            if not followed(r): return None
        else: return None
        if len(t.tests) <= 40:
            for n in sorted(t.tests, reverse=True):
                if len(t.tests) == 1 or time.monotonic() > end: break
                if t.tests[n]["loose"] and judge(t.without(n))["result"] == "CERTIFIED": t.text = t.without(n); del t.tests[n]
    return [{k: v for k, v in x.items() if k != "loose"} for x in t.tests.values()]

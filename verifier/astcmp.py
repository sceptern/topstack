"""TRUSTED: the program the compiler sees in the user's declaration equals the
canonical text printed by the Coq-extracted printers, up to a fixed list of
meaning-preserving equivalences; and every island (ordinary C++ statements inside a
certified function) is confined.

Both sides are parsed by clang (`-ast-dump=json`, the same compiler version for both),
and compared after normalization. The equivalences, each justified in topstack_proofs (proofs/PROOF.md):

  E1  parentheses
  E2  implicit conversions (they follow from the explicit tree and the types of its
      leaves, which are compared); a pointer used as a condition (`if (p)`, `!p`)
      becomes `p != nullptr`, and `p == nullptr` becomes `!(p != nullptr)`
  E3  braces around a single statement that is not a declaration, in if/else, for
      and while bodies; an empty else; empty statements `;`
  E4  `x op= e`, `++x`, `x++`, `--x`, `x--` as whole statements (or a for increment)
      mean `x = x op e`, `x = x + 1`, `x = x - 1`, when `x` has no side effects (op one of
      + - * / % & | ^ << >>)
  E5  `this->f` and `f` inside a method
  E6  a trailing `return;` in a void function, constructor or destructor
  E7  `int x = e;`, `int x(e);`, `int x{e};`, `auto x = e;` (same deduced type), and a
      `const`/`constexpr` on a local or parameter of scalar or pointer type
  E8  `struct` and `class`, and access specifiers (they change no behavior)
  E9  `long` and `long long`, `unsigned long` and `unsigned long long` (V11): the target is
      LP64, where they have the same width and representation (types are compared after
      desugaring, so `int64_t`, `uint64_t` and `size_t` are `long`/`unsigned long`)
  E10 `(T)e` and `T(e)` with `T` an integer type, `bool`, `float` or `double` are
      `static_cast<T>(e)` (V11, V13): a C-style or functional cast between arithmetic types
      is a static_cast
  E17 (V22) `topstack::GrowBuf<T> x(e);` and `topstack::GrowBuf<T> x = e;` (the move
      constructor is not explicit, so both pick it)
  E12 (V15) a lambda's type name drops where it is written; E13 (V15) a lambda is compared
      as its call operator's type, its parameters, its captures (by reference or by copy)
      and its body, a block.
  E14 (V21) a call of a function template's specialization is compared by the function it
      names; certify.py checks separately (libclang) that the specialization's template
      arguments are the same on both sides, call by call
  E15 (V21) `&f` and `f` for a function f (it decays to a pointer)
  E16 (V21) `class` and `typename` in a template parameter list
  E18 (V25) with integer operands, `x.size() > e` is `e < x.size()`, and `e >= x.size()` and
      `x.size() <= e` are `!(e < x.size())`: the same comparison (C++ converts both operands
      alike either way, and integers have no unordered values); the order the two operands
      are evaluated in is unspecified in both
  E19 (V25) an argument a call of a certified function leaves out is the default its
      parameter has in the function's definition, which must be a literal (a number,
      character or bool, possibly negated): C++ evaluates the default at the call, and a
      literal means the same there; a default given only in another declaration mismatches
  E11 (V15: also `uint16_t`/`int16_t`/`uint8_t`/`int8_t` as `unsigned short`, `short`,
      `unsigned char`, `signed char`) `std::uint64_t`/`uint64_t` is `unsigned long`, `int64_t` `long`, `uint32_t` `unsigned
      int`, `int32_t` `int`, `size_t` `unsigned long` (with or without `std::`), wherever they
      occur in a type (V11). certify.py's typedef_rules() checks that in the file being
      certified these names are declared only by system headers, as exactly these types

Anything else must match exactly. Declarations are compared by position, so a name
that refers to a different variable (shadowing) is a mismatch.

An island in the canonical text is the call `__ts_island(k);`, followed by the int
variables it declares (`int d = __ts_island_v();`) and the slice variables it assigns
(`o = __ts_island_v();`). It stands for the user's statements in the source range
the parser recorded for island k. Those statements must be confined:
  - a slice variable (a declaration outside the island, or a declared d) is used only
    as an int/char value, or assigned as a whole if it is an int listed as assigned
    (or declared) by the island; never its address, a reference to it, or a lambda
    that names it;
  - nothing names namespace topstack, a certified helper or method, or a struct with
    a constructor, destructor or methods;
  - no return, goto, label, coroutine or asm; break/continue only inside a loop or
    switch of the island; no setjmp/longjmp;
  - the declared d are `int` variables declared at the island's top level, in order.
"""
from __future__ import annotations
import json, re, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

CLANG = "clang++-18"

class Mismatch(Exception):
    pass

# ------------------------------------------------------------------ clang
def _objects(text):
    dec = json.JSONDecoder(); i = 0; out = []
    while True:
        j = text.find("{", i)
        if j < 0: return out
        o, e = dec.raw_decode(text, j); out.append(o); i = e

def _locs(node):
    """Location dicts in the order clang's JSON dumper writes them."""
    for key in ("loc", "range"):
        v = node.get(key)
        if isinstance(v, dict):
            if key == "range":
                for b in ("begin", "end"):
                    x = v.get(b, {})
                    for k2 in ("spellingLoc", "expansionLoc"):
                        if k2 in x: yield x[k2]
                    yield x
            else:
                for k2 in ("spellingLoc", "expansionLoc"):
                    if k2 in v: yield v[k2]
                yield v
    for c in node.get("inner", []):
        yield from _locs(c)

def decl_ast(path, args, name, kinds, line=None, pch=None):
    """The top-level declaration `name` (of one of `kinds`) of file `path`. With `pch`, the
    file's own #include lines were precompiled (speed only: if clang fails with it, it
    runs again without)."""
    cmd = [CLANG, "-fsyntax-only", *args, "-Xclang", "-ast-dump=json", "-Xclang", f"-ast-dump-filter={name}", str(path)]
    p = subprocess.run(cmd[:1] + (["-include-pch", pch] if pch else []) + cmd[1:], capture_output=True, text=True, timeout=300)
    if p.returncode != 0 and pch:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if p.returncode != 0:
        raise Mismatch(f"clang could not parse {path}: {p.stderr[:300]}")
    last = None; found = []
    for o in _objects(p.stdout):
        loc = o.get("loc", {})
        f = loc.get("file", last)
        if o.get("name") == name and o.get("kind") in kinds and f is not None and f == str(path) \
                and "includedFrom" not in loc and (line is None or loc.get("line") == line or "line" not in loc):
            found.append(o)
        for l in _locs(o):
            if "file" in l: last = l["file"]
    defs = [o for o in found if o.get("completeDefinition") or o.get("kind") == "VarDecl" or
            any(c.get("kind") == "CompoundStmt" for c in o.get("inner", [])) or
            (o.get("kind") == "FunctionTemplateDecl" and
             any(c.get("kind") == "FunctionDecl" and any(g.get("kind") == "CompoundStmt" for g in c.get("inner", []))
                 for c in o.get("inner", []))) or
            (o.get("kind") == "ClassTemplateDecl" and                                        # V24
             any(c.get("kind") == "CXXRecordDecl" and c.get("completeDefinition") for c in o.get("inner", [])))]
    if len(defs) != 1:
        raise Mismatch(f"declaration {name} not found exactly once ({len(defs)})")
    return defs[0]

def decl_asts(jobs, includes=(), workdir=None):
    """jobs: list of (path, args, name, kinds, line) -> list of ASTs, in parallel."""
    pch = None
    if includes and workdir is not None:
        h = Path(workdir) / "includes.hpp"; h.write_text("\n".join(includes) + "\n")
        out = str(Path(workdir) / "includes.pch")
        r = subprocess.run([CLANG, "-x", "c++-header", *jobs[0][1], str(h), "-o", out], capture_output=True, text=True, timeout=300)
        pch = out if r.returncode == 0 else None
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(lambda j: decl_ast(*j, pch=pch), jobs))

# ------------------------------------------------------------------ normalization
TRANSPARENT = {"ParenExpr", "ExprWithCleanups", "MaterializeTemporaryExpr", "CXXBindTemporaryExpr",
               "ConstantExpr", "FullExpr"}
JUMPS_OUT = {"ReturnStmt", "GotoStmt", "LabelStmt", "IndirectGotoStmt", "CoreturnStmt", "CoawaitExpr",
             "CoyieldExpr", "GCCAsmStmt", "MSAsmStmt"}
LOOPS = {"ForStmt", "WhileStmt", "DoStmt", "CXXForRangeStmt"}
SCALAR = re.compile(r"(const )?(int|char|bool|unsigned int|long|unsigned long|float|double"
                    r"|short|unsigned short|signed char|unsigned char)$")                  # V15
INTEGRAL = re.compile(r"(int|char|bool|unsigned int|long|unsigned long|short|unsigned short|signed char|unsigned char)$")

# E11: the standard integer typedefs on LP64 (glibc), checked by certify.typedef_rules()
STD_TYPEDEFS = {"uint64_t": "unsigned long", "int64_t": "long", "uint32_t": "unsigned int",
                "int32_t": "int", "size_t": "unsigned long",
                "uint16_t": "unsigned short", "int16_t": "short",              # V15
                "uint8_t": "unsigned char", "int8_t": "signed char"}
TYPEDEF_RE = re.compile(r"(?<![\w:])(?:std::)?(uint64_t|int64_t|uint32_t|int32_t|uint16_t|int16_t|uint8_t|int8_t|size_t)\b")

# E12 (V15): a lambda's type is named by where it is written ("(lambda at file:line:col)");
# the lambdas themselves are compared node by node, so the place is dropped from the name
LAMBDA_AT = re.compile(r"\(lambda at [^()]*\)")

def qtype(t):
    if not t: return None
    q = t.get("desugaredQualType") or t.get("qualType")
    if not q: return q
    q = TYPEDEF_RE.sub(lambda m: STD_TYPEDEFS[m[1]], q)                 # E11
    q = LAMBDA_AT.sub("(lambda)", q)                                    # E12
    return re.sub(r"\blong long\b", "long", q)                          # E9

def scalar_or_pointer(ty):
    return ty is not None and (SCALAR.match(ty) is not None or ty.rstrip().endswith("*") or ty.endswith("* const"))

def strip_const(ty):
    if ty is None: return ty
    ty = re.sub(r"^const ", "", ty)
    ty = re.sub(r"\* const$", "*", ty)
    return ty

def lit(value, ty="int"):
    return {"kind": "IntegerLiteral", "value": str(value), "type": {"qualType": ty}}

class Ctx:
    def __init__(self, side, islands=None, spans=None, helpers=(), objects=(), verified_runs=None):
        self.side = side                  # "src" or "can"
        self.num = {}                     # decl id -> position
        self.types = {}                   # decl id -> type
        self.n = 0
        self.islands = islands if islands is not None else {}   # k -> (decl names, out positions)
        self.spans = spans or {}          # k -> (begin offset, end offset) in the source
        self.verified_runs = verified_runs
        self.helpers = set(helpers); self.objects = set(objects)
        self.void = False
        self.defaults = DEFAULTS if side == "src" else {}   # V25 (E19)

    def declare(self, node):
        self.num[node.get("id")] = self.n; self.types[node.get("id")] = qtype(node.get("type")); self.n += 1
        return self.n - 1

# E19 (V25): the default arguments of the user's certified functions, by (name, type): per
# parameter, its default (a literal, normalized) or None. Set by set_defaults() from the
# user's own definitions before the comparisons.
DEFAULTS: dict = {}

def literal_default(n):
    """A default argument that is a literal (a number, character or bool, possibly negated),
    under implicit conversions; else None."""
    n = skip(n)
    if n.get("kind") == "UnaryOperator" and n.get("opcode") == "-" and n.get("inner"):
        m = skip(n["inner"][0])
        return n if m.get("kind") in ("IntegerLiteral", "FloatingLiteral") else None
    return n if n.get("kind") in ("IntegerLiteral", "FloatingLiteral", "CharacterLiteral", "CXXBoolLiteralExpr") else None

def set_defaults(src_asts):
    """E19: record the defaults of the user's function definitions (a parameter whose default
    is not a literal makes its calls with that argument left out mismatch)."""
    DEFAULTS.clear()
    for a in src_asts:
        if a is None or a.get("kind") != "FunctionDecl": continue
        ds = []
        for c in a.get("inner", []):
            if c.get("kind") != "ParmVarDecl": continue
            if c.get("init") and c.get("inner"):
                lit = literal_default(c["inner"][0])
                ds.append(("ok", c["inner"][0]) if lit is not None else ("bad", None))
            else:
                ds.append(None)
        DEFAULTS[(a.get("name"), qtype(a.get("type")))] = ds

def skip(node):
    while node.get("kind") in TRANSPARENT or (node.get("kind") == "ImplicitCastExpr"
                                               and node.get("castKind") != "PointerToBoolean"):
        node = node["inner"][0]
    return node

def is_null(t):
    return t[0] == "CXXNullPtrLiteralExpr"

def simple_lvalue(t):
    """No side effects: names, fields, this, and b[i] with such an index."""
    k = t[0]
    if k in ("DeclRefExpr", "CXXThisExpr", "IntegerLiteral", "CharacterLiteral"): return True
    if k == "MemberExpr": return all(simple_lvalue(c) for c in t[2])
    if k == "CXXOperatorCallExpr" and t[1] and t[1][0] == "[]": return all(simple_lvalue(c) for c in t[2])
    if k in ("BinaryOperator",) and t[1][0] in ("+", "-", "*"): return all(simple_lvalue(c) for c in t[2])
    return False

# Where each normalized source subtree came from (byte offsets), to report the line of a
# mismatch. Bookkeeping only: it never changes a tree or a comparison.
_WHERE: dict = {}

def _mark(node, t, ctx):
    if ctx.side == "src" and isinstance(t, tuple):
        b = node.get("range", {}).get("begin", {}) if isinstance(node, dict) else {}
        off = b.get("offset", b.get("spellingLoc", {}).get("offset"))
        if off is not None: _WHERE[id(t)] = off
    return t

def norm_expr(node, ctx):
    return _mark(node, _norm_expr(node, ctx), ctx)

def norm_stmt(node, ctx, body=False):
    return _mark(node, _norm_stmt(node, ctx, body), ctx)

def _norm_expr(node, ctx):
    """An expression as a tuple (kind, attrs, children)."""
    node = skip(node)
    k = node.get("kind"); inner = node.get("inner", [])
    if k == "ImplicitCastExpr":                         # PointerToBoolean (E2)
        return ("BinaryOperator", ("!=",), (norm_expr(inner[0], ctx), ("CXXNullPtrLiteralExpr", (), ())))
    if k == "DeclRefExpr":
        rd = node.get("referencedDecl", {})
        if rd.get("id") in ctx.num:
            return ("DeclRefExpr", ("local", ctx.num[rd["id"]]), ())
        return ("DeclRefExpr", ("global", rd.get("name"), rd.get("kind"), qtype(rd.get("type"))), ())
    if k == "MemberExpr":
        return ("MemberExpr", (node.get("name"), node.get("isArrow")), tuple(norm_expr(c, ctx) for c in inner))
    if k == "CXXThisExpr":                              # E5: implicit or written
        return ("CXXThisExpr", (), ())
    if k in ("IntegerLiteral", "CharacterLiteral", "CXXBoolLiteralExpr", "StringLiteral", "FloatingLiteral"):
        return (k, (str(node.get("value")), qtype(node.get("type"))), ())
    if k == "CXXNullPtrLiteralExpr":
        return (k, (), ())
    if k == "BinaryOperator":
        op = node["opcode"]
        a, b = (norm_expr(c, ctx) for c in inner)
        if op in ("==", "!=") and is_null(a) and not is_null(b): a, b = b, a
        if op == "==" and is_null(b):                   # E2
            return ("UnaryOperator", ("!", False), (("BinaryOperator", ("!=",), (a, b)),))
        if op in (">", ">=", "<=") and all(INTEGRAL.match(qtype(c.get("type")) or "") for c in inner):   # E18 (V25)
            if op == ">" and is_size_call(a): return ("BinaryOperator", ("<",), (b, a))
            if op == ">=" and is_size_call(b):
                return ("UnaryOperator", ("!", False), (("BinaryOperator", ("<",), (a, b)),))
            if op == "<=" and is_size_call(a):
                return ("UnaryOperator", ("!", False), (("BinaryOperator", ("<",), (b, a)),))
        return ("BinaryOperator", (op,), (a, b))
    if k == "UnaryOperator":
        if node["opcode"] == "&" and inner:                                    # E15 (V21)
            sub = skip(inner[0])
            if sub.get("kind") == "DeclRefExpr" and sub.get("referencedDecl", {}).get("kind") == "FunctionDecl":
                return norm_expr(sub, ctx)
        return ("UnaryOperator", (node["opcode"], bool(node.get("isPostfix"))), tuple(norm_expr(c, ctx) for c in inner))
    if k == "CompoundAssignOperator":
        return ("CompoundAssignOperator", (node["opcode"],), tuple(norm_expr(c, ctx) for c in inner))
    if k == "CallExpr" and any(c.get("kind") == "CXXDefaultArgExpr" for c in inner[1:]):   # E19 (V25)
        callee = skip(inner[0]); rd = callee.get("referencedDecl", {})
        ds = ctx.defaults.get((rd.get("name"), qtype(rd.get("type")))) if callee.get("kind") == "DeclRefExpr" else None
        args = []
        for j, c in enumerate(inner[1:]):
            if c.get("kind") == "CXXDefaultArgExpr":
                d = ds[j] if ds is not None and j < len(ds) else None
                if d is None or d[0] != "ok":
                    raise Mismatch("a left-out argument whose default is not a literal in the function's definition")
                args.append(norm_expr(d[1], ctx))
            else:
                args.append(norm_expr(c, ctx))
        return ("CallExpr", (), (norm_expr(inner[0], ctx),) + tuple(args))
    if k == "CXXOperatorCallExpr":
        callee = skip(inner[0]); name = callee.get("referencedDecl", {}).get("name", "")
        op = name[len("operator"):] if name.startswith("operator") else name
        return ("CXXOperatorCallExpr", (op, qtype(callee.get("referencedDecl", {}).get("type"))),
                tuple(norm_expr(c, ctx) for c in inner[1:]))
    if k == "UnaryExprOrTypeTraitExpr":
        return (k, (node.get("name"), qtype(node.get("argType"))), tuple(norm_expr(c, ctx) for c in inner))
    if k == "CXXDefaultInitExpr":
        return (k, (qtype(node.get("type")),), ())
    if k in ("CXXConstructExpr", "CXXTemporaryObjectExpr"):
        return (k, (qtype(node.get("type")), qtype(node.get("ctorType")), bool(node.get("list"))),
                tuple(norm_expr(c, ctx) for c in inner))
    if k in ("CXXFunctionalCastExpr", "CStyleCastExpr", "CXXStaticCastExpr", "CXXReinterpretCastExpr",
             "CXXConstCastExpr", "CXXDynamicCastExpr"):
        ty = qtype(node.get("type"))
        if k in ("CXXFunctionalCastExpr", "CStyleCastExpr") and ty is not None \
                and (INTEGRAL.match(ty) or ty in ("float", "double")) \
                and node.get("castKind") in ("IntegralCast", "NoOp", "IntegralToBoolean", "IntegralToFloating",
                                             "FloatingCast", "FloatingToIntegral"):
            k = "CXXStaticCastExpr"                                            # E10
        return (k, (node.get("castKind"), ty), tuple(norm_expr(c, ctx) for c in inner))
    if k == "LambdaExpr":                               # E13 (V15): a for_each handler
        # its call operator's type and parameters, how each variable is captured (the closure's
        # fields: by reference or by copy), the captures, and the body as a block (E3 inside)
        rec = [c for c in inner if c.get("kind") == "CXXRecordDecl"]
        if len(rec) != 1: raise Mismatch("lambda form")
        ops = []
        for c in rec[0].get("inner", []):
            if c.get("kind") == "CXXMethodDecl" and c.get("name") == "operator()": ops.append(c)
            if c.get("kind") == "FunctionTemplateDecl" and c.get("name") == "operator()":
                ops += [m for m in c.get("inner", []) if m.get("kind") == "CXXMethodDecl"][:1]   # the pattern
        if len(ops) != 1: raise Mismatch("lambda call operator")
        params = []
        for prm in ops[0].get("inner", []):
            if prm.get("kind") == "ParmVarDecl":
                params.append(("Param", (prm.get("name"), qtype(prm.get("type")), ctx.declare(prm)), ()))
        caps = tuple(qtype(f.get("type")) for f in rec[0].get("inner", []) if f.get("kind") == "FieldDecl")
        body = [c for c in inner if c.get("kind") == "CompoundStmt"]
        if len(body) != 1: raise Mismatch("lambda body")
        capx = tuple(norm_expr(c, ctx) for c in inner if c.get("kind") not in ("CXXRecordDecl", "CompoundStmt"))
        return ("LambdaExpr", (qtype(ops[0].get("type")),) + caps,
                (tuple(params), capx, norm_stmt(body[0], ctx)))
    # CallExpr, CXXMemberCallExpr, InitListExpr, ArraySubscriptExpr, ConditionalOperator, ...
    # V24: with the names any other node carries (a dependent `x.m` [CXXDependentScopeMemberExpr]
    # names its member only here, and so does an unresolved lookup)
    attrs = tuple((a, node[a]) for a in ("name", "member", "isArrow", "opcode") if a in node)
    return (k, attrs, tuple(norm_expr(c, ctx) for c in inner))

def is_size_call(t):
    """E18: a normalized `x.size()` (a member call named size, no arguments)."""
    return (t[0] == "CXXMemberCallExpr" and len(t[2]) == 1 and t[2][0][0] == "MemberExpr"
            and t[2][0][1][0] == "size")

def discarded(t):
    """E4: an expression statement whose value is not used."""
    k = t[0]
    if k == "UnaryOperator" and t[1][0] in ("++", "--") and simple_lvalue(t[2][0]):
        x = t[2][0]
        return ("BinaryOperator", ("=",), (x, ("BinaryOperator", ("+" if t[1][0] == "++" else "-",),
                                               (x, ("IntegerLiteral", ("1", "int"), ())))))
    if k == "CompoundAssignOperator" and simple_lvalue(t[2][0]) and t[1][0] in ("+=", "-=", "*=", "/=", "%=",
                                                                              "&=", "|=", "^=", "<<=", ">>="):
        x, e = t[2]
        return ("BinaryOperator", ("=",), (x, ("BinaryOperator", (t[1][0][:-1],), (x, e))))
    return t

def unlist(t, scalar):
    """E7: `{e}` initializing a scalar or pointer is `e` (narrowing would not compile). V24: so
    is `(e)` in a template, where clang keeps `int a(f(x))` with a dependent `f(x)` as a
    one-element ParenListExpr (outside templates it is already the plain initializer)."""
    if scalar and t[0] in ("InitListExpr", "ParenListExpr") and len(t[2]) == 1:
        return t[2][0]
    return t

def norm_var(node, ctx, may_number=True):
    ty = qtype(node.get("type"))
    sp = scalar_or_pointer(ty)
    inner = node.get("inner", [])
    # E17 (V22): `topstack::GrowBuf<T> x(std::move(y));` and `... x = std::move(y);` pick
    # the same (non-explicit) move constructor, so the two spellings mean the same
    moved = (re.match(r"topstack::GrowBuf<", ty or "") is not None and len(inner) == 1
             and inner[0].get("kind") in ("CXXConstructExpr", "ExprWithCleanups") and node.get("init") in ("c", "call"))
    attrs = (node.get("name"), strip_const(ty) if sp else ty,
             None if sp or moved else node.get("init"),          # E7, E17
             node.get("storageClass"), None if sp else node.get("constexpr"))
    init = tuple(unlist(norm_expr(c, ctx), sp) for c in node.get("inner", []))
    pos = ctx.declare(node) if may_number else None
    return ("VarDecl", attrs + (pos,), init)

def _norm_stmt(node, ctx, body=False):
    """A statement as a tuple, or None for an empty statement."""
    k = node.get("kind")
    if k is None:                                        # an absent child, e.g. a for without init
        return ("Absent", (), ())
    if k == "NullStmt":
        return None
    if k == "CompoundStmt" or body:
        # a body with or without braces is a block (E3); islands are found in blocks
        items = norm_block(node.get("inner", []) if k == "CompoundStmt" else [node], ctx)
        if body and len(items) == 1 and items[0][0] not in ("DeclStmt", "ISLAND"):
            return items[0]
        return ("CompoundStmt", (), tuple(items))
    if k in TRANSPARENT:
        return norm_stmt(node["inner"][0], ctx, body)
    if k == "DeclStmt":
        return ("DeclStmt", (), tuple(norm_var(c, ctx) for c in node.get("inner", [])))
    if k == "IfStmt":
        inner = node.get("inner", [])
        if node.get("hasInit") or node.get("hasVar") or node.get("isConstexpr") or node.get("isConsteval"):
            raise Mismatch("if with an initializer, a declaration or constexpr")
        cond = norm_expr(inner[0], ctx)
        then = norm_stmt(inner[1], ctx, body=True)
        els = norm_stmt(inner[2], ctx, body=True) if node.get("hasElse") else None
        if els == ("CompoundStmt", (), ()): els = None          # E3: empty else
        return ("IfStmt", (), (cond, then, els))
    if k == "ForStmt":
        init, cv, cond, inc, bd = (node.get("inner", []) + [{}] * 5)[:5]
        t_init = norm_stmt(init, ctx)
        t_cond = norm_expr(cond, ctx) if cond.get("kind") else None
        t_inc = discarded(norm_expr(inc, ctx)) if inc.get("kind") else None
        return ("ForStmt", (), (t_init, ("Absent", (), ()) if not cv.get("kind") else norm_stmt(cv, ctx),
                                t_cond, t_inc, norm_stmt(bd, ctx, body=True)))
    if k == "WhileStmt":
        inner = node.get("inner", [])
        if node.get("hasVar"): raise Mismatch("while with a declaration")
        return ("WhileStmt", (), (norm_expr(inner[0], ctx), norm_stmt(inner[1], ctx, body=True)))
    if k == "ReturnStmt":
        return ("ReturnStmt", (), tuple(norm_expr(c, ctx) for c in node.get("inner", [])))
    if k in ("BreakStmt", "ContinueStmt"):
        return (k, (), ())
    if k == "CXXForRangeStmt":                                              # V21
        inner = node.get("inner", [])
        if not inner: raise Mismatch("range for form")
        return (k, (), tuple(norm_stmt(c, ctx) if c.get("kind") else ("Absent", (), ()) for c in inner[:-1])
                       + (norm_stmt(inner[-1], ctx, body=True),))
    if k.endswith("Expr") or k.endswith("Operator"):
        return discarded(norm_expr(node, ctx))
    return (k, (), tuple(norm_stmt(c, ctx) for c in node.get("inner", [])))

def is_island_call(node, name="__ts_island"):
    n = skip(node)
    if n.get("kind") != "CallExpr": return None
    callee = skip(n["inner"][0])
    if callee.get("referencedDecl", {}).get("name") != name: return None
    return n

def norm_block(children, ctx):
    out = []; i = 0
    while i < len(children):
        c = children[i]
        if ctx.side == "can" and (call := is_island_call(c)) is not None:
            k = int(skip(call["inner"][1])["value"]); i += 1
            decls, outs = [], []
            while i < len(children):
                d = children[i]
                if d.get("kind") == "DeclStmt" and len(d.get("inner", [])) == 1 and \
                        is_island_call(d["inner"][0].get("inner", [{}])[-1], "__ts_island_v") is not None:
                    v = d["inner"][0]; decls.append(v["name"]); ctx.declare(v); i += 1
                elif d.get("kind") == "BinaryOperator" and d.get("opcode") == "=" and \
                        is_island_call(d["inner"][1], "__ts_island_v") is not None:
                    outs.append(norm_expr(d["inner"][0], ctx)[1][1]); i += 1
                else:
                    break
            if k in ctx.islands:
                raise Mismatch(f"duplicate canonical island {k}")
            ctx.islands[k] = (tuple(decls), tuple(outs))
            out.append(("ISLAND", (k, tuple(decls), tuple(outs)), ()))
            continue
        if ctx.side == "src":
            off = c.get("range", {}).get("begin", {}).get("offset")
            k = next((k for k, (b, e) in ctx.spans.items() if off is not None and b <= off < e), None)
            if k is not None:
                run = []
                while i < len(children):
                    o2 = children[i].get("range", {}).get("begin", {}).get("offset")
                    if o2 is None or not (ctx.spans[k][0] <= o2 < ctx.spans[k][1]): break
                    run.append(children[i]); i += 1
                if ctx.verified_runs is not None:
                    starts = tuple(stmt["range"]["begin"]["offset"] for stmt in run)
                    if ctx.verified_runs.pop(k, None) != starts:
                        raise Mismatch(f"island {k} does not match the verified statement run")
                out.append(island(k, run, ctx))
                continue
        t = norm_stmt(c, ctx)
        if t is not None: out.append(t)
        i += 1
    return out

# ------------------------------------------------------------------ islands
def island(k, run, ctx):
    if k not in ctx.islands:
        raise Mismatch(f"island {k} is not in the canonical text")
    decls, outs = ctx.islands[k]
    slice_ids = dict(ctx.num)                      # declarations visible before the island
    out_ids = {i for i, pos in slice_ids.items() if pos in outs}
    own = []                                       # the declared d, at the island's top level
    for st in run:
        if st.get("kind") == "DeclStmt":
            for v in st.get("inner", []):
                if v.get("name") in decls:
                    if strip_const(qtype(v.get("type"))) != "int" or qtype(v.get("type")) != "int":
                        raise Mismatch(f"island {k}: {v.get('name')} must be declared as int")
                    own.append(v)
    if [v["name"] for v in own] != list(decls):
        raise Mismatch(f"island {k}: declares {[v['name'] for v in own]}, the canonical text {list(decls)}")
    own_ids = {v["id"] for v in own}
    tracked = set(slice_ids) | own_ids
    # a by-reference int parameter is the caller's int: reading and assigning it whole is
    # what the model's havoc of the (renamed) caller variable describes
    types = {i: re.sub(r" &$", "", t) if t else t for i, t in ctx.types.items()}
    types.update({v["id"]: qtype(v.get("type")) for v in own})

    def bad(why): raise Mismatch(f"island {k} is not confined: {why}")

    def walk(node, parents, loops):
        kd = node.get("kind")
        if kd is None: return
        if kd in JUMPS_OUT: bad(f"{kd}")
        if kd in ("BreakStmt", "ContinueStmt") and not loops: bad(f"{kd} out of the island")
        if kd == "LambdaExpr" and any(n.get("kind") == "DeclRefExpr" and n.get("referencedDecl", {}).get("id") in tracked
                                      for n in iter_nodes(node)):
            bad("a lambda names a variable of the TopStack code")
        for key in ("type", "argType", "ctorType"):
            ty = qtype(node.get(key))
            if ty and mentions(ty, ctx): bad(f"type {ty}")
        rd = node.get("referencedDecl") or node.get("referencedMemberDecl")
        if isinstance(rd, dict):
            ty = qtype(rd.get("type"))
            if ty and mentions(ty, ctx): bad(f"type {ty}")
            if rd.get("name") in ctx.helpers and rd.get("kind") in ("FunctionDecl", "CXXMethodDecl", "VarDecl"):
                bad(f"names certified {rd.get('name')}")
            if rd.get("name") in ("setjmp", "longjmp", "_setjmp", "sigsetjmp", "siglongjmp",
                                  "__builtin_setjmp", "__builtin_longjmp"):
                bad("setjmp/longjmp")
        if kd == "DeclRefExpr" and isinstance(rd, dict) and rd.get("id") in tracked:
            ty = types.get(rd["id"])
            p = next((q for q in reversed(parents) if q.get("kind") not in ("ParenExpr",)), {})
            first = p.get("inner", [None])[0] if p.get("inner") else None
            is_lhs = first is not None and skip_parens(first) is node
            if p.get("kind") == "ImplicitCastExpr" and p.get("castKind") == "LValueToRValue" \
                    and ty is not None and SCALAR.match(ty):
                pass                                                  # read an int or char
            elif ((p.get("kind") == "BinaryOperator" and p.get("opcode") == "=" and is_lhs)
                  or (p.get("kind") == "CompoundAssignOperator" and is_lhs)
                  or (p.get("kind") == "UnaryOperator" and p.get("opcode") in ("++", "--"))):
                if not (rd["id"] in out_ids or rd["id"] in own_ids) or ty != "int":
                    bad(f"writes {rd.get('name')}, which it does not declare as assigned")
            else:
                bad(f"uses {rd.get('name')} other than as a value or a whole assignment (no address, reference or lambda capture)")
        lp = loops or kd in LOOPS or kd == "SwitchStmt"
        for c in node.get("inner", []):
            walk(c, parents + [node], lp)

    for st in run:
        walk(st, [], False)
    for v in own:
        ctx.declare(v)
    return ("ISLAND", (k, decls, outs), ())

def skip_parens(n):
    while n.get("kind") == "ParenExpr": n = n["inner"][0]
    return n

def iter_nodes(n):
    yield n
    for c in n.get("inner", []):
        yield from iter_nodes(c)

def mentions(ty, ctx):
    if "topstack::" in ty: return True
    return any(re.search(r"\b" + re.escape(s) + r"\b", ty) for s in ctx.objects)

# ------------------------------------------------------------------ declarations
FUNC_KINDS = ("FunctionDecl", "CXXMethodDecl", "CXXConstructorDecl", "CXXDestructorDecl")

def norm_function(node, ctx):
    k = node.get("kind")
    ty = qtype(node.get("type")) or ""
    void = k in ("CXXConstructorDecl", "CXXDestructorDecl") or ty.startswith("void ")
    params, body, inits = [], None, []
    for c in node.get("inner", []):
        if c.get("kind") == "ParmVarDecl":
            pty = qtype(c.get("type"))
            params.append(("Param", (c.get("name"), strip_const(pty) if scalar_or_pointer(pty) else pty, ctx.declare(c)), ()))
        elif c.get("kind") == "CompoundStmt":
            body = c
        elif c.get("kind") == "CXXCtorInitializer":
            # members initialized from their default values (implicit) or a written list
            inits.append(("Init", (c.get("anyInit", {}).get("name"),),
                          tuple(norm_expr(x, ctx) for x in c.get("inner", []))))
        else:          # attributes and anything else could change what the body means
            raise Mismatch(f"{node.get('name')}: {c.get('kind')} is not in the subset")
    if body is None: raise Mismatch(f"{node.get('name')} has no body")
    items = norm_block(body.get("inner", []), ctx)
    if void and items and items[-1] == ("ReturnStmt", (), ()):         # E6
        items = items[:-1]
    sig = re.sub(r"\s+", " ", ty)
    # V26: whether it is virtual (a vtable pointer changes the struct's layout and calls)
    return ("Function", (k, node.get("name"), sig, tuple(sorted(x for x in ("constexpr", "inline") if node.get(x) and k == "FunctionDecl")),
                         bool(node.get("virtual")), bool(node.get("pure"))),
            (tuple(params), tuple(inits), tuple(items)))

def norm_record(node, ctx_args):
    members = []
    for c in node.get("inner", []):
        if c.get("isImplicit") or c.get("kind") == "AccessSpecDecl":        # E8
            continue
        if c.get("kind") == "FieldDecl":
            fty = qtype(c.get("type"))
            members.append(("Field", (c.get("name"), fty),
                            tuple(unlist(norm_expr(x, Ctx("x")), scalar_or_pointer(fty)) for x in c.get("inner", []))))
        elif c.get("kind") in FUNC_KINDS:
            members.append(norm_function(c, Ctx(*ctx_args)))
        else:
            raise Mismatch(f"struct member {c.get('kind')}")
    # V26: the base structs, with their access and virtuality (they decide the fields and
    # the layout)
    bases = tuple((b.get("access"), b.get("writtenAccess"), qtype(b.get("type")), bool(b.get("isVirtual")))
                  for b in node.get("bases", []))
    return ("Record", (node.get("name"), bases), tuple(members))

def first_difference(a, b, path="decl"):
    """The deepest place where the two trees differ."""
    if a == b: return None
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y: return first_difference(x, y, f"{path}/{i}")
    return f"{path}: source {short(a)} vs canonical {short(b)}"

def short(t, n=160):
    s = repr(t); return s if len(s) <= n else s[:n] + "..."

def diff_offset(a, b):
    """The source offset of the deepest recorded subtree on the path where a and b differ."""
    best = _WHERE.get(id(a))
    while a != b and isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
        nxt = next(((x, y) for x, y in zip(a, b) if x != y), None)
        if nxt is None: break
        a, b = nxt
        best = _WHERE.get(id(a), best)
    return best

def norm_template(node, ctx):
    """V21: a function template: its parameters (E16: class or typename) and its pattern.
    The instantiations clang lists are made from the pattern, so they are not compared."""
    params, pattern = [], None
    for c in node.get("inner", []):
        kd = c.get("kind")
        if kd == "TemplateTypeParmDecl":
            if c.get("inner"): raise Mismatch("a default template argument")
            params.append(("TParam", ("type", c.get("name"), c.get("index")), ()))
        elif kd == "NonTypeTemplateParmDecl":
            if c.get("inner"): raise Mismatch("a default template argument")
            params.append(("TParam", ("value", c.get("name"), qtype(c.get("type"))), ()))
        elif kd == "FunctionDecl":
            if any(g.get("kind") == "TemplateArgument" for g in c.get("inner", [])):
                continue                                    # an instantiation
            if pattern is not None: raise Mismatch("two template patterns")
            pattern = c
        else:
            raise Mismatch(f"template member {kd}")
    if pattern is None: raise Mismatch("template without a body")
    return ("Template", (), (tuple(params), norm_function(pattern, ctx)))

def norm_class_template(node, ctx_args):
    """V24: a struct template: its parameters and its pattern. Its specializations
    (ClassTemplateSpecializationDecl) are made from the pattern, so they are not compared;
    certify.py rejects an explicit or partial specialization written anywhere."""
    params, pattern = [], None
    for c in node.get("inner", []):
        kd = c.get("kind")
        if kd == "TemplateTypeParmDecl":
            if c.get("inner"): raise Mismatch("a default template argument")
            params.append(("TParam", ("type", c.get("name"), c.get("index")), ()))
        elif kd == "NonTypeTemplateParmDecl":
            if c.get("inner"): raise Mismatch("a default template argument")
            params.append(("TParam", ("value", c.get("name"), qtype(c.get("type"))), ()))
        elif kd == "CXXRecordDecl":
            if pattern is not None: raise Mismatch("two template patterns")
            pattern = c
        elif kd == "ClassTemplateSpecializationDecl":
            continue                                        # an instantiation
        else:
            raise Mismatch(f"template member {kd}")
    if pattern is None or not pattern.get("completeDefinition"): raise Mismatch("template without a body")
    return ("ClassTemplate", (), (tuple(params), norm_record(pattern, ctx_args)))

def norm_global(node, ctx):
    """V21: a global variable: its exact type, storage class, constexpr and initializer."""
    if node.get("kind") != "VarDecl": raise Mismatch("global form")
    return ("Global", (node.get("name"), qtype(node.get("type")), node.get("storageClass"),
                       bool(node.get("constexpr")), node.get("init")),
            tuple(norm_expr(c, ctx) for c in node.get("inner", [])))

def compare(src, can, spans, helpers, objects, *, verified_runs=None):
    """Raise Mismatch unless the source declaration means the canonical one."""
    _WHERE.clear()
    if can.get("kind") == "FunctionTemplateDecl":
        cc = Ctx("can", helpers=helpers, objects=objects)
        a = norm_template(can, cc)
        b = norm_template(src, Ctx("src", cc.islands, spans, helpers, objects, verified_runs))
        if a != b:
            off = diff_offset(b, a)
            raise Mismatch((f"@{off} " if off is not None else "") + (first_difference(b, a) or "differ"))
        return
    if can.get("kind") == "ClassTemplateDecl":                                           # V24
        c_islands = {}
        a = norm_class_template(can, ("can", c_islands, None, helpers, objects))
        b = norm_class_template(src, ("src", c_islands, spans, helpers, objects, verified_runs))
        if a != b:
            off = diff_offset(b, a)
            raise Mismatch((f"@{off} " if off is not None else "") + (first_difference(b, a) or "differ"))
        return
    if can.get("kind") == "VarDecl":
        a = norm_global(can, Ctx("can")); b = norm_global(src, Ctx("src"))
        if a != b:
            raise Mismatch(first_difference(b, a) or "differ")
        return
    if can.get("kind") == "CXXRecordDecl":
        c_islands = {}
        a = norm_record(can, ("can", c_islands, None, helpers, objects))
        b = norm_record(src, ("src", c_islands, spans, helpers, objects, verified_runs))
    else:
        cc = Ctx("can", helpers=helpers, objects=objects)
        a = norm_function(can, cc)
        b = norm_function(src, Ctx("src", cc.islands, spans, helpers, objects, verified_runs))
    if a != b:
        off = diff_offset(b, a)
        raise Mismatch((f"@{off} " if off is not None else "") + (first_difference(b, a) or "differ"))

def template_args(path, args, names):
    """E14 (V21): for each named top-level declaration of [path], the template arguments of
    the specializations its calls name, in order (libclang; the JSON dump does not show
    them)."""
    import clang.cindex as cl
    K = cl.CursorKind
    tu = cl.Index.create().parse(str(path), args=list(args))
    errs = [str(x) for x in tu.diagnostics if x.severity >= cl.Diagnostic.Error]
    if errs:                     # fail closed: an incomplete parse would show no calls at all
        raise Mismatch("E14 parse: " + "; ".join(errs[:2]))
    out = {}
    # the function templates of this file: every mention of one in a definition must be a
    # reference libclang resolved to a specialization (fail closed: a reference it dropped
    # would compare equal on both sides)
    tnames = {c.spelling for c in tu.cursor.walk_preorder()
              if c.kind == K.FUNCTION_TEMPLATE and c.location.file is not None and c.location.file.name == str(path)}
    import ctypes
    raw_kind = ctypes.CDLL(cl.conf.lib._name).clang_Cursor_getTemplateArgumentKind
    raw_kind.argtypes = [cl.Cursor, ctypes.c_uint]; raw_kind.restype = ctypes.c_int
    def targ_ty(r, i, lams):
        t = re.sub(r"\blong long\b", "long", r.get_template_argument_type(i).get_canonical().spelling)
        # V24: a lambda's type is named by its place in the file, which differs between the
        # two texts: it is the lambda that initializes the variable of that name in this
        # definition (fail closed: any other lambda type keeps its place, and differs)
        return ("lambda", lams[t]) if t in lams else t
    def spec(r, lams):
        # the raw kind number: the Python bindings raise on kinds they do not know (8, a pack)
        # (long and long long are one 64-bit type here, as the comparator treats int64_t)
        return (r.spelling, tuple((raw_kind(r, i), targ_ty(r, i, lams), r.get_template_argument_value(i))
                                  for i in range(r.get_num_template_arguments())))
    def lam_vars(top):
        """V24: the lambda types of a definition's variables `auto v = [...](...) {...};`."""
        out, seen = {}, []
        for x in top.walk_preorder():
            if x.kind == K.VAR_DECL and x.type.get_canonical().spelling.startswith("(lambda at ") \
                    and any(y.kind == K.LAMBDA_EXPR and y.type.get_canonical().spelling == x.type.get_canonical().spelling
                            for y in x.walk_preorder()):
                seen.append(x.spelling); out[x.type.get_canonical().spelling] = x.spelling
        if len(seen) != len(set(seen)):
            raise Mismatch(f"E14: {top.spelling}: two lambda variables of one name")
        return out
    for top in tu.cursor.walk_preorder():
        if top.spelling in names and (top.kind in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE, K.STRUCT_DECL, K.CLASS_DECL,
                                                   K.CLASS_TEMPLATE)
                                      or (top.kind == K.VAR_DECL and top.semantic_parent is not None
                                          and top.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE))) \
                and top.location.file is not None and top.location.file.name == str(path) and top.is_definition() \
                and top.spelling not in out:
            calls = []
            lams = lam_vars(top)
            for x in top.walk_preorder():
                if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL \
                        and x.referenced.get_num_template_arguments() > 0:
                    calls.append(spec(x.referenced, lams))
            if top.kind != K.FUNCTION_TEMPLATE and tnames:
                toks = sum(1 for t in top.get_tokens() if t.kind == cl.TokenKind.IDENTIFIER and t.spelling in tnames)
                refs = [x.referenced for x in top.walk_preorder()
                        if x.kind == K.DECL_REF_EXPR and x.spelling in tnames]
                if len(refs) != toks or any(r is None or r.kind != K.FUNCTION_DECL or r.get_num_template_arguments() == 0
                                            for r in refs):
                    raise Mismatch(f"E14: {top.spelling}: {toks} mentions of a template, {len(refs)} resolved")
                calls.append(("refs", tuple(spec(r, lams) for r in refs)))
            out[top.spelling] = calls
    missing = [n for n in names if n not in out]
    if missing:                  # fail closed: a definition libclang did not show has no calls to compare
        raise Mismatch("E14: no definition found for " + ", ".join(missing[:3]))
    return out

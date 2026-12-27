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
  E23 (V50) in a brace list `T{a}` of a plain struct, a field left out is the default its
      declaration gives it in the struct's definition, which must be a literal (a number,
      character or bool, possibly negated): C++ initializes a left-out field from its
      default member initializer, and a literal means the same in any place
  E20 (V31) `__restrict` on a function's or method's parameter of type
      `topstack::GrowBuf<T>&` or `topstack::SlotPool<T>&` (const or not), in the parameter
      and in the function's type wherever it is named: a certified function that has such a
      parameter is a helper or method (roots take only values) of internal linkage, every
      function that calls it is certified, and the checker's alias_free refuses a call that
      passes one variable to two reference parameters, an object with one of its fields, or
      a global the callee also names; certified pointers point only at buffer elements, never
      at a buffer or pool object; so during the call that object is reached only through
      that parameter, which is what `__restrict` promises. Elsewhere `__restrict` mismatches
  E21 (V35) a free function overloaded in the certified file: the IR names its overloads
      f@1, f@2, ... and the trusted C++ printer writes f@k as `f/*@k*/` at its definition
      and at every call; the comment is not in the AST. set_overloads() requires every
      canonical definition of such a name to carry a mark, all marks and all types to
      differ; then each reference to f in the canonical text must carry the mark of the
      definition clang resolved it to (named by its type, which overloads never share). So
      the function the Coq checker analysed at each call is the one C++ calls there; the
      user's AST equals the canonical one as everywhere else, the reference's type included
  E22 (V37) a method overloaded in a certified struct: the IR names its overloads m@1,
      m@2, ... and the printer writes `m/*@k*/` at its definition and at every call.
      set_method_overloads() requires every canonical definition of such a name in the
      struct to carry a mark, all marks and all parameter-type lists to differ; then each
      canonical call of such a method must carry a mark whose overload's parameter types
      are exactly the types of the arguments as clang passes them (prvalues of the
      parameter type, or lvalues of the referred type for a reference parameter). Clang's
      choice also fits its arguments that way, and no other overload has those parameter
      types, so the call goes to the marked overload. A call of an unoverloaded method
      carries no mark. The user's AST equals the canonical one as everywhere else
  E25 (V48) an overloaded function template: the IR names the overloads of a template g
      g@1, g@2, ... and the printer writes g@k as `g/*@k*/` at its definition and at every
      call (`g/*@k*/<A>(...)`). certify.py accepts overloads of a template only when each
      takes a different number of parameters, none has a default argument or a parameter
      pack, and no plain function shares the name: then C++ can call g with n arguments
      only through the overload that takes n parameters. tkey() names each template by
      (name, parameter count); E14 and E23 key the calls they list by it, on both sides, and
      tmpl_marks() requires, in the canonical text, the overloads of each name to have
      different parameter counts and each its own mark, a name defined once to carry no
      mark, and every call of a template (resolved or left to an instance) to carry the
      mark of the definition with as many parameters as the call has arguments. So the
      template the checker analysed at each call is the one C++ calls there. The source
      definition the IR named g@k is compared with the canonical `g/*@k*/` (found by line).
      E21's marks for plain functions skip a reference to a template's instance
      (foundReferencedDecl is the FunctionTemplateDecl), which E14 covers
  E26 (V56) `NULL`, which GCC and clang define as `__null`, is `nullptr` where C++
      converts it to a pointer (an ImplicitCastExpr NullToPointer over a GNUNullExpr):
      both are null pointer constants, and converting either to a pointer type gives
      that type's null pointer value ([conv.ptr]). `NULL` anywhere else is compared as
      written, and the canonical text never writes it
  E23 (V39) inside a function template, a call `g(a, ...)` of another function template g of
      the file is left unresolved by clang, and the AST comparison does not see template
      arguments written on it. dep_template_calls() lists, on each side, the arguments of
      every such call in order: those written on it (`g<F>(...)`, as the canonical text
      always writes them), or else those C++ deduces, worked out only in this form: each
      type parameter P of g is the type of the argument passed to g's first parameter
      declared `P` or `P&`, and that argument is a variable or parameter declared with type
      Q or Q& (no const), Q a type parameter of the enclosing template or a number type. C++
      deduces P = Q there (a reference parameter keeps Q; a value parameter drops only
      top-level const and volatile, which no Q here has). Any other call of this kind fails
      the check. The two lists must be equal, so the user's call names the instance the
      canonical text names. (V44) A call may also write only its first arguments
      (`g<F>(a, b)`): the rest are deduced as above, one for each remaining parameter, which
      must be a type parameter without a default; C++ deduces a parameter after the written
      ones the same way, since a written parameter takes part in no deduction.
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
    if defs[0].get("kind") == "ClassTemplateDecl":                                       # E24 (V45)
        defs[0] = dict(defs[0], __outside=outside_members(p.stdout, path))
    return defs[0]

def outside_members(text, path):
    """E24 (V45): the members of a struct template defined outside it in [path]: each
    top-level method, constructor or destructor definition with a body, by the id of the
    declaration inside the struct that it completes (its previousDecl). certify.py accepts
    such a definition only under a header with the template's own parameters, not as a
    member specialization."""
    out, last = {}, None
    for o in _objects(text):
        loc = o.get("loc", {})
        f = loc.get("file", last)
        if o.get("kind") in FUNC_KINDS and f == str(path) and "includedFrom" not in loc and o.get("previousDecl") \
                and any(c.get("kind") == "CompoundStmt" for c in o.get("inner", [])):
            if o["previousDecl"] in out: raise Mismatch(f"{o.get('name')} is defined twice")
            out[o["previousDecl"]] = o
        for l in _locs(o):
            if "file" in l: last = l["file"]
    return out

def decl_asts(jobs, includes=(), workdir=None):
    """jobs: list of (path, args, name, kinds, line) -> list of ASTs, in parallel."""
    pch = None
    if not jobs: return []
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

# E20 (V31): `__restrict` right after a GrowBuf or SlotPool reference
RESTRICT_BUF = re.compile(r"(topstack::(?:GrowBuf|SlotPool)<[^()]*?> &)__restrict\b")

def qtype(t):
    if not t: return None
    q = t.get("desugaredQualType") or t.get("qualType")
    if not q: return q
    if "(" in q:                                                        # E20: a function's type
        q = RESTRICT_BUF.sub(r"\1", q)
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
        self.fdefaults = FIELD_DEFAULTS if side == "src" else None   # V50 (E23)

    def declare(self, node):
        self.num[node.get("id")] = self.n; self.types[node.get("id")] = qtype(node.get("type")); self.n += 1
        return self.n - 1

# E19 (V25): the default arguments of the user's certified functions, by (name, type): per
# parameter, its default (a literal, normalized) or None. Set by set_defaults() from the
# user's own definitions before the comparisons.
DEFAULTS: dict = {}
# E23 (V50): the user's structs' field defaults, by struct name: per field, its default (a
# literal) or None. Set by set_defaults() from the user's own struct definitions.
FIELD_DEFAULTS: dict = {}

# E21 (V35): the overload marks of the canonical text
OVERLOADS: dict = {}          # function name -> {its type -> mark}
CANON = [b""]                 # the canonical text's bytes
OVERLOAD_MARK = re.compile(rb"/\*@(\d+)\*/")

def _mark_after(node, name):
    # a declaration's loc, or an expression's range begin, is where its name is written
    where = node.get("loc") if node.get("kind") in ("FunctionDecl", "CXXMethodDecl") else (node.get("range") or {}).get("begin")
    off = where.get("offset") if isinstance(where, dict) else None
    if not isinstance(off, int) or not isinstance(name, str): return None
    end = off + len(name.encode())
    if CANON[0][off:end] != name.encode(): return None
    m = OVERLOAD_MARK.match(CANON[0], end)
    return m[1].decode() if m else None

def set_overloads(canon, can_fns):
    """E21: from the canonical definitions of the certified free functions, the mark of each
    overload of each name more than one of them has (or that carries a mark)."""
    CANON[0] = canon; OVERLOADS.clear()
    by_name = {}
    for d in can_fns:
        if d.get("kind") != "FunctionDecl": continue
        by_name.setdefault(d.get("name"), []).append((qtype(d.get("type")), _mark_after(d, d.get("name"))))
    for n, ds in by_name.items():
        marks = [m for _, m in ds]
        if len(ds) > 1 or any(m is not None for m in marks):
            if None in marks or len(set(marks)) != len(ds) or len({t for t, _ in ds}) != len(ds):
                raise Mismatch(f"the overloads of {n} are not each marked once in the canonical text")
            OVERLOADS[n] = dict(ds)

def overload_ok(node, rd, ctx):
    """E21: a canonical reference to an overloaded function names the overload the IR means."""
    if ctx.side != "can" or rd.get("kind") != "FunctionDecl": return True
    if (node.get("foundReferencedDecl") or {}).get("kind") == "FunctionTemplateDecl":    # E25 (V48): E14 checks it
        return True
    n = rd.get("name"); m = _mark_after(node, n)
    if n not in OVERLOADS: return m is None
    return m is not None and OVERLOADS[n].get(qtype(rd.get("type"))) == m

# E22 (V37): the overload marks of the methods of the canonical structs
METHODS: dict = {}            # (struct name, method name) -> {mark -> its parameter types}

def _record(t):
    """The struct a member call's object is of: its type without const, & or *, or a namespace."""
    q = (qtype(t) or "").replace("const ", "").rstrip(" &*").strip()
    return q.rsplit("::", 1)[-1]

def set_method_overloads(can_structs):
    """E22: from the canonical struct definitions (CANON set by set_overloads), the mark and the
    parameter types of each overload of each method name more than one method of a struct has."""
    METHODS.clear()
    for d in can_structs:
        if d.get("kind") != "CXXRecordDecl": continue
        by_name = {}
        for m in d.get("inner", []):
            if m.get("kind") != "CXXMethodDecl" or m.get("isImplicit"): continue
            ps = tuple(qtype(p.get("type")) for p in m.get("inner", []) if p.get("kind") == "ParmVarDecl")
            by_name.setdefault(m.get("name"), []).append((ps, _mark_after(m, m.get("name"))))
        for n, ms in by_name.items():
            marks = [k for _, k in ms]
            if len(ms) > 1 or any(k is not None for k in marks):
                if None in marks or len(set(marks)) != len(ms) or len({ps for ps, _ in ms}) != len(ms):
                    raise Mismatch(f"the overloads of {d.get('name')}::{n} are not each marked once in the canonical text")
                METHODS[(d.get("name"), n)] = {k: ps for ps, k in ms}

def _arg_fits(a, p):
    """E22: an argument as clang passed it (implicit conversions included) has the type the
    parameter p asks for: a prvalue of type p, or for a reference parameter an lvalue of the
    type it refers to."""
    if p is None: return False
    if p.endswith("&"):
        return a.get("valueCategory") == "lvalue" and qtype(a.get("type")) == p[:-1].strip()
    return a.get("valueCategory") == "prvalue" and qtype(a.get("type")) == p

def method_overload_ok(node, ctx):
    """E22: in the canonical text, a call of an overloaded method carries the mark of the
    overload the IR means, and every argument has the type of that overload's parameter, so
    (no two overloads having the same parameter types) clang called that overload; a call of
    any other method carries no mark."""
    if ctx.side != "can": return True
    inner = node.get("inner", [])
    me = skip_parens(inner[0]) if inner else {}
    if me.get("kind") != "MemberExpr" or not me.get("inner"): return True
    name = me.get("name"); end = ((me.get("range") or {}).get("end") or {}).get("offset")
    mark = None
    if isinstance(end, int) and isinstance(name, str) and CANON[0][end:end + len(name.encode())] == name.encode():
        m = OVERLOAD_MARK.match(CANON[0], end + len(name.encode()))
        mark = m[1].decode() if m else None
    key = (_record(me["inner"][0].get("type")), name)
    if key not in METHODS: return mark is None
    ps = METHODS[key].get(mark)
    args = inner[1:]
    return ps is not None and len(ps) == len(args) and all(_arg_fits(a, p) for a, p in zip(args, ps))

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
    DEFAULTS.clear(); FIELD_DEFAULTS.clear()
    seen = set()
    for a in src_asts:                                                   # E23 (V50)
        if a is None or a.get("kind") != "CXXRecordDecl" or not a.get("name"): continue
        fs = []
        for c in a.get("inner", []):
            if c.get("kind") != "FieldDecl": continue
            lit = literal_default(c["inner"][0]) if c.get("hasInClassInitializer") and c.get("inner") else None
            fs.append(c["inner"][0] if lit is not None else None)
        nm = a["name"]
        if nm in seen: FIELD_DEFAULTS[nm] = None                         # two structs of one name: no defaults
        else: FIELD_DEFAULTS[nm] = fs
        seen.add(nm)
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

def null_to_pointer(node):
    """E26 (V56): `NULL` (GNU `__null`) where C++ converts it to a pointer."""
    while node.get("kind") in TRANSPARENT: node = node["inner"][0]
    if node.get("kind") != "ImplicitCastExpr" or node.get("castKind") != "NullToPointer": return False
    inner = node["inner"][0]
    while inner.get("kind") in TRANSPARENT: inner = inner["inner"][0]
    return inner.get("kind") == "GNUNullExpr"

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
    if null_to_pointer(node): return ("CXXNullPtrLiteralExpr", (), ())       # E26 (V56)
    node = skip(node)
    k = node.get("kind"); inner = node.get("inner", [])
    qt = re.sub(r"^(struct |class )", "", qtype(node.get("type")) or "") if k == "InitListExpr" else ""
    if k == "InitListExpr" and ctx.fdefaults is not None and "<" not in qt \
            and ctx.fdefaults.get(qt.split("::")[-1]) is not None \
            and any(c.get("kind") == "CXXDefaultInitExpr" for c in inner):
        # E23 (V50); a template instance, or two structs of one name, is compared as written
        fs = ctx.fdefaults[qt.split("::")[-1]]
        filled = []
        for j, c in enumerate(inner):
            if c.get("kind") == "CXXDefaultInitExpr":
                if not fs or j >= len(fs) or fs[j] is None:
                    raise Mismatch("a left-out field whose default is not a literal in the struct's definition")
                filled.append(fs[j])
            else: filled.append(c)
        return _norm_expr(dict(node, inner=filled), ctx)
    if k == "ImplicitCastExpr":                         # PointerToBoolean (E2)
        return ("BinaryOperator", ("!=",), (norm_expr(inner[0], ctx), ("CXXNullPtrLiteralExpr", (), ())))
    if k == "DeclRefExpr":
        rd = node.get("referencedDecl", {})
        if rd.get("id") in ctx.num:
            return ("DeclRefExpr", ("local", ctx.num[rd["id"]]), ())
        if not overload_ok(node, rd, ctx):                                          # E21 (V35)
            raise Mismatch(f"a call of {rd.get('name')} resolves to another overload than the one checked")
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
    if k == "CXXMemberCallExpr" and not method_overload_ok(node, ctx):                   # E22 (V37)
        raise Mismatch("a method call resolves to another overload than the one checked")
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
# V70, V76: what ordinary code may assign: any scalar (IIsland in Surface.v takes a float, a double or a char only
# where the direct proof is the one that counts)
ISLAND_WRITES = ("int", "unsigned int", "long", "unsigned long", "float", "double",       # (qtype spells long long as long)
                 "bool", "char", "signed char", "unsigned char", "short", "unsigned short")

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
                if not (rd["id"] in out_ids or rd["id"] in own_ids) or ty not in ISLAND_WRITES:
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
            if pty and k in ("FunctionDecl", "CXXMethodDecl"):            # E20
                pty = RESTRICT_BUF.sub(r"\1", pty)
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
    outside = dict(node.get("__outside", {}))                                            # E24 (V45)
    if outside:
        inner = []
        for c in pattern.get("inner", []):
            if c.get("kind") in FUNC_KINDS and c.get("id") in outside \
                    and not any(g.get("kind") == "CompoundStmt" for g in c.get("inner", [])):
                c = outside.pop(c["id"])
            inner.append(c)
        pattern = dict(pattern, inner=inner)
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

def tkey(c):
    """E25 (V48): the key of a top-level definition in E14 and E23: a function template's
    name and parameter count, a function's name and parameter types (overloads never share
    them), any other declaration's name."""
    import clang.cindex as cl
    K = cl.CursorKind
    if c.kind == K.FUNCTION_TEMPLATE:
        return f"{c.spelling}/{len([k for k in c.get_children() if k.kind == K.PARM_DECL])}"
    if c.kind == K.FUNCTION_DECL:
        # long and long long are one 64-bit type here, as everywhere else in the comparator
        # (the canonical text prints int64_t parameters as long long); template_args fails
        # closed if two definitions of the file come out with the same key
        # (V95) __restrict on the parameter itself is not part of a function's type; the canonical
        # text leaves it out, and `compare` judges it
        return c.spelling + "|" + ",".join(re.sub(r"\blong long\b", "long", re.sub(r"\s*\b__restrict$", "", a.type.get_canonical().spelling))
                                           for a in c.get_arguments())
    return c.spelling

MARK_AT = re.compile(rb"\s*/\*@(\d+)\*/")

def _mark_at(data, off, name):
    """E25: the overload mark written right after [name] at byte [off] of [data], or None."""
    if data[off:off + len(name.encode())] != name.encode(): raise Mismatch(f"E25: {name} is not where clang says")
    m = MARK_AT.match(data, off + len(name.encode()))
    return m[1].decode() if m else None

def tmpl_marks(tu, path, canonical):
    """E25 (V48): the function templates of [path] with a body, by (name, parameter count),
    each with its overload mark (canonical text only; None in the user's text). Fails closed
    unless each name's templates take different parameter counts and, in the canonical text,
    a name defined more than once marks each definition differently and one defined once
    carries no mark."""
    import clang.cindex as cl
    K = cl.CursorKind
    data = Path(path).read_bytes()
    by = {}
    for c in tu.cursor.walk_preorder():
        if c.kind == K.FUNCTION_TEMPLATE and c.location.file is not None and c.location.file.name == str(path) \
                and c.is_definition():
            n = len([k for k in c.get_children() if k.kind == K.PARM_DECL])
            mk = _mark_at(data, c.location.offset, c.spelling) if canonical else None
            by.setdefault(c.spelling, {})
            if n in by[c.spelling]: raise Mismatch(f"E25: two definitions of the template {c.spelling} take {n} parameters")
            by[c.spelling][n] = mk
    if canonical:
        for g, d in by.items():
            ms = list(d.values())
            if (len(d) > 1 and (None in ms or len(set(ms)) != len(ms))) or (len(d) == 1 and ms != [None]):
                raise Mismatch(f"E25: the overloads of the template {g} are not each marked once in the canonical text")
    return by, data

def _std_text_print(f, path):
    """V95: is it std::operator<<(std::ostream&, const char* or char), declared outside the file?"""
    ns = f.semantic_parent
    if f.spelling != "operator<<" or ns is None or ns.spelling != "std" or ns.semantic_parent is None \
            or "TRANSLATION_UNIT" not in str(ns.semantic_parent.kind) and ns.semantic_parent.spelling != str(path) \
            or f.location.file is None or f.location.file.name == str(path): return False
    t = [a.type.get_canonical().spelling for a in f.get_arguments()]
    return len(t) == 2 and t[0] in ("std::basic_ostream<char> &", "std::basic_ostream<char, std::char_traits<char>> &") and t[1] in ("const char *", "char")


def template_args(path, args, names, canonical=False):
    """E14 (V21): for each named top-level declaration of [path] (by tkey, V48), the
    template arguments of the specializations its calls name, in order (libclang; the JSON
    dump does not show them), each with its template's parameter count (E25)."""
    import clang.cindex as cl
    K = cl.CursorKind
    tu = cl.Index.create().parse(str(path), args=list(args))
    errs = [str(x) for x in tu.diagnostics if x.severity >= cl.Diagnostic.Error]
    if errs:                     # fail closed: an incomplete parse would show no calls at all
        raise Mismatch("E14 parse: " + "; ".join(errs[:2]))
    marks, data = tmpl_marks(tu, path, canonical)                                      # E25 (V48)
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
        return (r.spelling, len(list(r.get_arguments())),                              # E25 (V48)
                tuple((raw_kind(r, i), targ_ty(r, i, lams), r.get_template_argument_value(i))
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
    # fail closed: two definitions with one key (overloads on long and long long, say) would
    # have only the first one's calls compared
    seen = {}
    for top in tu.cursor.walk_preorder():
        if top.kind in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE) and top.is_definition() \
                and top.location.file is not None and top.location.file.name == str(path) and tkey(top) in names:
            at = (top.location.line, top.location.column)
            if seen.setdefault(tkey(top), at) != at:
                raise Mismatch(f"E14: two definitions share the key {tkey(top)}")
    for top in tu.cursor.walk_preorder():
        if tkey(top) in names and (top.kind in (K.FUNCTION_DECL, K.FUNCTION_TEMPLATE, K.STRUCT_DECL, K.CLASS_DECL,
                                                   K.CLASS_TEMPLATE)
                                      or (top.kind == K.VAR_DECL and top.semantic_parent is not None
                                          and top.semantic_parent.kind in (K.TRANSLATION_UNIT, K.NAMESPACE))) \
                and top.location.file is not None and top.location.file.name == str(path) and top.is_definition() \
                and tkey(top) not in out:
            calls = []
            lams = lam_vars(top)
            for x in top.walk_preorder():
                if x.kind == K.CALL_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL \
                        and x.referenced.get_num_template_arguments() > 0:
                    # E14 (V95): `std::cout << ", "` is the library's own function on a text, whatever stands
                    # around it; the canonical text leaves such prints out, and `compare` checked that they are prints
                    if not _std_text_print(x.referenced, path): calls.append(spec(x.referenced, lams))
                # E25 (V48): a reference to an instance of a template of the file names the
                # definition taking its parameter count, and carries that definition's mark
                if x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.FUNCTION_DECL \
                        and x.referenced.get_num_template_arguments() > 0 and x.spelling in marks:
                    n = len(list(x.referenced.get_arguments()))
                    if n not in marks[x.spelling]:
                        raise Mismatch(f"E25: {top.spelling}: no definition of the template {x.spelling} takes {n} parameters")
                    if canonical and _mark_at(data, x.location.offset, x.spelling) != marks[x.spelling][n]:
                        raise Mismatch(f"E25: {top.spelling}: a call of {x.spelling} carries another overload's mark")
            if top.kind != K.FUNCTION_TEMPLATE and tnames:
                toks = sum(1 for t in top.get_tokens() if t.kind == cl.TokenKind.IDENTIFIER and t.spelling in tnames)
                refs = [x.referenced for x in top.walk_preorder()
                        if x.kind == K.DECL_REF_EXPR and x.spelling in tnames]
                if len(refs) != toks or any(r is None or r.kind != K.FUNCTION_DECL or r.get_num_template_arguments() == 0
                                            for r in refs):
                    raise Mismatch(f"E14: {top.spelling}: {toks} mentions of a template, {len(refs)} resolved")
                calls.append(("refs", tuple(spec(r, lams) for r in refs)))
            out[tkey(top)] = calls
    missing = [n for n in names if n not in out]
    if missing:                  # fail closed: a definition libclang did not show has no calls to compare
        raise Mismatch("E14: no definition found for " + ", ".join(missing[:3]))
    return out


def dep_template_calls(path, args, names, canonical=False):
    """E23 (V39): for each function template of [path] named in [names], the calls in its body
    of other function templates of the file that clang leaves unresolved, in order, each as
    (callee, arguments): the arguments written on the call, or those C++ deduces in the one
    form described in E23. Fails closed on any other form."""
    import clang.cindex as cl
    K = cl.CursorKind
    tu = cl.Index.create().parse(str(path), args=list(args))
    errs = [str(x) for x in tu.diagnostics if x.severity >= cl.Diagnostic.Error]
    if errs:
        raise Mismatch("E23 parse: " + "; ".join(errs[:2]))
    marks, data = tmpl_marks(tu, path, canonical)                                      # E25 (V48)
    def in_path(c): return c.location.file is not None and c.location.file.name == str(path)
    tmpls = {}
    for c in tu.cursor.walk_preorder():
        if c.kind == K.FUNCTION_TEMPLATE and in_path(c) and c.is_definition():
            tmpls.setdefault(c.spelling, []).append(c)
    def norm_ty(t):
        t = " ".join(t.replace("&", " ").split())
        t = re.sub(r"\blong long\b", "long", t)
        return {"unsigned": "unsigned int", "unsigned long long": "unsigned long", "signed char": "signed char",
                "short int": "short", "unsigned short int": "unsigned short", "long int": "long",
                "unsigned long int": "unsigned long"}.get(t, t)
    SCALARS = {"int", "char", "unsigned int", "long", "unsigned long", "bool", "float", "double", "signed char",
               "unsigned char", "short", "unsigned short"}
    def strip(x):
        while x.kind == K.UNEXPOSED_EXPR and len(list(x.get_children())) == 1:
            x = list(x.get_children())[0]
        return x
    def callee_name(f):
        if f.kind == K.OVERLOADED_DECL_REF: return f.spelling
        if f.kind == K.DECL_REF_EXPR:
            if f.spelling: return f.spelling
            if f.referenced is not None and f.referenced.kind == K.OVERLOADED_DECL_REF: return f.referenced.spelling
        return None
    def written_args(f):
        toks = [t.spelling for t in f.get_tokens()]
        if "<" not in toks: return None
        i = toks.index("<"); depth = 0; cur, out = [], []
        for t in toks[i + 1:]:
            if t == "<": depth += 1
            if t == ">":
                if depth == 0: break
                depth -= 1
            if t == "," and depth == 0: out.append(norm_ty(" ".join(cur))); cur = []
            else: cur.append(t)
        out.append(norm_ty(" ".join(cur)))
        return tuple(out)
    def nprm(c): return len([k for k in c.get_children() if k.kind == K.PARM_DECL])
    def the_def(top, g, call):
        """E25 (V48): the definition of g taking as many parameters as the call has arguments."""
        n = len(list(call.get_children())) - 1
        ds = [d for d in tmpls.get(g, []) if nprm(d) == n]
        if len(ds) != 1: raise Mismatch(f"E23: {top.spelling}: one definition of the template {g} takes {n} parameters")
        return ds[0]
    def deduce(top, g, call, skip=0):
        tc = the_def(top, g, call)
        kids_ = list(tc.get_children())
        tpk = [k for k in kids_ if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)]
        if skip > len(tpk): raise Mismatch(f"E23: {top.spelling}: a call of {g} writes too many template arguments")
        # V44: the first [skip] are written; C++ deduces the rest from the call's arguments
        if any(k.kind == K.TEMPLATE_NON_TYPE_PARAMETER or list(k.get_children()) for k in tpk[skip:]):
            raise Mismatch(f"E23: {top.spelling}: a call of {g} deduces value arguments, or a parameter with a default")
        tps = [k.spelling for k in tpk[skip:]]
        prms = [k for k in kids_ if k.kind == K.PARM_DECL]
        cargs = list(call.get_children())[1:]
        if len(cargs) != len(prms): raise Mismatch(f"E23: {top.spelling}: a call of {g} passes every argument")
        own = {k.spelling for k in top.get_children() if k.kind == K.TEMPLATE_TYPE_PARAMETER}
        out = []
        for p in tps:
            at = [i for i, q in enumerate(prms) if q.type.spelling.replace(" ", "") in (p, p + "&")]
            if not at: raise Mismatch(f"E23: {top.spelling}: {g}'s type parameter {p} is no parameter's type P or P&")
            a = strip(cargs[at[0]])
            if a.kind != K.DECL_REF_EXPR or a.referenced is None or a.referenced.kind not in (K.PARM_DECL, K.VAR_DECL):
                raise Mismatch(f"E23: {top.spelling}: a call of {g} passes a variable for {p}")
            d = a.referenced.type.spelling.replace(" ", "")
            d = d[:-1] if d.endswith("&") else d
            if d in own: out.append(d); continue
            if "const" in d or "volatile" in d:
                raise Mismatch(f"E23: {top.spelling}: a call of {g} passes a const variable for {p}")
            c = norm_ty(a.referenced.type.get_canonical().spelling)
            if c not in SCALARS: raise Mismatch(f"E23: {top.spelling}: a call of {g}: {p} is a type parameter or a number type")
            out.append(c)
        return tuple(out)
    out = {}
    for top in tu.cursor.walk_preorder():
        if top.kind == K.FUNCTION_TEMPLATE and in_path(top) and top.is_definition() and tkey(top) in names \
                and tkey(top) not in out:
            calls = []
            for x in top.walk_preorder():
                if x.kind != K.CALL_EXPR or x.referenced is not None: continue
                ch = list(x.get_children())
                if not ch: continue
                f = strip(ch[0])
                g = callee_name(f)
                if g is None or g not in tmpls: continue
                tc = the_def(top, g, x)                                             # E25 (V48)
                if canonical and _mark_at(data, f.location.offset, g) != marks[g][nprm(tc)]:
                    raise Mismatch(f"E25: {top.spelling}: a call of {g} carries another overload's mark")
                w = written_args(f)
                if w is None: calls.append((g, nprm(tc), deduce(top, g, x)))
                else:
                    n = len([k for k in tc.get_children() if k.kind in (K.TEMPLATE_TYPE_PARAMETER, K.TEMPLATE_NON_TYPE_PARAMETER)])
                    calls.append((g, nprm(tc), w if len(w) >= n else w + deduce(top, g, x, len(w))))
            out[tkey(top)] = calls
    return out


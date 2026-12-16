# TopStack verifier

This verifier proves that C++ code using TopStack memory (`GrowBuf`, `Scope`, `Scratch`,
`SlotPool`, `RecordBuf`, links, `SafePtr`) never faults: no out-of-range access, no use of
memory after its lifetime ends, no wrong pointer. [`MEMORY_SAFETY.md`](../MEMORY_SAFETY.md)
explains where it fits in TopStack's memory-safety story.

It works by **translation validation**:

1. An untrusted parser (`certify.py`) turns your C++ into a small surface language.
2. A checker written and proved in Coq accepts that program.
3. The Coq-printed canonical C++ must equal your code, compared on clang's AST (`astcmp.py`).
4. Each root (a top-level checked function) is proved one of two ways: [Goose](https://github.com/aardappel/goose)
   accepts a mirror of the file (`certified_sound`), or the root passes a check proved
   directly in Coq (`certified_sound_direct`, no Goose assumption).

Either way, the root never faults in the TopStack model, for every input.

A file that uses TopStack is compiled only if it is certified; a file that does not is
compiled unchanged.

## Layout

```
certify.py              parse, Coq check, compare, Goose and the direct check
topstack_launcher.py    compiler launcher for CMake/Make: every TopStack file must be certified
astcmp.py               the trusted AST comparator (printed canonical C++ vs your code)
clangutil.py            small libclang helpers (which files use TopStack)
translation_evidence.py translation certificates (--emit-certificate, --replay-certificate)
run_tests.py            the quick checks (what CI runs)
certified/ocaml/        the checker extracted from Coq (tscore.ml, generated), the S-expression
                        reader and the rejection explainer; build.sh builds tscert
certified/topstack_pins.json   digests of the TopStack headers the verifier was validated with
certified/examples/     example certificates (replay, islands)
tests/certified/        the fixtures (expected.json: what each must give)
tests/…                 flag cases, certificate samples, test runners
cmake-certified/        a CMake project built through the launcher
```

The Coq development, its notes, and the long tests (differential tests, comparator fuzz,
mutants) are kept separately, in `topstack_proofs`. `certified/ocaml/tscore.ml` is
generated from it, and `topstack_proofs/proofs/check.sh` checks that it still matches.

## Quick start

```sh
pip install -r verifier/requirements.txt        # libclang 18
sh verifier/certified/ocaml/build.sh            # builds tscert (OCaml, Zarith)

# one file (pass the real compile flags after --)
python verifier/certify.py my_file.cpp --goose /path/to/goose -- -std=c++20 -fwrapv

# a CMake project: every file that uses TopStack must be certified
GOOSE=/path/to/goose cmake -S . -B build -DCMAKE_CXX_COMPILER_LAUNCHER=$PWD/verifier/topstack_launcher.py
GOOSE=/path/to/goose cmake --build build

# the quick checks
python verifier/run_tests.py --goose /path/to/goose
```

The TopStack headers are this checkout's `include/` by default (`--include`, or
`TOPSTACK_INCLUDE` for the launcher, to use others). `certify.py` refuses headers whose
digests differ from `certified/topstack_pins.json`: after changing a header, rerun the long
tests and update the digests.

**Requirements:** Linux x86-64; Python 3.12+ with libclang 18 (`requirements.txt`) and
`clang++-18`; GCC 13 or 14; OCaml with `ocamlfind` and Zarith; Goose `bd3509cf`, built from
source.

**The launcher** reads two settings:
- `TOPSTACK_POLICY`: `strict` (the default) makes a file that is not certified fail the
  build; `audit` only warns, and the file is compiled anyway.
- `TOPSTACK_REPORT_DIR`: if set, a JSON report per file is written there.

## The certified subset

| Area | Supported |
|---|---|
| Scalars | `int`, `char`, `bool`, `unsigned`, `long long`, `unsigned long long`, `signed char`, `unsigned char`, `short`, `unsigned short` (and their `<cstdint>` names, `size_t`), `float`, `double`. Implicit conversions must keep the value; otherwise `static_cast` |
| Arithmetic | `+ - *` wrapping (`-fwrapv`), checked `__builtin_*_overflow`, `/` and `%` with a positive divisor, comparisons (`i < b.size()`, `b.size() > i`, `i >= b.size()`, ...), `&& \|\| !`, bitwise `& \| ^ ~ << >>`, unary minus, IEEE float `+ - * /`, conditional expressions `c ? a : b` |
| Control | `if`/`else if`/`else`, counting `for` (from 0 or a positive literal), `while`, range `for` over a `GrowBuf`, `break`, `continue`, `return` anywhere |
| Functions | roots `void f(...)`; `bool` success helpers; value, pointer, struct-by-value and `void` functions; calls inside expressions to pure functions; recursion (direct, groups of functions or methods calling each other, inside expressions); function templates (each instantiation; a struct for `T`, whose body may call `x.m(...)` and use `x.f`; a lambda for `F`, passed as `F f` or `F& f`); lambdas and closure factories (`mutable` ones, copies `auto g = f;`, a deduced result type); function pointers (called inside expressions, as parameters and struct fields); default arguments that are literals |
| Data | scalar locals, also declared without an initializer when every path assigns them before any read; plain structs (fields with initializers, nested); objects (one constructor, destructor, methods); single, public, non-virtual inheritance of objects; structs by value; struct templates with scalar arguments (`S<int, 8>`); fixed-size local arrays (`T a[N] = {...};`); references to locals (`int& r = x;`); pointers to locals (`int* p = &x;`); globals (constants, written scalars, `static topstack::GrowBuf<T> g;`, `static S g;` objects, also used in methods; an object's constructor and destructor may do scalar work on it); string literals |
| TopStack | `GrowBuf<T>` (push, index, `size`, `truncate`, `clear`, `std::move`), `Scope`, `Scratch`, `make<T>`, pointers into TopStack memory; links: optional (`OptRef`, `OptRef16`, `OptLink8`) and non-null (`Ref`, `Ref16`, `Link8`), where `topstack::Ref<S> f{this};` makes a link to its own element when the element is built without it (Goose's `self`) |
| `SlotPool<T>` | `make`, `make_index`, `free`, `free_index`, `index_of`, `pool[i]`; passed to functions by reference |
| `SlotPool<Tracked<T>>` + `SafePtr<T>` | `make_index`, `SafePtr<T> s(pool[i])`, `*s`, `*s = e`, `s.alive()`, `*pool[i]`, `free_index`: a stale handle is TopStack's rule_violation, never a wrong value |
| `RecordBuf<K...>` | `push`, `for_each`, `edit`, `clear`, `empty`; `mark`/`truncate` for records without `Text` or `Array` fields; `bytes()` right before a push and `read_at` of that offset; `Text` fields; `Array<T, Len>` fields (pushed as `{e1, e2}`, read with `a[i]`, `a.size()`, written with `a.set(i, v)`) |
| Input and ordinary code | `std::cin >> x`; islands (ordinary C++ statements that touch no TopStack state) in roots and `bool` helpers |

**Not supported** (rejected with a reason): overloading; default arguments that are not
literals, or given on a declaration other than the definition; `?:` on the right of `&&` or
`||` or in a loop condition; counting loops from a negative or non-literal start; lambdas
stored in fields, passed to non-template functions, or passed on from a template to another;
a `mutable` lambda passed by value (take `F&`), copies of `mutable` lambdas, lambdas that
capture `this`; struct templates with a struct or lambda argument, nested template arguments,
members defined outside the template, explicit or partial specializations; fixed-size arrays
as fields, globals or parameters, without an initializer, or of more than 4096 elements;
slices; tagged unions; global objects with pointers or links, or whose constructor or
destructor does more than scalar work; pointers to locals that are re-pointed or handed on;
`SafePtr` of structs, standalone `Tracked` values, pools of `Tracked` values passed to
functions; RecordBuf `room`, `open`, offsets other than `bytes()` right before a push, and
`mark` with `Text` or `Array` records; virtual functions, multiple or non-public
inheritance, derived structs as elements of TopStack memory, fields that hide a base's;
GrowBuf-owning structs inside TopStack memory; concurrency.

## What CERTIFIED means

A file is **CERTIFIED** when all of these hold:
1. **The certified code is found.** It is the functions that use TopStack or a struct that
   contains TopStack, the file functions they call, and the structs they use.
2. **It is parsed.** The untrusted parser turns it into one surface program. Statements it
   cannot parse, and which mention no TopStack memory, become islands.
3. **Coq's checker accepts it.** The extracted `check_file` checks types, scoping, calls,
   purity of nested calls, and TopStack's stack rules at every call site of every root.
4. **It means its canonical text.** For every certified struct and function, clang's AST of
   your code equals the AST of the Coq-printed canonical text, up to the listed equivalences
   (`astcmp.py`), and every island is confined.
5. **Each root is proved.** Goose accepts the Coq-extracted mirror of the whole file in
   strict (`checkfree`) mode, or every root passes the direct check (extracted with the
   checker). The report's `proof` field says which: `goose`, `direct` or `goose+direct`.
6. **Ordinary code stays out of the way.** Everything else in the file is ordinary C++. It may
   not use TopStack, call a certified helper or method, or use a struct with certified
   methods. It may call roots.

Then the Coq theorem `certified_sound` (Goose) or `certified_sound_direct` says each root
never faults in the TopStack model, for every input, whatever its islands do. This rests on
these trusted items:
- Coq and its extraction to OCaml (integers as Zarith big integers).
- About 650 lines of trusted Python: the AST comparator and island confinement
  (`astcmp.py`); and in `certify.py`, the file, header, flag, name, typedef and glue rules,
  and the header pins.
- An LP64 target (x86-64 Linux): `long` and `long long` are 64 bits (checked per file).
- clang 18's parser, used by the comparator; the build rules keep clang and the real compiler
  on the same text (no conditional compilation, every `#include` before the first `#define`).
- The printer table: about 75 canonical C++ forms.
- The Goose hypothesis, for roots proved by Goose only: what Goose accepts doesn't fault in
  the Goose model.
- TopStack's implementation, and the compiler (for recursion, also a guard page below each
  thread's stack: running out of stack under `-fstack-clash-protection` stops the program).

The printer table, TopStack and the compiler are tested against the model by the
differential tests, and the comparator by the comparator fuzz; both are long tests, kept in
`topstack_proofs`.

## When a file is rejected

Each rejection names the function, the source line, and the rule, in words:

```
mixes line 7: CHECK_FAIL - `i < u`: C++ does this at type unsigned and converts `i` (an int) to it,
  which can change its value (a negative value becomes a huge unsigned one). Write a cast, e.g.
  static_cast<long long>(i), or change a type
last_plus_one line 9: GOOSE_REJECT - Goose: the index may be out of range: nothing shows n >= 0
  (Goose cannot prove this index is in range: name the index, and test it against the buffer's
  size() in an if or while around this access, with no assignment to it in between)
bad line 6: UNSUPPORTED - `b.push(n)`: an allocation can fail, so its result is checked:
  `if (!b.push(...)) return;`
shadow line 12: MISMATCH - this name refers to a different variable than in the checked code
```

The explanations are advisory and not trusted: the Coq checker's yes or no decides. When it
says no, `certified/ocaml/explain.ml` runs the same extracted checker functions on smaller
pieces (a function, a statement, a sub-expression) to find the first one that fails, so it
can only describe rules the checker has.

## Limits

- **Calls are proved by inlining,** so the check runs once per call site. Recursion is
  through free functions (alone or in groups that call each other) and methods.
- **Deep recursion** that runs out of native stack stops the program at the guard page
  (`SIGSEGV`): a safe stop the model does not predict. It relies on
  `-fstack-clash-protection` and on each thread's stack having a guard page.
- **Spelling** is free within the comparator's equivalences and the forms the subset has.
  Forms it lacks must be rewritten: a loop from a computed start as a loop from 0, a loop
  with `<=` or a step other than 1 as a `while`.
- **An island is all-or-nothing per statement.** A statement that mixes TopStack memory with
  ordinary code (`b.push(v[i])`) must be split (`int t = v[i]; b.push(t);`). Islands are
  allowed only in roots and `bool` helpers, and the TopStack variables an island assigns or
  declares must be `int`.
- **Links** are certified as fields of plain structs in TopStack memory. A link points within
  its own buffer, or within the same struct type's nodes in the same region. A non-null link
  is given a target whenever its element is built, or defaults to `{this}`. A buffer whose
  elements hold pointers or links cannot be truncated or cleared.
- **A short link that cannot reach its target** (an `OptLink8` more than 64 bytes away, or a
  far `OptRef16` when the OS refuses memory for its relay table) makes TopStack stop the
  program with a rule violation: a safe stop the model does not predict.
- **Mixed signed/unsigned arithmetic** and every narrowing need explicit casts, as in Goose.
- **Goose's bounds analysis** does not track `u64` variables except against `.len` in a loop
  condition, so index with an `int` or `unsigned`.
- **Global state.** A global `GrowBuf` or object holds whatever earlier calls left: each root
  starts from any state, so a root must test sizes as for a parameter. Ordinary code may not
  name a certified global. Certified roots must not run during static initialization.
- **Function pointers** are numbered per signature across the file; two structs may not have
  function pointer fields of one name and different signatures.
- **Lambdas passed to templates** are lambda variables declared once in the calling free
  function, and a `mutable` one is passed by reference.
- **No cross-file analysis.** A root's callers in other files are ordinary code.

## Tests

`run_tests.py` runs the quick checks, which CI runs on every push (`.github/workflows/verifier.yml`):
the fixtures (`tests/certified`, each file's expected result in `expected.json`), flag cases,
the launcher, translation certificates, island confinement, and the CMake project under
ASan and UBSan.

The long tests are kept in `topstack_proofs`. For this version:

| Check | Result |
|---|---|
| Coq proofs | all check; the main theorems are closed (no axioms; the Goose hypothesis is a stated premise) |
| Fixtures | 211/211 as expected |
| Earlier verifiers' test files (221) | 78 unsafe, none certified |
| Differential tests | 0 violations across 6,900 random programs, run as C++, in the model and in Goose |
| Comparator fuzz | 624 meaning-preserving respellings, 0 rejected; 499 meaning-changing edits, 0 accepted |
| Seeded TopStack bugs | caught (index, size, truncate) |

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
   (V74) A file that needs both, such as a buffer of pointers with computed indexes, can split the
   work: Goose proves the pointers and the Coq bounds check the indexes (`certified_sound_split`).

Either way, the root never faults in the TopStack model, for every input.

A file that uses TopStack is compiled only if it is certified; a file that does not is
compiled unchanged.

## Layout

```
certify.py              parse, Coq check, compare, Goose and the direct check
topstack_launcher.py    compiler launcher for CMake/Make: every TopStack file must be certified
auto_restrict.py        marks buffer and pool reference parameters `__restrict` for the launcher
astcmp.py               the trusted AST comparator (printed canonical C++ vs your code)
virtual_calls.py        virtual functions: certifies a copy of the file without them (V91, V93, trusted)
everyday.py             ordinary C++ spellings: certifies a copy of the file in the checker's words (V98, trusted)
suggest.py              tries which tests would make a refused file certify (V98, untrusted)
clangutil.py            small libclang helpers (which files use TopStack)
translation_evidence.py translation certificates (--emit-certificate, --replay-certificate)
run_tests.py            the quick checks (what CI runs)
certified/ocaml/        the checker extracted from Coq (tscore.ml, generated), the S-expression
                        reader and the rejection explainer; build.sh builds tscert.
                        search.ml, quick.ml and fastviews.txt (V71, untrusted) find the
                        loop invariants that the checker tests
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
- `TOPSTACK_SUMMARY_DIR`: turns on calls between certified files (below). Each certified
  file's summary is written there, and calls into other files are checked against it.
- `TOPSTACK_CACHE_DIR`: if set, verdicts are kept there and an unchanged file is not
  checked again (about 3 s to 0.2 s a file).
- `TOPSTACK_AUTO_RESTRICT`: `1` (the default) marks every non-const `GrowBuf` and
  `SlotPool` reference parameter of a function or method `__restrict` (not constructors,
  templates or lambdas), certifies that copy and compiles exactly it, so nobody has to work
  out where `__restrict` is allowed. The copy is written next to the object file
  (`<object>.restrict/`); the original's directory is searched for quoted includes, file
  names in debug information and the dependency file name the original. If the copy is not
  certified, the file is certified and compiled as written. `0` compiles the file as written.
  It speeds up loops over byte and pointer buffers (clang 18 -O2: adding two byte buffers
  30.2 to 1.5 ms); int and double loops are already vectorized without it. (V69) Loops that
  write a function's own byte buffers are covered too: in the copy each becomes a one-line
  `static` function with `__restrict` parameters, which is certified like the rest. If that
  copy is not certified, the one without moved loops is tried, then the file as written.

## The certified subset

You can write ordinary C++ (V98). These are not in the table below because the verifier reads them as something that is: `everyday.py` (trusted) makes a
copy of the file, on the same lines, with each written the longer way, and the copy goes through the usual check. What you compile is your file.

| You write | It is read as |
|---|---|
| any `for` (`<=`, down, by 2, `size_t`, two counters, no head, `i < b.size()`) | the variable, then a `while` |
| `do { } while (c);` | `while (true)` with the test at its end |
| `switch` whose cases end in `break`, `return` or `continue` (the last one may just end) | `if` ... `else if` |
| `if (int x = f(); x > 0)`, `int a = 1, b = 2;` | one declaration each, before it |
| `const Node* p`, `const GrowBuf<int>& b`, `int get() const` | the same without `const` |
| `const Str& s`, `const int& n`, where nothing can change what it names | a copy |
| `assert(c);` | `if (!(c)) std::abort();` (nothing with `-DNDEBUG`) |
| `std::swap(a[i], a[j]);`, `std::max(x, y)`, `std::min(x, y)` on numbers | three assignments, `? :` |
| `printf("%d", a[i]);`, `std::cout << p->v;` | the value in a variable first |
| `enum`, `enum class` | `int` |
| `b.push(t);` with a plain struct `t` (V100) | `b.push(T{t.x, t.y});` |
| two variables with one name in a function | two names |

| Area | Supported |
|---|---|
| Scalars | `int`, `char`, `bool`, `unsigned`, `long long`, `unsigned long long`, `signed char`, `unsigned char`, `short`, `unsigned short` (and their `<cstdint>` names, `size_t`), `float`, `double`. Implicit conversions must keep the value; otherwise `static_cast` (to `char` too, V69, where the direct proof covers the file) |
| Arithmetic | `+ - *` wrapping (`-fwrapv`), checked `__builtin_*_overflow`, `/` and `%` by a literal, inside `if (d > 0)`, or (V67) by any expression the bounds prover shows to be neither 0 nor -1, comparisons (`i < b.size()`, `b.size() > i`, `i >= b.size()`, ...), `&& \|\| !`, bitwise `& \| ^ ~ << >>`, unary minus, IEEE float `+ - * /`, conditional expressions `c ? a : b`; (V70) math functions on `float` or `double` (`std::sqrt`, `exp`, `log`, `log2`, `log10`, `sin`, `cos`, `tan` and their inverses, `sinh`, `cosh`, `tanh`, `cbrt`, `floor`, `ceil`, `trunc`, `round`, `fabs`, `abs`, `pow`, `atan2`, `fmod`, `hypot`), each argument of exactly the function's type. Nothing is known of the result, and only the direct proof covers such a file |
| Control | `if`/`else if`/`else`, counting `for` (from a literal, an enclosing loop's counter or counter + 1, or a variable that an enclosing `if (x >= 0)` or `if (x > 0)` tests and nothing writes in between), `while`, range `for` over a `GrowBuf`, `break`, `continue`, `return` anywhere |
| Functions | roots `void f(...)`; `bool` success helpers; value, pointer, struct-by-value and `void` functions, which may push, allocate, read and print too (V76): where one fails it writes `std::abort();`, as in `if (!v.push(x)) std::abort();`, which ends the program as an uncaught `std::bad_alloc` does (a root writes `return;`, a `bool` helper `return false;`); calls inside expressions to pure functions; recursion (direct, groups of functions or methods calling each other, inside expressions); function templates (each instantiation; a struct for `T`, whose body may call `x.m(...)` and use `x.f`; a lambda for `F`, passed as `F f` or `F& f`; one template calling another, such as `apply_one(f, x)` inside `apply_all<F>` or `twice(v)` inside `quad<T>`, where clang deduces each type parameter from a variable or parameter passed for it, or with some or all arguments written, such as `twice<long long>(v)`, `score<Pt>(p)`, `times<T, M>(v)` or `pair<T>(a, b)` with the rest deduced, a written value argument being a literal, the caller's own value parameter, or `M + k`, `M - k`, `M * k` for a signed one); a lambda passed to a function template (`template <class F> int apply(F f, int x)`); lambdas and closure factories (`mutable` ones, copies `auto g = f;`, a deduced result type); function pointers (called inside expressions, as parameters and struct fields); default arguments that are literals; overloaded function templates that each take a different number of parameters (`pick(T, T)` beside `pick(T, T, T)`, called from plain code or from each other); overloaded functions (`int area(int)` beside `int area(int, int)` or `long long area(long long)`), methods (`add(int)` beside `add(int, int)`) and roots (all roots or all helpers), each defined on its own line, all of them certified and called by certified code; `topstack::fail(e)` in a helper and `topstack::catch_from<E>(f, args...)` to catch it, any number of calls away (one integer or `bool` error type per file) |
| Data | scalar locals, also declared without an initializer when every path assigns them before any read; plain structs (fields with initializers, nested; a brace list `T{}` or `T{a}` may leave out trailing fields whose initializers are number, character or bool literals, and they take those values); objects (one constructor, destructor, methods); single, public, non-virtual inheritance of objects; structs by value; struct templates with scalar or struct arguments (`S<int, 8>`, `Box<Pt>`, where a field `T v;` holds the struct, and instances of each other, `Box<Box<Pt>>`; a field `T v{};`, zero for a number type, so `Box<Box<int>>` too; members defined outside the template, `template <class T, int K> void Acc<T, K>::add(T x) {...}`, with the template's own parameter names; a lambda, as `Op<decltype(f)> op{f};`, when the lambda captures only numbers by copy and is the struct's first field `F f;`; a `mutable` one too, each object holding its own copy of the lambda's state, called as a statement of its own, `int r = f(x);`; copies of such an object, `Op<decltype(f)> c = op;`); fixed-size local arrays (`T a[N] = {...};`) and array fields of structs and objects (`T f[N] = {...};` with literal values; such a struct is passed by reference, not copied, and is not an element of TopStack memory); references to locals (`int& r = x;`); pointers to locals (`int* p = &x;`, re-pointed as `p = &y;` for number and `bool` locals declared before `p`); globals (constants, written scalars, `static topstack::GrowBuf<T> g;`, `static S g;` objects, also used in methods; an object's constructor and destructor may do scalar work on it); string literals; `std::string_view` of a string literal (locals, by-value parameters, copy captures; `s[i]` and `s.size()` with every index checked against `s.size()`) |
| TopStack | `GrowBuf<T>` (push, index, `size`, `truncate`, `clear`, `std::move`), `Scope`, `Scratch`, `make<T>` (V77: also in a function with no Scope of its own, where the object belongs to the caller's innermost Scope; not in a file with `heap_delete`), HeapPool's `heap_new<T>` inside a Scope (also in `void` and value helpers, since it never fails; in a lambda, a range loop or a handler under a Scope opened there; in templates; V63, in a function or method that opens no Scope, for its caller's Scope: `list.push_back(v)` that links a new node into the object) and `heap_delete(p)` before the Scope ends, on a pointer made earlier in the same block that is used only as `*p` or `p->f` until then and never after, or (V94) on a pointer from anywhere, such as an entry found in a table (see [deleting a node you found](#deleting-a-node-you-found-v94)), HeapPool's `Escape<T> e(args)` directly under two Scopes open in the same function (its object belongs to the outer one, so it outlives the inner Scope and not the outer one; or, V59, returned from a function with one Scope into its caller's Scope; `e` is used as the `T*` it holds, and `heap_delete(e)` follows the same rule as a pointer), pointers into TopStack memory (as parameters of recursive functions too, V54; a pointer field `q->f` of a pointer known non-null can be tested against nullptr, passed to a non-recursive function, copied to another pointer field or returned, V53), `__restrict` on a function's or method's `GrowBuf` or `SlotPool` reference parameter (the checker already proves nothing else reaches it during the call; the launcher adds it by itself); links: optional (`OptRef`, `OptRef16`, `OptLink8`) and non-null (`Ref`, `Ref16`, `Link8`), where `topstack::Ref<S> f{this};` makes a link to its own element when the element is built without it (Goose's `self`); an optional one can be tested, `p->f != nullptr` (V78) |
| `SlotPool<T>` | `make`, `make_index`, `free`, `free_index`, `index_of`, `pool[i]`; passed to functions by reference |
| `HashMap<K, V>` (V65) | scalar keys and values, as a local or a `HashMap<K, V>&` parameter: `if (!m.put(k, v)) return ...;`, `V x = m.get_or(k, d);`, `bool x = m.contains(k);`, `m.remove(k);`, `m.size()`, `m.clear()`. Checked as a GrowBuf of key-value pairs (nothing in the subset can see the table's order) |
| `SlotArray<T>` (V68) | scalar or plain-struct items, as a local, a global, a field or a `SlotArray<T>&` parameter: `if (!s.resize(n)) return ...;`, `has`, `get` (read, written or by field), `emplace`, `erase`, `mark`, `set_mark`, `truncate`, `clear`, `size`, `count`. No index needs a test: SlotArray stops the program on a bad one. Not `for_each`, `marks()`, references to items or captures |
| `Str` (V69) | a string as a local, a parameter by value or `Str&`, a result, a field of a struct in a GrowBuf or of a heap object, a `GrowBuf<Str>`, and a root's `Str` parameter. Made from a literal, `copy()`, `substr`, `+` or `Str::keep`; `+=` (not `append` or `push_back`), `append_int`, (V104) `append_double`, `pop_back`, `clear`, `truncate`, `reserve`, `free`; `size`, `empty`, `find`, `alive`, the comparisons, `write(stdout)`. These changes and `write` go through a variable (`topstack::Str w = v[k];` names the same string). `s[i]` needs `i` in range, proved or tested (`if (i >= 0 && i < s.size())`); (V98) the size is known from a literal, through `+`, `+=`, `copy()`, a call and a return; a change through another name makes it unknown again, except that `+=` can only raise it. Everything else is checked by the library itself, a freed string included. Only the direct proof covers it, not Goose. Not `view()`, `reader()`, `for (char c : s)`, `const Str&`, global strings, captures, or a `HashMap` with `Str` keys |
| `SlotPool<Tracked<T>>` + `SafePtr<T>` | `make_index`, `SafePtr<T> s(pool[i])`, `*s`, `*s = e`, `s.alive()`, `*pool[i]`, `free_index`: a stale handle is TopStack's rule_violation, never a wrong value |
| `RecordBuf<K...>` | `push`, `for_each`, `edit`, `clear`, `empty`; `mark`/`truncate` for records without `Text` or `Array` fields; `bytes()` right before a push and `read_at` of that offset; `Text` fields; `Array<T, Len>` fields (pushed as `{e1, e2}`, read with `a[i]`, `a.size()`, written with `a.set(i, v)`) |
| Input and ordinary code | `std::cin >> x`; islands (ordinary C++ statements that touch no TopStack state) in any function (V76). (V70) Where the direct proof covers the file, an island may set `float`, `double`, `unsigned` and 64-bit variables as well as `int` ones, and `std::cin >> x` reads them too. An island may call a function of the file that takes or returns a pointer certified code never holds (`static FILE*& input() {...}`): it stays ordinary code, and may not reach certified code again or name a global certified code uses |

**Not supported** (rejected with a reason): overloads of a function template that take the same number of parameters, or with a default argument or a parameter pack, or beside a plain function of the same name (give each version its own name), explicit specializations of a function template, a name with both root and helper overloads, an overload next to an uncertified function of the same name, two overloads on one line, function pointers to an overloaded function; default arguments that are not
literals, or given on a declaration other than the definition; `?:` on the right of `&&` or
`||` or in a loop condition; counting loops from a negative literal, or from a variable not known to be 0 or more; lambdas
stored in fields of plain structs or passed where a function pointer is expected (hold them in a struct template or take `template <class F>`); a deduced template parameter that has a default or is a value parameter, a written value argument `M + 1` with an unsigned `M`, or an expression for a deduced type parameter (`twice(v + 1)`, compute it into a variable first); a `std::string_view` of anything but a string literal or another view, or passed or captured by reference;
a `mutable` lambda passed by value (take `F&`), copies of `mutable` lambdas, lambdas that
capture `this`; struct templates with a lambda that captures by reference (Goose structs hold no references) or captures a struct (lambdas capture structs by reference only), a lambda field that is not the first field, a call of a held `mutable` lambda inside an expression, or a TopStack type argument (`Box<GrowBuf<int>>`), a field `T v;` without an initializer filled with a number type (write `T v{};`),
members defined outside the template under renamed parameters, member, explicit or partial specializations; fixed-size arrays
as globals or parameters, array fields in structs that are copied or live in TopStack memory, without an initializer, or of more than 4096 elements;
slices; tagged unions; global objects with pointers or links, or whose constructor or
destructor does more than scalar work; pointers to locals that are handed on, or re-pointed at a struct or at a local declared after the pointer or in an inner block; `fail` in a root, method or template, or in a function holding a pool, scratch area, record buffer, text view, lambda or value with a destructor;
`SafePtr` of structs, standalone `Tracked` values, pools of `Tracked` values passed to
functions; RecordBuf `room`, `open`, offsets other than `bytes()` right before a push, and
`mark` with `Text` or `Array` records; virtual functions beyond the ones below, multiple or non-public
inheritance, derived structs as elements of TopStack memory, fields that hide a base's;
GrowBuf-owning structs inside TopStack memory; names containing `$rg`; a HashMap of struct or `string_view` keys, its
index API (`find`, `found`, `value`, `find_or_put`) and `for_each`; `Queue`, and threads other than those
of the three parallel calls (next).

**Parallel loops (V80).** `parallel_for`, `parallel_sum` and `update_all` certify in two steps, both in `parallel.py`:

1. The file is certified with each parallel call replaced by the ordinary loop it stands for. This is the usual check
   (indexes, nulls, lifetimes), by the same checker and provers. The copy is only checked; what you compile is your file.
2. Each task is checked to keep apart from the others: it only reads what was there before the call, and writes only its
   slot and what it made itself. `topstack_proofs/proofs/Parallel.v` proves that such tasks, in any order of steps, leave
   the memory the ordinary loop leaves, never fault if it doesn't, and never race.

A refusal of the second kind has the status `PARALLEL` and names the line:

```
p.cpp:9: PARALLEL: a task only reads what it didn't make: `total` is from outside the task
```

- **The body** is a lambda written in the call, with `[&]` or `[]`. It can call the file's own functions, `std::abort` and
  `<cmath>`; it can't print, use a global that changes, `fail`, or make an `Escape`.
- **Shared data** is read through indexes, fields, links and `const` references. A list or tree of `Node` made before the
  call is read-only for as long as anything outside leads to a `Node`, even through a pointer the task holds itself.
- **What a task makes with `make` can stay** (V84): it belongs to the caller's `Scope`, as in an ordinary loop, so a slot may keep
  a whole tree. New objects may be written while the task runs, through variables that only ever hold what the task made; a
  pointer read from a field, a slot or shared data is for reading. Objects made under a `Scope` of the task end with it, and
  `heap_new` needs such a `Scope`.
- **Small links** (`Ref`, `Ref16`, `Link8`) can join objects of one task, but not lead to older ones, and ordinary code can't set
  one that leads to a type whose objects tasks keep: they are on different stacks. Plain pointers have no such limit.
- **An object that stays** can't have a destructor yet.
- **An array in each slot** (V86): a slot may be a struct with arrays of numbers, `struct Counts { int n[256] = {}; };`, so each part of the work
  can count for itself and a second loop adds the counts up. Such a buffer is used in place only: `parts[i].n[k]`, `parts.size()`,
  `if (!parts.push(Counts{})) return;` and as an argument. Both indexes have to be shown in range. (`slot_arrays.py`, for files with parallel calls.)
- **A buffer of pointers**, `GrowBuf<Node*>`, is supported in files with parallel calls. Read an element into a variable first.
- **`out`** must be a local buffer, or a parameter that no other buffer of its type can be the same as.
- **`parallel_sum`** certifies for integers, as `long long total = topstack::parallel_sum(n, [&](std::size_t i) { ... });`.
- **Refused for now:** parallel calls in methods and templates, `parallel_sum` of doubles, a recursive function that builds a
  tree in a `Scope` of the task (leave the `Scope` out, and the tree stays), and `--certificate` for such files.

**Virtual functions (V91, V93, V102).** You write ordinary `virtual` code, and it is certified as it is:

```cpp
namespace {
struct Expr { virtual int eval() const = 0; virtual ~Expr() {} };
struct Num : Expr { int value; explicit Num(int v) : value(v) {} int eval() const override { return value; } };
struct Neg : Expr {
    const Expr* a;
    explicit Neg(const Expr* x) : a(x) {}
    int eval() const override { const Expr* p = a; if (!p) return 0; int v = p->eval(); return 0 - v; }
};
}
...
    Num* n = topstack::make<Num>(2); if (!n) return;
    Neg* m = topstack::make<Neg>(n); if (!m) return;
    const Expr* e = m;
    int r = e->eval();          // checked as: any of the overrides may run
```

`virtual_calls.py` (trusted) makes a copy of the file in which the classes of a family are one struct with a `kind`, each method and constructor is a function, and a
virtual call tests the kind. The copy goes through the usual check; what you compile is your file. `--keep DIR` shows it as `expanded_<file>`.

- **Every override counts,** also of a class that is never made. A mistake in one is reported at its line, whoever calls it.
- **The call itself needs an object:** `p->area()` is refused where `p` may be null, also if no `area` reads a field.
- **The classes** are in one file, in an unnamed namespace, before the code that uses them: then nobody else can add an override. Any number of levels, abstract classes
  (`= 0`), empty destructors and bodies written outside the class are fine.
- **Fields** are numbers, pointers and (V102) texts, `topstack::Str name;`. A text starts empty, and a constructor may set it in its list or body. Parameters and results may be texts too, by value:
  `virtual topstack::Str name() const`. Each other field has a plain first value (`int r = 0;`), or every constructor sets it, in its list or in the first statements of its body.
- **Objects** are made with `topstack::make<C>(...)` and `if (!p) return;` right after it, with `C* p = topstack::heap_new<C>(...);`, or as a local `C x(...);`.
- **A call** is a statement of its own on a named object: `int a = p->area();`, where `p` is a variable, a parameter or `this`. Read a pointer field into a variable and
  test it first. `Shape::area()` works too.
- **Refused for now,** with the status `VIRTUAL` and the reason: two constructors with the same number of parameters, constructors that call another one, buffers of such
  objects or of pointers to them (a struct with the pointer in it works), `char*` and `Str` fields, methods that return a reference, classes in headers, parallel calls in the same file.
- **Refused:** a virtual call in a constructor, `this` handed on in one, multiple and virtual inheritance, destructors that do something, copying or assigning objects, casts,
  `dynamic_cast`, `typeid`, pointers to members, giving an object to a template.
- A method that nothing calls isn't checked; the report names it. A family that only ordinary code uses stays ordinary code.

**Pointer programs without Goose (V68).** When Goose refuses a file, its roots are also tried with
the proof in `topstack_proofs/proofs/Arena.v`: every pointer followed is null-tested, and what it
points to is owned by something that stays open to the end of the function that opened it (a
Scope or a GrowBuf in the outermost block of a root). Such code may link nodes freely, so
`root->left = insert(root->left, k)`, erasing from a tree, and lists and queues whose methods make
their nodes certify. A Scope inside a loop or an `if` is still Goose's to prove. The report names the
pointer that needs a test.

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
   checker): a small one-buffer check, then (V67) the bounds prover of `Bounds.v`. A file that
   divides by something other than a variable tested with `if (d > 0)` needs the direct check
   of every root. The report's `proof` field says which: `goose`, `direct` or `goose+direct`.
   (V74) If neither covers the file alone, Goose reads the same mirror without `checkfree`, so it may
   leave index checks open, and the bounds check must then prove every index and divisor of every
   root: `split`. Nothing is added to the program. The rule that a followed pointer is known to be
   non-null is left to Goose there; the other rules of the Coq checker stay.
   The report's `claims` field (untrusted, read from the Goose mirror) lists for each certified
   function what was checked: memory safe with no bounds checks (`checkfree`), how many early
   stops (`nondet_fail`) and asserts it has, whether it recurses, and whether it always finishes
   (only counted loops, no recursion, and its callees too).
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
- For files with parallel calls, virtual functions or the spellings above, the rewriting in `parallel.py`, `slot_arrays.py`, `virtual_calls.py` and
  `everyday.py`: that the original does what the copy they certify does. `topstack_proofs/experiments/virtual` and `experiments/everyday` compare the two
  on random programs.
- An LP64 target (x86-64 Linux): `long` and `long long` are 64 bits (checked per file).
- clang 18's parser, used by the comparator; the build rules keep clang and the real compiler
  on the same text (no conditional compilation in the certified file, every `#include` before the first `#define`).
- (V106) A project's header may have macros, `#if`, a reserved guard (`_JSON_H_`), macros over several lines and `#pragma GCC diagnostic`. Then the file is
  preprocessed by the compiler that builds it and by clang: every project header and the file itself have to come out the same, and the headers of the system
  and of TopStack have to come out as they do without the project, so no macro of the project reaches into them. Any other pragma is refused,
  and so is a reserved name that a macro of the project puts into the file (`#define STOP __builtin_trap`, `__ ## name`).
- (V106) `-DNAME`, `-DNAME=value` and `-UNAME` of the project are accepted under the same comparison, when the certified file doesn't write `NAME` itself and it is neither reserved nor TopStack's.
- (V106) Where a header of gcc's own can't be read by clang (`<emmintrin.h>`), the parser takes clang's own in its place, as clang++ does.
- The printer table: about 75 canonical C++ forms.
- The Goose hypothesis, for roots proved by Goose only: what Goose accepts doesn't fault in
  the Goose model.
- TopStack's implementation, and the compiler (for recursion, also a guard page below each
  thread's stack: running out of stack under `-fstack-clash-protection` stops the program).

The printer table, TopStack and the compiler are tested against the model by the
differential tests, and the comparator by the comparator fuzz; both are long tests, kept in
`topstack_proofs`.

## Calls between files

A certified free function that a project header declares is **exported**: it keeps external
linkage, it may be `void`, `bool` or anything else a helper may return, and a file that only
exports needs no root. It may not be overloaded, `static`, in a namespace, or return a lambda,
and its header declaration may not have default arguments.

Certifying such a file writes a **summary** (`--summary-out`, or the launcher's
`TOPSTACK_SUMMARY_DIR`): the file's whole checked program, line numbers dropped, and a digest
of it. A caller in another file, certified with `--summaries DIR`, gets the callee's program
merged into its own before the checker and Goose run, so the caller is checked against what
the callee really does. For example, a read after another file's `reset()` cleared the
buffer is refused with "index may be out of range". Imports carry on through summaries, so
`a` calling `b` calling `c` works.

With the launcher:
- each object gets `<object>.topstack.json` listing its exports, imports and their digests;
- the depfile names the summaries a file imported, so a caller is rebuilt when the callee's
  certified code changes (not for a comment or a reformat);
- with `CMAKE_CXX_LINKER_LAUNCHER` set to the launcher too (CMake 3.21+), every link is
  checked: each import must match a linked object's export with the same digest, and only
  certified code that imports a shared function may refer to it.

```sh
GOOSE=/path/to/goose TOPSTACK_SUMMARY_DIR=$PWD/build/summaries TOPSTACK_CACHE_DIR=$HOME/.cache/topstack \
  cmake -S . -B build -DCMAKE_CXX_COMPILER_LAUNCHER=$PWD/verifier/topstack_launcher.py \
                      -DCMAKE_CXX_LINKER_LAUNCHER=$PWD/verifier/topstack_launcher.py
```

**The cache** key covers the verifier and its tools, the flags, and the preprocessed file;
a stored verdict is reused only while every summary it imported still has the same digest.
On the 12-file CMake test project at `-j4`: 27.6 s cold, 3.3 s with a warm cache, 4.3 s with
one changed file. One file takes about 3 s to check the first time, 0.16 s from the cache.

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

### Which tests are enough (V98)

If only indexes, divisions and pointers are left, the verifier also tries the tests it names, on a copy, and tells you which of them are enough:

```
bank.cpp: NOT_CERTIFIED (3 of 4 functions proved)
  not proved:
    line 31, pay: cannot show that `to` is between 0 and `accounts.size()` - 1 here; test it first: `if (to >= 0 && to < accounts.size())`
    ...
  with these 2 tests it certifies (tried on a copy; your file is as it was, and what to do when a test fails is up to you):
    line 31, pay: `to >= 0 && to < accounts.size()` before it
    line 40, main_loop: `if (n < 1 || n > 1000000) return;` where n comes in
```

(V105) Besides plain indexes, divisions and pointers it now finds the place for:

- **an index inside an index**, `a[b[i] - 1]`: `b[i]` is tested first, and `b[i] - 1` goes into a variable that is tested. The same for a product, `g[i * cols + j]`;
- **a test next to a `!`**, `while (!(n % p))`: it goes in front of the `!`. An `if` whose test isn't enough inside its condition gets it before the `if`;
- **a double or float that becomes an integer**: the value in a variable `x`, and the conversion inside `if (x >= -2147483648.0 && x < 2147483648.0)` (the range of the type);
- **a division inside ordinary C++**, `f(a / b)`: into a variable of its own, where it is checked;
- a pointer that is read through `*`.

It never changes your file. Often one test where a value comes in replaces several further on, and if a test can't fail in your program, say so with a
better limit at the start. This takes at most five minutes more (`TOPSTACK_SUGGEST_SECONDS`). The code is `suggest.py`, which no verdict depends on.

### Deleting a node you found (V94)

```cpp
Node* e = find(table, key);        // found by following links, not made here
unlink(table, e);
topstack::heap_delete(e);          // certified
```

What is proved is that a leftover pointer to the deleted node is **harmless**: it still leads to a proper `Node` of the same
`Scope`. It is **not** proved that it is the same node: HeapPool gives the slot to a later `heap_new<Node>`, so the leftover may
show, or change, a newer node. That is a bug in the program, though not one that corrupts memory. The report warns about the plain
cases (`WARNING: line 12: c is used after it was deleted at line 11`): the same variable, in the same block, deleted there or by a function that is called there. A second delete of
one node is not proved absent either: HeapPool stops the program, or deletes the node that lives there by then.

For this, in the whole file:

- The node is a plain struct of numbers, `Str` and pointers, without methods, a constructor or a destructor. A class with virtual
  functions works too, if no class of its family has a constructor or a destructor, not even `virtual ~Shape() {}`: a destructor
  changes the deleted object, so a leftover pointer could then crash.
- Every such node comes from `heap_new`: no `make`, `Escape`, local, or element of a buffer or a pool that a pointer could lead to,
  and a root takes no pointers or objects.
- The root opens one `Scope`, not in a loop, and it owns the nodes. Other functions may open their own and delete nodes under it,
  but not make such nodes there.
- No constructor or destructor, of any struct, makes or deletes such nodes, also not through a function it calls.
- No templates, `Ref` or `Link8` fields, lambdas or handlers in the file, and not inside a parallel task.
- A field that was tested has to be tested again after a `heap_new`, which may have reused the node: copy it to a variable first.

A file that misses one of these keeps the older rule, where the pointer has to be made in the same block.

A refused `topstack::heap_delete(p)` names which part of its rule failed (V50, V94):

```
bad line 9: CHECK_FAIL - topstack::heap_delete is refused here: `p` is used again at line 10,
  after it was deleted (use after free)
f line 18: CHECK_FAIL - topstack::heap_delete is refused here: `p` is deleted again at line 19
  (a double delete)
f line 18: CHECK_FAIL - topstack::heap_delete is refused here: `p` was made by topstack::heap_new
  in an enclosing block, not in this one. heap_delete frees only a pointer made earlier in its
  own block; leave the delete out and the Scope frees the object
```

The other reasons are a pointer copied, reassigned, passed to a call or captured before the
delete (with that line), a Scope opened between the heap_new and the delete, a struct with a
destructor, and a pointer that heap_new never made (a parameter, another pointer or a
variable's address).

The explanations are advisory and not trusted: the Coq checker's yes or no decides. When it
says no, `certified/ocaml/explain.ml` runs the same extracted checker functions on smaller
pieces (a function, a statement, a sub-expression) to find the first one that fails, so it
can only describe rules the checker has.

## Limits

- **Calls are proved by inlining,** so the check runs once per call site. Recursion is
  through free functions (alone or in groups that call each other) and methods.
  A recursive function keeps pointers, the Scope they come from, local objects, SlotPools,
  record buffers and `for_each` only inside an `if`, `for` or `while` block that makes no
  recursive call; a helper it calls may open its own Scope, which closes when the helper
  returns. Its pointer parameters (`int sum(Node* n)`, called as `sum(n->left)`) are read only:
  not set again, not tested in a loop condition, not used in a lambda or range loop (V54).
  Goose refuses a recursive function that stores the reference it recurses on, such as a
  recursive tree insert; write that one as a loop. After `if (p == nullptr) return ...;` (no else), `p` is
  known non-null for the rest of the block. A recursive call with pointer arguments can sit
  inside an expression (`return n->v + sum(n->left) + sum(n->right);`) when the recursive
  functions write nothing but their own variables (V55). A recursive function returns `void`,
  `bool`, a number or (V57) a pointer: `return find(n->left, x);`, or
  `Node* r = maxnode(n->left);` then a test of `r`. A pointer local of its own that a
  recursive call can follow is set only from null, another pointer, a pointer field or a call
  of the same recursion, and is not tested in a loop condition. `root->left =
  insert(root->left, t)` is refused with a message that says why (V56).
- **Deep recursion** that runs out of native stack stops the program at the guard page
  (`SIGSEGV`): a safe stop the model does not predict. It relies on
  `-fstack-clash-protection` and on each thread's stack having a guard page.
- **Spelling** is free within the comparator's equivalences and the forms the subset has.
  `NULL` is read as `nullptr` wherever C++ converts it to a pointer (V56, E26).
  What `everyday.py` reads is listed above the table of the subset. Not there: a `case` that runs into the next, `goto`,
  a comma in a condition, and functions that use a macro of the file.
- **The report** (V97) has one shape for every file: the verdict with how many functions are proved, `not proved:` with a line and a reason
  each, what the proof leaves out, warnings, and the names of what is proved. `--json` has all of it, and how each root was proved.
- **A refused file can have proved functions** (V96). The verdict stays `NOT_CERTIFIED`. A function counts if the whole file is followed and
  every open line is in other functions, or if a temporary copy of the file is `CERTIFIED`: the copy leaves out the functions that aren't
  proved, and calls each of the others with any values (numbers, buffers and texts of any length, lists of any length or null, an object
  after any calls of its methods). Globals and private fields that the left-out code changes can hold anything too. The first way costs
  nothing and is always reported. The second is for files with code outside the subset; `--functions` asks for it, since it takes from half a
  minute to a few minutes (at most five). It means: safe as long as the rest of the program is right. Code that isn't proved can still write
  where it shouldn't, or hand over a pointer that is no longer good. The code is `by_function.py`, which no verdict depends on.
- **Ordinary statements are not proved, and the report lists them** (V89): `not part of the proof: ordinary C++ at line 9, which
  can still go wrong`. `CERTIFIED` means the TopStack code never faults, whatever those lines compute. They can still crash by
  themselves, like `int a = v[500000];` on a `std::vector`. An integer division there is not let through (V100): `printf("%d", a / n);` has to be proved, or the file is refused. (V91: a call of a virtual function is no longer such a statement.) Statements that
  only read or print plain values are not listed. Only a file without this line is proved apart from its input and output.
- **An island is all-or-nothing per statement.** A statement that mixes TopStack memory with
  ordinary code (`b.push(v[i])`) must be split (`int t = v[i]; b.push(t);`). Islands are
  allowed only in roots and `bool` helpers, and the TopStack variables an island assigns or
  declares must be `int`.
- **Links** are certified as fields of plain structs in TopStack memory. A link points within
  its own buffer, or within the same struct type's nodes in the same region. A non-null link
  is given a target whenever its element is built, or defaults to `{this}`. A buffer whose
  elements hold pointers or links cannot be truncated or cleared.
- **What the bounds prover follows (V67).** Linear relations between int variables and buffer
  lengths, products of two variables (`r * cols + c`), division, remainder and shifts by constants,
  `&`, wrapping casts, 0/1 flags, `break`, early returns, nested loops, counters with a constant limit (V79: `k <= 10`
  after `while (k < 10) k++;`) and recursive functions that
  grow no buffer of their caller's. A value from outside that the program relies on being small enough
  not to wrap needs a test. (V92) It also follows the largest and smallest value stored in a buffer (for structs,
  per field), so `count[a[i]]` needs no test when what was put in `a` shows it, or when `count` was made as long
  as the largest value that a loop found. (V95) A recursive function that only reads a table keeps
  what is known about it: a depth-first search over a table of edges needs no tests. (V101) A loop variable
  that starts at a known number and moves in steps keeps its remainder: an odd `k` that goes up by 2 is never 0, and `a[i + 3]` is
  in range for `for (int i = 0; i < 1024; i += 4)`. (V102) Two variables that move at the same rate (`a[k] = b[i]; k++; i++;`), and one that moves whenever one of two others does (merge sort),
  keep their distance. A buffer that comes from outside, or is filled from input, still needs
  one, and so do sums of stored values and indexes stored in linked nodes. It proves whole roots
  without pointers; a root that reads through pointers is Goose's. It has 300 s
  (`TOPSTACK_PROOF_SECONDS=900` gives it more) and 1.5 GB per file; running out proves nothing.
  (V71, V72) The loop invariants are found by an untrusted search, and the checker tests them in
  one pass. Each loop is proved from what is known about its own variables, and that proof is used
  again. PARSEC's streamcluster (about 800 lines when converted) takes about 20 s.
- **Methods of the program's own named `push`, `size`, `empty`, `clear`, ...** are ordinary methods
  (V67); before, any call of that name was taken for a buffer's.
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
  function, and a `mutable` one is passed by reference, also when a template passes it on to another template.
- **`Escape<T>`** is a local variable declared as `topstack::Escape<T> e(args);` with two
  Scopes open in the same function, the inner one the innermost where it stands. It is not
  a parameter, a result, a field, a global, a reference, a template argument or a lambda
  capture, and it is not copied into another Escape: pass or copy the `T*` it holds.
  Three Scopes deep, an Escape belongs to the middle one, not the outermost.
  (V59) A function with one Scope can return an Escape to its caller:
  `Node* make_node(int v) { topstack::Scope s; topstack::Escape<Node> n(Node{v, nullptr}); ...; return n; }`.
  The Escape comes right after the Scope and its arguments read only the parameters; the
  function calls no other function and returns `n` on every path; each call is a statement
  `Node* p = make_node(k);` (or `p = ...;` or `make_node(k);`) under a Scope of the caller.
  The check puts the body at each call, so the object is that Scope's, as HeapPool makes it,
  and a link from it to the function's own Scope, or into an object of an older Scope, is refused.
- **(V63) A function or method that makes objects for its caller** opens no Scope at all:
  `void push_back(int v) { Node* n = topstack::heap_new<Node>(Node{v, nullptr}); ... tail = n; }`.
  HeapPool gives each object to the thread's innermost Scope, which is then the caller's, so
  the check puts the body at each call, as for V59, with `this` naming the object the method is
  called on. The body has no early return, no call and no printing (no ordinary statement); it
  may loop, test and store pointers. Each call is a statement (`x.m(args);`, `g(args);`,
  `T* p = g(args);` or `p = g(args);`) with a Scope of the caller open, and the object it is
  called on is the caller's. A node stored into an object declared before that Scope, or made
  under an inner Scope and kept past it, is refused (Goose's lifetime check, §9.2). An object
  with methods is declared in an unnamed namespace, as any certified object is.
- **(V64) Two pointers compared**, `p == q` or `p != q`, for pointers to one type (locals,
  parameters, an object's own pointer fields): by the object they name. A pointer field is read
  into a pointer first (`Node* n = p->next; if (n == q) ...`). A method that re-points its own
  object's pointer fields (`front = n;`) is placed at its calls as for V63.
- **A GrowBuf of pointers** is a GrowBuf of a one-field struct, `struct NodeRef { Node* p = nullptr; };`
  (`q[i].p`): queues and stacks of nodes. Such a buffer is not truncated or cleared (another
  element could point at a removed one); keep a count of the elements in use instead.
- **Calls between files** need `TOPSTACK_SUMMARY_DIR` (or `--summaries`), and the file that
  defines a function must be certified before its callers (in CMake, put it in its own target
  and `add_dependencies` on it). Static helpers of the same name but different bodies in a
  caller and a callee are refused: rename one. The link check reads object files and static
  archives, not `-l` libraries or shared libraries.

## Tests

`run_tests.py` runs the quick checks, which CI runs on every push (`.github/workflows/verifier.yml`):
the fixtures (`tests/certified`, each file's expected result in `expected.json`), flag cases,
the launcher, translation certificates, island confinement, calls between files, and the
CMake project under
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

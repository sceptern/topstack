# topstack-heap-convert

Turns plain `new` and `delete` into `topstack::heap_new` and `topstack::heap_delete`,
then optionally adds Scopes (with topstack-scopes) and runs the verifier. See
"Converting new and delete" in docs/GUIDE.md.

    python3 topstack_heap_convert.py src.cpp -o out.cpp [--in-place] [--hoist-print-args]
        [--scopes topstack-scopes] [--verify certify.py --goose goose --include include
        [--drop-refused-deletes]] -- <compiler flags>

Exit code 0: nothing found (and, with --verify, everything certified). 1: a use after
free, a double delete or a verifier refusal was reported. 2: the file doesn't parse.

Tests: `GOOSE=path/to/goose tests/check.sh`.

## --auto-certify

With `--auto-certify`, after the swap the tool also rewrites the file toward the subset the
verifier certifies (certify_rewrites.py), then runs the verifier as usual:

- `int main()` that only returns 0 becomes a `void topstack_main()` root with a Scope; a new
  `main` calls it.
- File-scope pointer globals move into one struct that the root owns and passes by reference.
- Single-call void helpers that use those globals are copied into their caller.
- `heap_new<T>()` followed by field stores becomes `heap_new<T>(T{...})`; in a helper with no
  Scope it becomes a returned `Escape<T>`.
- Struct fields get default values; `do`/`while`, int `switch` and `assert` become plain `if`
  and `while` forms; `== nullptr` tests are flipped; fields tested for null are copied into a
  local first; repeated names in one function get a suffix.
- Helpers that print or read input return `bool`, and their callers stop when one fails.
- Arrays and vectors become `topstack::GrowBuf`: `R f(T a[], int n)` (and several arrays that
  share one length, `const` ones too) that only reads `a[i]` takes `GrowBuf<T>& a` and gets
  `n` from `a.size()`; each caller fills a GrowBuf from its local array first. A
  `std::vector<T>` of numbers declared empty, or passed as `vector<T>&`, becomes a
  `GrowBuf<T>`, and `push_back` becomes a checked `push`. `int a[] = {...}` gets its length
  written out and `sizeof(a)/sizeof(a[0])` becomes that number. `for (int i...; i <
  b.size();)` reads the size into a local first.
- V68: a pointer field that is tested and then read again is read once, into a pointer
  (`while (p->next) p = p->next;`, `if (!p->left) {...; return;} p = p->left;`); a method's result
  used in `s += q.pop();` goes into a local first. With the proof about pointers (verifier/README.md),
  lists, queues and trees whose methods or recursive functions make their nodes certify as they are.
- `using namespace std;` is removed and the names it brought in get `std::`.
- `main(int argc, char** argv)` that ignores its arguments loses them; a value helper called
  once from main, such as a list builder, is copied into the root; a `for` that walks pointers
  becomes a `while`; `T a = x, b = y;` becomes one declaration per name; a `p->` that the
  verifier says may be null gets an `if (p != nullptr)` around its statement; the values
  printed by cout or printf are copied into locals first.

- (V62) The program's own namespaces are dropped with their `ns::` qualifiers when no two names
  would then clash; a `main(int argc, char** argv)` that reads its arguments keeps that part and
  calls a root that takes the numbers it worked out; `void f(T*& p)` returns the new pointer
  instead (`p = f(p);`); top-level `const` on parameters goes; `X() = default;` becomes `X() {}`
  and `= delete` copy members go; constructors that set fields in their body (not only in an
  initializer list) become field defaults and brace lists; brace lists that leave out a pointer
  field get it written out; `assert` inside a macro expansion is found by its text.
- (V62) A local dummy node whose address is taken (`ListNode fake(0); head = &fake;`) becomes a
  heap object: in a helper inlined into the root, or passed in from the root before each call,
  so every call still gets a fresh node (it lives until the root's Scope closes).
- (V62) A value helper called as `x = f(...);` is inlined like `T x = f(...);`; a pointer `for`
  whose body has `continue` becomes a `while` (each `continue` runs the increment first);
  `a->f = b->g;` and `return p->f;` go through a pointer local; `f(p->left)` gets the field
  read into a local; nothing is moved out of a statement that holds a block of its own (a range
  `for`, a lambda), and nothing is moved out of the right side of `&&`, `||` or `?:`.
- (V62) More of the verifier's refusals are repaired between rounds: a pointer that may be null
  (also a variable of an inlined helper, `$u0_p`, a field such as `globals.front`, a `while`
  test, or Goose's own "optional value must be narrowed") gets its test; a declaration keeps its
  scope (`T* x = nullptr; if (p != nullptr) { x = p->f; }`); and a helper's `heap_delete` of an
  object it was handed is dropped when the root's Scope frees every object anyway. Number and
  pointer locals declared without a value start at 0 / nullptr.

- (V63) With the verifier's V63 and V64 (a function or method that opens no Scope may make
  objects for its caller, and two pointers may be compared): `std::queue<T*>`, `std::stack<T*>`
  and `std::vector<T*>` (and queues and stacks of numbers) become a `topstack::GrowBuf` of a
  one-field struct `topstack_T_ref { T* p; }`, with an `int` head (queue) or count (stack) in
  place of popping; the Scope-and-Escape rewrites of helpers are gone (a helper that makes nodes
  stays as written); a class with methods goes into an unnamed namespace; a method another
  method calls is copied in; a destructor that only walks and frees the object's own nodes goes
  (the Scope frees them); a void method or helper that makes nodes or is a method loses its
  early returns (`if (c) { A; return; } B;` -> `if (c) { A; } else { B; }`, and `return;` in a
  final loop -> `break;`); a printing method returns `bool` like a printing helper; `a = b = e;`
  is split; a constructor that only sets fields to constants gives them as field defaults;
  `const T* p` locals, `T* x = c ? a : b;`, `struct T*` spellings and if-branches without braces
  are rewritten to the checked forms; a field that may be null inside a placed method gets its
  test there.

- (V65) With the verifier's V65 (a HashMap of scalars): a function returning a
  `std::vector<T>` of numbers takes a `std::vector<T>&` to fill instead (`return g(...);`
  becomes a checked call), so the vector can become a GrowBuf; `std::reverse` and `std::sort`
  over a whole vector become loops; `std::string` used as a sequence of chars (`s[i]`, `size`,
  `length`, `empty`, `push_back`, `+= c`, `+= "lit"`, `pop_back`, `clear`, a range `for`,
  printing, passing to a function; literals passed to such a function get a buffer of their
  own) becomes `topstack::GrowBuf<char>`; `std::unordered_map` and `std::map` of scalars that are
  never iterated become `topstack::HashMap` (`m[k] = v`, `m[k] += v`, `m[k]++`, a read of `m[k]`
  with its insertion kept, `count`, `find(k) != end()`, `erase(k)`, `size`, `empty`, `clear`);
  `for` loops that count down, or test with `<=` or `!=`, become `while` loops; `T** a = new
  T*[n]` becomes a GrowBuf of one-field structs; `(T*)NULL` becomes `nullptr`; `random()`,
  `rand()`, `abs()`, `getchar()` and `atoi()` results go into an `int` local first; `a[i++]`
  is split; a field the test reads anyway (`p->f != NULL && q != p->f`) is read into a local
  first; a null test the verifier asks for in one function is found there even when its line
  number points at an identical statement in another; a line splice inside a comment is
  removed. New tests `c5_strings.cpp` and `c6_maps.cpp`.

- (V67) **Arrays and vectors** (`array_rewrites.py`). In two steps, each plain to read: first the
  file's arrays become `std::vector`, then vectors become `topstack::GrowBuf`.
  - `new T[n]` (also `T[n]()`, `T[n]{...}`), `malloc`/`calloc` and `std::unique_ptr<T[]>`, with
    every variable, `T*` or `T a[]` parameter, class field and function result the array flows
    through. `delete[]` and `free` go, or become `a.clear()` where the array is used again.
  - `T** m` made row by row, `std::vector<std::vector<T>>` with rows of one length and `T m[R][C]`
    become one buffer with `m_rows` and `m_cols` beside it; `m[i][j]` is `m[(i) * m_cols + (j)]`,
    and `j` is checked against `m_cols` too.
  - `std::array`, file-scope arrays, `std::vector` with a size, a fill value or a list, as a local,
    parameter, class field or global, with `[]`, `at`, `front`, `back`, `push_back`, `pop_back`,
    `resize`, `assign`, `clear`, copies, and `std::sort` (also with `std::greater`; now a heap
    sort), `reverse`, `fill`, `iota`, `accumulate`, `find`, `is_sorted`, `*max_element`,
    `*min_element` and `memset`.
  - Vectors and `new[]` arrays of plain structs (number fields only) and of `std::pair`s of numbers
    (the pair becomes such a struct): whole elements are copied, stored and swapped field by field,
    a range `for` counts an index, and `std::sort` of pairs sorts by both fields.
  - A constructor cannot report a failed allocation, so what it fills moves to
    `bool topstack_init(...)`, called right after each object is declared.
- (V67) **No checks are added.** The verifier's bounds prover (`Bounds.v`) works out most indexes and
  divisions by itself. For the rest the program stays uncertified, and the report gives each line and
  the test that would settle it, for you to write (or the bug to fix):

      not certified: nothing was added to the program for these lines. Each needs a test of yours, or a fix:
        line 18 in fill: not proved: cannot show that `i` is below `a.size()` here; test it first: `if (i >= 0 && i < a.size())`

  When the cause is a value from outside (a parameter of the outermost function, or `std::cin`), it
  says so and names one test on it that settles every line at once:
  `if (n < 1 || n > 1000000) return;`. Pick the limits your program needs.
- (V67) **More of ordinary C++**: the file's own macros and `#if` parts are expanded; function and
  class templates over arrays are written out per use; members defined outside their class move
  in; any `for` the checked code has no form for becomes a `while`; assignments and `++` inside
  expressions, static locals, `const int&` parameters, narrowing conversions and calls that must
  stand alone are written out; a function with a result that allocates or prints becomes
  `bool f(..., R& topstack_ret)`.
- (V67) A pass whose result does not compile is undone, and named in the report. Parsing is
  cached and skips the headers' nodes: a file takes about 20 s where it took minutes.
  `TOPSTACK_MIG_DEBUG=1` prints why a container was left as written.
- (V67) Fixed: `m.find(k) != m.end()` was converted to its opposite under C++20 (which compiles it
  as `!(a == b)`); a failed push in a printing method returned `true`; `i != 0` on a number was
  rewritten as a pointer test; `main(argc, argv)` programs without `new` missed an include;
  a name brought in by `using namespace std` that is overloaded crashed the tool.

- (V69) **`std::string` becomes `topstack::Str`** (`string_rewrites.py`) where it is used as more
  than a buffer of chars: locals, parameters, results, fields, vectors of strings; `+`, `+=`,
  `substr`, `find`, comparisons, `to_string` of an int, printing. A `Str` is a name for its
  characters, so a copy that either side later changes becomes `.copy()`. It is all or nothing for
  a file: one use it does not know (`c_str()`, `stoi`, iterators, streams, a map with string
  keys, a global string) leaves every string as it was, and `TOPSTACK_MIG_DEBUG=1` prints which.
- (V69) Fixed: a `return` inside a lambda was rewritten as if it left the function around it, which
  changed what the program did.

- (V70) **C programs** (`c_rewrites.py`): `typedef struct`, arrays at file scope and of structs from
  `malloc`, `scanf` into elements and fields, `FILE*` in `main` (the reading and printing part of
  `main` moves into the checked root, the file behind a small function), `exit`, math functions,
  and parameters named like a file-scope variable. `#if` questions about a compiler's or a
  header's own names are answered with the headers in view.
- (V70) **Small forms** (`small_rewrites.py`): `insert(T*& p, ...)` called on a field and `T**`
  parameters, `a->next != b->next` in a loop's test, `std::abs`, `c ? cout << x : cout << y;`,
  overloaded functions, `nullptr` arguments, and a function that walks a list called inside a test.
- (V70) Windows line ends become plain ones.
- (V71) **Out of memory:** a converted program whose buffers cannot grow prints `out of memory` and
  returns 1. Before, it ended early with exit code 0.
- (V71) Old spellings: `register`, `return(x)`, `.5`, lines of stars. A message that prints `argv[1]`
  stays in `main` with the test it belongs to.
- (V73) **Old C** (`old_c.py`): a file that does not parse as C++ and holds nothing that is C++ already
  is brought to C++ first: K&R definitions, a missing `int`, `new` or `class` as a name, the program's
  own declarations of library functions, calls before a declaration, `void*` without a cast. `sqrt` and
  `abs` of a float keep what they compute in C. If the result does not parse, nothing is changed.
- (V73) **`malloc(sizeof(Node))`** is `new Node()`, and `free` of one is `delete`, for a struct the program
  only ever allocates one at a time.
- (V73) **OpenMP goes**, with a line that says so: the checked code runs in one thread, and does what the
  program does when it is built without `-fopenmp`. A program that uses more of OpenMP than thread
  counts, `omp_get_wtime` and pragmas is left alone.
- (V73) **Functions that nothing calls are dropped**, and named, in a file that has `main`. One that shares its
  name with another function, a library's among them, stays.
- (V73) **More C forms** (`c_rewrites.py`): enums as int constants, results through pointers (`long* n` to
  `long& n`), file-scope settings that a helper of `main` reads from `argv`, float arguments of the
  root, `malloc` sizes such as `sizeof(long) * n` for ints, null tests after a `malloc`, blocks of
  their own, `1 << n` as `1 << (n & 31)`, a `(a > b) ^ c`, local structs used by field, typedefs of structs.
- (V73) A function that prints becomes a `bool` one even when it has a prototype.
- (V74) **Containers in their TopStack form** (`idioms.py`): a local `std::priority_queue` of numbers or of
  pointers to the program's structs becomes a `GrowBuf` kept as a heap, moved exactly as libstdc++ moves
  it, so equal elements come out in the same order. A `std::deque` or `std::list` of pointers used only
  as a queue is treated as a `std::queue`.
- (V74) Constructors that set their fields in the body (`left = right = NULL; this->x = x;`), pointers
  returned from `?:`, and `f(a)->field` inside a printing statement.

Not converted: arrays of `std::complex` or of structs with methods, constructors or fields that are
not numbers, and `std::sort` with a comparison of the program's own (other than `std::greater`); vectors whose rows differ in
length; pointer arithmetic on arrays (`a + k` handed on); `std::list`, `std::set` and iterators kept
in variables; strings used through iterators, streams, `c_str()` or `stoi`; maps that are iterated or hold strings or structs; virtual functions.

Every rewrite keeps the program's behaviour, except that a failed `push` or an added null test
stops where the original would run out of memory or crash. The tool still adds null tests for
pointers and, in loops over a container of pointers, a size test; it adds none for arrays and
divisions. Check the diff before keeping it.

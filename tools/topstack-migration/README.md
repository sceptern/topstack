# topstack-heap-convert

Turns plain `new` and `delete` into `topstack::heap_new` and `topstack::heap_delete`,
then optionally adds Scopes (with topstack-scopes) and runs the verifier. See
"Converting new and delete" in docs/GUIDE.md.

    python3 topstack_heap_convert.py src.cpp -o out.cpp [--in-place] [--hoist-print-args]
        [--scopes topstack-scopes] [--verify certify.py --goose goose --include include
        [--drop-refused-deletes]] -- <compiler flags>

Exit code 0: nothing found (and, with --verify, everything certified). 1: a use after
free, a double delete or a verifier refusal was reported, or (V94) the verifier warned
that a deleted pointer is used. 2: the file doesn't parse.

Tests: `GOOSE=path/to/goose tests/check.sh`.


## A whole project (V106)

```
python3 convert_project.py PROJECT --out COPY --build "make CXXFLAGS=-std=c++20" --test "./tests" --flags="-std=c++20 -Isrc" src/a.cpp src/b.cpp
```
`PROJECT` is never changed. Without file names it takes the files and flags of `compile_commands.json`. It builds and tests the copy as it is, converts each file, and builds and tests again; when that fails, the
files go in one at a time and only those stay with which the tests pass and print the same. The build has to use C++20 and finds TopStack by itself. `--goose` also certifies the files, a callee's file before its callers', `--json` writes
all of it down, and the converter's own words are in `COPY/topstack_logs`. What differs in the tests' output from run to run goes into `--ignore` (a regular expression). Headers are not converted.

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
  verifier says may be null gets a null test (V76, below); the values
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
  test, or Goose's own "optional value must be narrowed") gets its test; and a helper's `heap_delete` of an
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
  final loop -> `break;`); `a = b = e;`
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
  stand alone are written out.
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
- (V85) **`#pragma omp parallel for` runs on every core again** (`parallel_loops.py`, with `--verify`): the loop becomes `topstack::parallel_for`
  or `parallel_sum` when the verifier agrees that its steps can't race. Build the result with `-pthread`. The report has a line for each loop:

  ```
  OpenMP loop at line 29: runs on every core, parallel_for over `c`
  OpenMP loop at line 44: stays on one thread: it reads `marks[i - 1]`, an element another step writes: a race
  ```

  It fits when each step writes its own element of a buffer: `a[i]`, `a[i + 1]`, `a[i * cols + j]` in two nested loops, a struct's fields, up to three
  buffers (a `parallel_for` each); `private` and `collapse`; and `reduction(+)` of whole numbers. The rest stays an ordinary loop: other reductions,
  sums of doubles (added in another order, their last digits change), `ordered`, `lastprivate`, steps that write a part of a buffer or print.
  What the program prints is what it prints without `-fopenmp`, with any number of threads.
- (V73) **Functions that nothing calls are dropped**, and named, in a file that has `main`. One that shares its
  name with another function, a library's among them, stays.
- (V73) **More C forms** (`c_rewrites.py`): enums as int constants, results through pointers (`long* n` to
  `long& n`), file-scope settings that a helper of `main` reads from `argv`, float arguments of the
  root, `malloc` sizes such as `sizeof(long) * n` for ints, null tests after a `malloc`, blocks of
  their own, `1 << n` as `1 << (n & 31)`, a `(a > b) ^ c`, local structs used by field, typedefs of structs.
- (V74) **Containers in their TopStack form** (`idioms.py`): a local `std::priority_queue` of numbers or of
  pointers to the program's structs becomes a `GrowBuf` kept as a heap, moved exactly as libstdc++ moves
  it, so equal elements come out in the same order. A `std::deque` or `std::list` of pointers used only
  as a queue is treated as a `std::queue`.
- (V74) Constructors that set their fields in the body (`left = right = NULL; this->x = x;`), pointers
  returned from `?:`, and `f(a)->field` inside a printing statement.
- (V75) **Reading and writing a vector of pointers gets no index test.** Before, the tool wrote
  `if (k >= 0 && k < v.size())` around these and gave null for a bad `k`; now the line is reported, as it is for
  numbers. Null tests for pointers are still written.
- (V75) **Vectors and arrays between functions** (`vector_flow.py`, `owners.py`, `pointer_elements.py`): a function or
  method that returns a vector fills one its caller made; `==` and copies of vectors; an object with an array in it is
  passed by reference; `T**` tables and `std::vector<T*>` anywhere (locals, parameters, fields). A vector the tool
  cannot convert no longer holds back the others of the file.
- (V75) **std::map and std::set, and unordered ones that are never walked** (`ordered.py`) become vectors kept in order,
  with their find and insert written next to the program. The order is that of the original. An insert in the middle moves what
  is after it, so a large map filled in random order gets much slower (measured: 100,000 random keys, 42 ms before
  and 902 ms after; 1,000 keys, no difference). The tool says so when it does this.
- (V75) **std::list** used without keeping iterators to elements, iterators over vectors and strings, string streams,
  file-scope vectors (`everyday.py`); classes with several forms of constructor, or whose methods have the names of fields
  (`class_forms.py`).
- (V75) **A vector of vectors** whose rows are only added whole or grown at the last one (`rows.py`) becomes its elements in
  one buffer and where each row ends. A row's start is read back from memory, so reads usually need the reported test.
  Rows that grow in turns (`adj[u].push_back(v)`) are left as they are.
- (V75) What `main` returns is kept.
- (V76) **Functions keep their result type and parameters.** Where an allocation fails, the converted code says
  `if (!v.push(x)) std::abort();`: the program stops, as it does in C++ when nothing catches `std::bad_alloc`. Before, a
  function that allocated or printed became `bool f(..., R& out)`, and every caller tested it. (A function that returns a
  whole vector still fills one its caller made.)
- (V76) **A null test stops too:** `if (p == nullptr) std::abort();` in front of the first statement that is sure to follow
  `p`, which settles the later uses. Before, each use was put under `if (p != nullptr)`, which skipped it. Where a use depends
  on a condition (`c ? p->x : 0`) nothing is added, and the line is reported.
- (V77) **The shape of each function and type is worked out first** (`shapes.py`) and printed, one `shape:` line each: arrays, arena,
  list or tree nodes, a function that follows nodes, a recursive one. The node lines name the TopStack feature that suits them:
  `make` for nodes that are never freed one at a time, `heap_new` with `heap_delete` for the others, `GrowBuf` for arrays.
- (V77) **An arena becomes a `Scope`** (`arenas.py`): a type that hands out memory from a block it bumps through and frees at once.
  Its type, parameters, snapshots, resets and allocation functions go, and `new (a.alloc(sizeof(T))) T{...}`, `(T *)alloc(&a, sizeof(T))`
  and the usual macros around them become typed allocations. An arena that hands out raw bytes, or whose fill level the program
  reads or prints, is left alone and the reason is printed.
- (V77) **Nodes that are never freed one at a time come from `topstack::make`.** This is done last, on a certified file, and kept only if the
  file certifies again.
- (V77) **More C** (`old_c.py`): enums and structs written inside a struct or in front of a function's name, `typeof`, `restrict`,
  `register`, C23's `bool`, `"a"NAME"b"`, `T t = {0};`, a `const` array with no values. In a C program, an enumerator a function names is a constant.
- (V77) **Every null test a proof asks for is added in the same round**, not one a round, and no new round starts after 10 minutes
  (`TOPSTACK_CONVERT_SECONDS`). A red-black tree that took over 25 minutes takes 6, and certifies.
- (V77) `if (!p) return 1;` right after a local's allocation goes: before, it became `if (p.empty())`, which is true for a size of 0.
- (V77) `return find(p->left, k);` becomes another turn of a loop; `while (p->next && p->next->next)` reads each field once; `root = node(x);`
  at the end of a recursive insert becomes `return node(x);`; `new T()` is written with its values; a one-line print template is
  written out where it is called.

- (V78) **Every function has a role** (`shapes.roles`): makes, frees, relinks, searches or walks nodes, sorts, a grid, graph rows, a stack or
  queue, fills or reads an array, text. The roles are printed first, and at the end how many functions of each are certified (`by shape:`).
- (V78) **`make` or `heap_new` is chosen for each node type**: a type nothing frees one at a time comes from `make` whatever the program does
  with its other types.
- (V78) **Links of 2 bytes** (`small_links.py`): the pointers between nodes that come from `make` become `topstack::OptRef16`. This is the very
  last step, on a certified file, and it is undone unless the file certifies again. Locals and parameters stay plain pointers.
- (V78) **A second form, chosen by the reason for a refusal** (`second_forms.py`): tried once, kept only if less is refused.
- (V78) **More container forms**: smart-pointer nodes (`smart_nodes.py`), `std::stack`, `queue` and `deque` of values (`adaptors.py`), `std::sort` and
  `stable_sort` with ties in the same order (`sorts.py`), the common algorithms with a lambda (`algos.py`), rows that grow in turns and bucket tables
  (`links_rows.py`), objects with methods kept in a vector and static members (`objects.py`), `Node** table` in a class (`everyday2.py`).
- (V78) **A table of child pointers in each node** (a trie; `kid_tables.py`) becomes a list of the children there are: a read follows no index.
- (V78) **C strings and C structs**: `char b[100]` with `strlen`, `strcpy`, `strcat`, `strcmp`, `puts` and `%s` (`c_strings.py`); a struct that owns an
  array from `malloc`, `realloc` or `calloc`, or a matrix of rows, results through `int** out`, `{.a = 1}` (`c_forms.py`).
- (V78) **Numbers read out of strings** (`numbers_in_text.py`): `std::stoi`, `stol`, `stoll`. Text that is not a number stops the program, as the
  exception nobody catches does.
- (V78) **More of `std::string`** (`string_ops.py`): `insert`, `erase`, `assign`, `starts_with`, `ends_with`, reversed and repeated strings, `s + c`,
  `to_string` of an unsigned number, `replace`, `sort`, `transform` with `toupper`, iterators; `std::cin >> s` and `std::getline(std::cin, s)` read with
  `std::getchar`, which shares `std::cin`'s input; so does `std::cin >> ch`. A read that fails leaves `std::cin` failed, as before. One use it had no form for used to leave every string of the file alone.
- (V78) `*(p + i)`, `*(h->a + i)`, `(p->next)->prev`, `scanf("%d", a + i)`; `int length(node** head)` that only reads; `using integer = unsigned long;`;
  a `throw` in a program that catches nothing is `std::abort()`.
- (V78) `TOPSTACK_CONVERT_MEMORY=5000` limits the tool to that many MB: a file of deep templates (`std::variant` of itself) can want more than 5 GB.
- (V85) A `.c` file as input; file-scope arrays of two to four dimensions and local ones of three or four as one buffer; a file-scope `double` that is never written
  as a constant; a struct with a buffer in it as `const Grid&` and as `Grid g{w, h, {}};`; `std::vector<double> x, v;` in a struct; `for (auto& x : v) x *= 2;`; `float s += d;` with a double.
- (V86) **Everyday classes** (`accessors.py`, `plain_forms.py`): each statement goes on a line of its own; a function that returns a reference to an element
  (`double& at(int i, int j)`) is written out where it is used; a class's `+`, `==`, `<<` are functions with names; `std::optional` of a number; a map's
  entry held as a reference; erase and `remove_if`; objects returned from functions; priority queues of pairs and structs.
- (V86) **Arenas** (`arenas.py`): a bump allocator class, one with typed `create<T>`, one that is a vector of blocks, and `std::pmr::monotonic_buffer_resource`
  become the open `Scope`: `make` for what they hand out, nothing for their reset.
- (V86) **C arrays**: a stack that grows into a new `malloc` and frees the old one; `int** m` in a struct with rows of one length, and `int d[n][m]`, as one
  buffer of rows * columns; `memset` after `malloc`; a function that only returns its own argument.
- (V86) **`i * i <= n` in a loop's test** is worked out as `long long`: the same answer, except where the `int` product overflowed, which C++ leaves undefined.
  `i <= sqrt(n)` is that test too when i counts up from 0 or more. The divisor i is then shown not to be 0 without a test.
- (V86) **A function that calls itself and returns a pair or a small struct** gives the numbers back through references: `S x = f(p->left);` becomes a call
  that writes them, then a copy of each.
- (V88) Fixed: a pointer passed by reference that a function moves with `cur += n` or `cur++` stopped moving in the caller, so the program compiled and gave
  wrong answers.
- (V86) A string parameter's default value is written at each call; a function template that is announced before it is written.
- (V78) A rule that fails is skipped; it used to end the conversion. A function whose last statement is a call of itself with the `return` forgotten
  returns that call, and the tool says so.

- (V95) **Pointers that several functions change** (`cells.py`): `Node*& last` and `Node** last` in a recursive function, or beside another result, go through a
  small node that holds the pointer. In a loop that node is freed again. A recursive function may change the program's global pointers.
- (V95) **Everyday forms** (`common_forms.py`, which lists them all): functions given to functions (`sum(4, square)`, by pointer or `std::function`); class templates
  with their methods outside; `std::next_permutation`, `std::unique`, `assign` and `insert` of ranges; `s.find(t)`, `s.compare(t)`, `std::setw` on a text; constant tables
  of texts or structs; global and static texts and vectors that change; `const char*` that is only read; `std::vector<int>*` parameters; loops from `rbegin`.
- (V95) Fixed: a comment after an `#include` made the tool drop a program's whole vector conversion; so did `a.push_back(b.back())`. C++20's `Point(1, 2)` of a plain
  struct made every rule fail.

- (V97) **What must change together** (`flow.py`): variables, parameters, fields and results are linked where one statement uses two of them. One use without a form
  holds back only what is linked to it: other strings, maps, sets, lists and rows of the program still change. A string given to a stream, read from one, or printed with
  `std::setw` is copied into a `std::string` for that one statement, so the string itself can be a `topstack::Str`.
  Where a statement copies a string anyway (`all.push_back(Event{line, y})`), the two sides aren't linked: one can stay and the other change, and the characters go over at that copy.
  When a program changed only in part and isn't certified, the tool also tries it with those strings and containers left alone, and keeps that if it is certified.
- (V97) Fixed: a string built with `push_back` and printed after `std::setw` was padded as single letters.

- (V100) **The uses that most often kept a vector or a text** (`container_forms.py`, which lists them), chosen by counting them in 106 programs drawn for it: `x = {}`, ranges, `insert` and `erase`
  by position, `std::transform`, `std::copy`, a vector taken by value, `s.append(n, c)`, `find_last_of` and its like, `std::gcd`; matrices written as lists, made by functions, or named by a `typedef`.
  Objects made on the way (`a.times(b).minus(Frac(1, 8))`) get a name, and constant objects of the whole file are made where they are read.
- (V100) **Fixed, wrong output:** a call that changes or prints something was worked out before what stands ahead of it in a print; the program's own `to_string` was taken for the library's;
  `values(up_to(n, 1))` in a constructor's list was read as n ones; `return d & mask;` as a bool kept only the lowest bit; `return Frac(a, b);` in a method skipped a constructor that does something;
  a sort whose comparison prints or counts was replaced.
- (V100) **Fixed, wrong output, found by random programs** (`topstack_proofs/experiments/migration/convfuzz.py`): a copy of a struct or container with texts that the library or the compiler makes
  (`rows.push_back(r); r.name += "x";`, `vector<string> g(4, row)`, `for (auto e : rows) e.name += "c";`) shared the text; a plain struct is now written out with `.copy()`, otherwise the text stays a `std::string`.
  A width in one statement and its text in the next; `static int a = 1, b = 1;` lost its `static`; `v.assign(3, v.size())`, `v = v;`, `v = {v[1], v[0]};`; prints in a loop without braces.
- (V100) Fixed: a loop over a buffer that calls functions was converted only if its variable had one letter; a default argument beside a vector result. `topstack-scopes` took 2^n steps for n `<<` in a row.
  It also counted an object that a method hands back (`return *this;`) as a new one, and put a `Scope` in loops that allocate nothing.
- (V101) **Objects of the whole file, of any type** (`globals_struct`): `Queue queue;`, `std::map<int, int> memo;`, `Node* head;` become the root function's own, and the functions, methods and
  recursive calls that use them are handed them. Left alone: a type with a destructor, a base or virtual methods, a constructor that prints or reads another global, a name used twice in the file, and
  functions whose address is taken. A constructor that only sets one (`list() { head = NULL; }`) sets it where the object is made.
- (V101) `small_spellings.py`: `and`, `or`, `not`; `int x{5};`; `constexpr` functions that nothing uses while compiling; a bool compared with a number; a statement that does nothing (`a[0], a[1];`). A small
  unsigned number beside an `unsigned` gets the cast that C++ does by itself.
- (V101) **Fixed, wrong output, in every version since `chain_reads`:** `x += p->next ? p->next->v : 5;` and `if (p->next && p->next->v > 2) .. else ..` did nothing when `p->next` was null: the whole statement
  was put under a null test. Found by random programs (`topstack_proofs/experiments/migration/globalfuzz.py`). In an `if`, only the test is rewritten: its branches may change the pointer.
- (V102) **Objects that hold a vector and are used like numbers** (`value_objects.py`): a matrix, polynomial or big number class. Its operators get names, a function that gives such an object back fills the
  caller's (`P r = f(a);` is `P r; f(a, r);`), a copy goes through the fields, one object given twice to a call is copied, and `a.add(1).add(2);` is two statements. A class with a destructor, a copy constructor or
  a constructor that prints keeps its vector. `class C : public std::vector<T>` has the vector as a field.
- (V102) **Class families behind smart pointers** (`smart_nodes.py`): `std::vector<std::unique_ptr<Shape>>` with virtual methods, also ones that give a text back, when no destructor does anything. A reference that is
  always given `*p` is a pointer.
- (V102) **Structs in structs** (`nested_values.py`): `struct Emp { std::string name; Date hired; };` in a vector, and a map whose values are such structs, are written out field by field. `std::tuple` with `tie`, `get`
  and names is a struct; a recursive function that gives a struct of numbers back fills the caller's numbers.
- (V102) `conditions.py`: `if (auto x = f())`, `if (init; test)`, `while (T x = f())`, `std::cin >>` for every kind of number and in chains, `i < std::max(a, b)` in a loop. `common_texts.py`: `std::count`, `std::equal`
  with `rbegin`, `std::next_permutation` and others over a whole text, a pointer to a vector or text as a parameter, functions that only give literals back, a stream that is always `std::cout`, spaces as in `v.begin( )`.
- (V102) `common_uses.py` lists the rest (matrices: `matrices.py`): lambdas with names, tables of test cases, `friend` and `static` functions of a class, `std::bitset`, maps and sets with first values. Templates that call
  themselves are written out for each type.
- (V102) **Fixed, wrong output:** `v.emplace_back(new T)` on a vector of smart pointers became a `heap_new`, which the smart pointer then freed with `delete`: the program crashed at its end.
  `algos.py` took `static_cast` for `static`.
- (V104) **Rows of different lengths** (`row_tables.py`): any `std::vector<std::vector<T>>` that the matrix and row rules leave is one buffer and a table of spans. Rows grow, shrink, are sorted, swapped, copied and
  handed to functions. A row that outgrows its room moves to the end, so a program whose rows grow in turn uses more memory than before.
- (V104) **The standard algorithms over any stretch** (`stretches.py`): a part of a vector, backwards, an array or a text, with functions, lambdas and `std::plus<>`; what they give back may be used as a place. Functions that take
  iterators, also `std::back_inserter`, take the vector and two indexes.
- (V104) **Functions handed on** (`lambdas.py`): each call that gives a lambda or a function to one of the program's own functions gets a copy of it with that function written in; what a lambda catches is handed along. A
  `std::function` that calls itself is a recursive function.
- (V104) **Streams** (`file_reads.py`, `text_readers.py`): `std::getline` and `>>` from files, and string streams that are only read from. `std::fixed`, `std::setprecision` and numbers with a point in a text stream
  (`topstack::Str::append_double`), `std::to_string(double)`.
- (V104) **Texts and tables of the whole file** (`global_params`, `global_fills` in `pool_forms.py`): they belong to `main`, which hands them to the functions that use them. `pool_forms.py` lists some 40 smaller forms at its top.
- (V104) **Fixed, wrong output, in earlier versions too** (`aliases.py`): `int total(std::vector<int> v) { all[0] = 5; .. }` called with `total(all)`, `f(v, v)` with one of the two by value, and `void f(const int& e)` called with
  an element that `f` changes. The function saw (or missed) the change. Now the copy is written out, or the reference stays. Found by random programs (`experiments/migration/rulefuzz.py`). A default argument that was written
  only in a declaration was lost.
- (V104) **A Scope for texts** (`text_scopes.py`): `topstack-scopes` does not know `topstack::Str`, so every text a program made stayed until `main` ended, in earlier versions too (one program took over 5 GB).
  A function or a loop now gets a Scope when no text it makes can still have a name afterwards. Tested by random programs (`experiments/migration/textfuzz.py`).
- (V104) Conversion is 1.4 to 1.7 times faster (`tree_cache.py`). `topstack-scopes` took 2^n steps for `a + b + c + ..` of n texts.
- (V105) **Files of a project** (`public_names.py`): a function, method, class or variable that a header of the project declares keeps its name and types, in whatever file it is defined. What the tool adds
  (structs, functions) belongs to the file alone. Objects keep plain `new` and `delete` where a class from a header, code of another file or a `std` smart pointer that stays has the other half. In a file without
  `main`, only objects that the same block deletes come from HeapPool.
- (V105) **Recursive functions with buffers of their own** (`recursion.py`), when the verifier refuses them: the function gets its buffers from outside, one of each for all its calls, and keeps on a stack what it
  still needs while it calls itself. That copies these elements twice for a call. Structs kept over a call become variables; a struct that a recursive function shares goes by pointer.
- (V105) **The form the verifier reads** (`last_forms.py`, which lists them), written at the very end: `const int&` and `const int` parameters by value, parameters with a field's name, the constructor in front of the
  methods, `T x = c ? a : b;` of structs, `&q` parameters as references, steps and default values at calls.
- (V105) `text_arrays.py`: tables and fields of `const char*`. `value_arrays.py`: `std::array` that is returned, copied or given by value. Strings with `std::hex`, `std::oct` and a fill letter, `std::stoi` with a base,
  `std::unique` with a test, `auto it = std::min_element(..)`, `std::numeric_limits` of every type, numbers drawn from a distribution.
- (V105) Faster: `for (char c : std::to_string(n))` makes no text (one program: 2.0 s before, 0.6 s now, 0.6 s originally), and sorting a text counts its letters.
- (V105) **Fixed, wrong output, in earlier versions too:** a constant table that a function gives a place of (`const Rate& rate(int n) { return rates[i]; }`) was put into that function and ended with it.
- (V105) Fixed, wrong output, in earlier versions too: `((f(x, ++n)), ...)` lost its `++n` to a statement in front of it. And a `std::unordered_map` with texts as keys was gone over in another order, because a
  `topstack::Str` had another hash than the same `std::string` (`str.hpp`).
- (V105) **The rules run once more** when containers are left: what one rule makes plain can be what an earlier one was waiting for. The second run is kept only when less is left.
- (V105) `static_constants`: `static const int limit = 24;` in a function. `static_methods` also for functions that call each other. `bit_calls.py`: `std::rotl`, `rotr`, `popcount`, `has_single_bit`. `plain_decls.py`: `auto s =
  std::string{};`, and a `Node* n = &v[i];` that is only looked through. `whole_args`: `make(std::round(x), n / 2)` with its conversions written out. A `main` that ends with `return system("pause");`. A `resize` to a sum of lengths is counted in 64 bits.
  A function that another file defines (`int other();`) was declared `static`.

Not converted: arrays of `std::complex`; iterators kept in variables across changes, functions that give an iterator back, `splice`; `try` and `catch`; some templates;
destructors that do something in a class with virtual functions; `std::map` with a comparison of its own; `<regex>`, `<chrono>` dates.

Every rewrite keeps the program's behaviour, except that a failed `push` or an added null test
stops where the original would run out of memory or crash. The tool still adds null tests for
pointers; it adds none for indexes and divisions. Check the diff before keeping it.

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

Not converted: strings built with `+`, `substr`, `find`, `to_string` or streams, strings
returned by value, maps that are iterated, maps of strings or structs, and vectors of vectors.

Every rewrite keeps the program's behaviour, except that a failed `push` or an added null
check stops where the original would run out of memory or crash. Check the diff before keeping it.

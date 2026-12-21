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

Not converted: `std::string` (its uses need substr, find and `+`, which GrowBuf has no form
for) and vectors of pointers (the verifier doesn't certify a GrowBuf of pointers).

Every rewrite keeps the program's behaviour, except that a failed `push` or an added null
check stops where the original would run out of memory or crash. Check the diff before keeping it.

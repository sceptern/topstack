# topstack guide

The pieces of topstack in detail, how to use them, and how they work. The
[README](../README.md) has the overview and the rules, [BENCHMARK.md](BENCHMARK.md) the benchmarks;
[MEMORY_SAFETY.md](../MEMORY_SAFETY.md) has what is checked where.

## Contents

- [The pieces](#the-pieces): one table of headers, then each piece
- [`Stack`](#stack-one-data-stack), [`Scope`](#scope-free-everything-made-since-it-opened),
  [`Scratch`](#scratch-temporaries-by-name-results-kept-in-place)
- [`GrowBuf<T>`](#growbuft-an-array-that-grows-in-place),
  [`StackSet`](#stackset-and-the-default-stacks),
  [`StackResource`](#stackresource-the-standard-containers-on-a-stack)
- [`RecordBuf`](#recordbuf-records-of-different-sizes-back-to-back),
  [`fail` and `catch_from`](#fail-and-catch_from-return-an-error-from-any-depth)
- Links: [`Ref`](#reft-optreft-and-packedt-4-byte-links-packed-nodes),
  [`Ref16`](#ref16t-and-optref16t-2-byte-links-for-big-structures),
  [`Link8`](#link8t-and-optlink8t-1-byte-links-set-once),
  [which to use](#which-link-to-use)
- [HeapPool: `heap_new`, `heap_delete` and `Escape<T>`](#heappool-heap_new-heap_delete-and-escapet),
  [`HashMap<K, V>`](#hashmapk-v-keys-to-values-looked-up-by-index),
  [`SlotArray<T>`](#slotarrayt-positions-you-choose-each-empty-or-full),
  [`SlotPool<T>`](#slotpoolt-objects-freed-one-at-a-time),
  [Using every core](#using-every-core-parallel_for-parallel_sum-update_all),
  [`Queue<T>`](#queuet-for-threads-that-keep-running),
  [`Tracked<T>` and `SafePtr<T>`](#trackedt-and-safeptrt-pointers-that-know-when-their-object-is-gone),
  [`Inspector`](#inspector-what-the-stacks-hold)
- [Finding where Scopes go: topstack-scopes](#finding-where-scopes-go-topstack-scopes)
- [Converting new and delete: topstack-heap-convert](#converting-new-and-delete-topstack-heap-convert)
- [Tests](#tests)
- [How it works](#how-it-works)

## The pieces

| Header | What it gives you |
|---|---|
| `topstack/stack.hpp` | `Stack`, `Scope`, and `make` / `alloc` on the thread's default stack |
| `topstack/stack_set.hpp` | `StackSet`, `default_set()`, `plain_stack()` (included by `stack.hpp`) |
| `topstack/grow_buf.hpp` | `GrowBuf<T>` |
| `topstack/scratch.hpp` | `Scratch`: temporaries freed at the end of a block, results kept in place |
| `topstack/ref.hpp` | `Ref<T>`, `OptRef<T>`, `Packed<T>` |
| `topstack/ref16.hpp` | `Ref16<T>`, `OptRef16<T>` |
| `topstack/link8.hpp` | `Link8<T>`, `OptLink8<T>` |
| `topstack/records.hpp` | `RecordBuf<Kinds...>`, `Text`, `Array`: records of different sizes |
| `topstack/slot_pool.hpp` | `SlotPool<T>`: objects freed one at a time |
| `topstack/slot_array.hpp` | `SlotArray<T>`: slots at positions you choose, each empty or full |
| `topstack/str.hpp` | `Str`: a string whose characters never move |
| `topstack/hash_map.hpp` | `HashMap<K, V>`: a hash map looked up by index |
| `topstack/heap_pool.hpp` | `heap_new`, `heap_delete`, `Escape<T>`: heap objects in a pool per type, freed by Scopes |
| `topstack/parallel.hpp` | `parallel_for`, `parallel_sum`, `update_all`: loops on every core that can't race |
| `topstack/queue.hpp` | `Queue<T>`: hands values from thread to thread |
| `topstack/safe_ptr.hpp` | `Tracked<T>`, `SafePtr<T>`: pointers that know when their object is gone |
| `topstack/pmr.hpp` | `StackResource`, for the standard `std::pmr` containers |
| `topstack/fail.hpp` | `fail`, `catch_from`: return an error from any depth |
| `topstack/inspect.hpp` | `Inspector`: what each stack holds, for debugging |

### `Stack`: one data stack

A `Stack` reserves a range of address space (2 GB by default, which is also the
maximum) and commits memory as it is used, so a large reservation costs nothing until
it is touched.

```cpp
auto [stack, err] = topstack::Stack::create();          // or create(reserve, commit_step)
if (!stack) std::puts(topstack::to_string(err));

int*    one  = stack->make<int>(42);                    // constructs in place
double* many = stack->make_array<double>(1000);
void*   raw  = stack->alloc(256, 64);                   // bytes, alignment

auto [p, e] = stack->try_make<std::string>("hello");    // try_: returns the error too
```

- `make` and `alloc` return `nullptr` if the stack is out of space; the `try_` versions
  return `{pointer, error}` so you can tell *why* (`OutOfReserve` or `CommitFailed`).
- Objects with destructors (like `std::string`) get a cleanup note, and their
  destructors run, newest first, when their scope ends.
- `make_array` is for types without destructors.
- `free_top(p, bytes)` frees an allocation if it is the newest thing on the stack (it
  ends at the top), and returns whether it did. Memory freed in reverse order of
  allocation, like temporaries, can be given back early this way.
- On Linux, building with `TOPSTACK_PREFAULT` has the kernel get new memory ready ahead
  of the top on another core; see [Prefaulting](BENCHMARK.md#prefaulting).
### `Scope`: free everything made since it opened

```cpp
{
    topstack::Scope scope(*stack);      // or Scope scope; for the thread's plain stack
    ...                                 // allocate freely
}                                       // destructors run, then the top moves back
```

Underneath, a scope is `stack.mark()` when it opens and `stack.rewind(mark)` when it
closes; you can call those yourself. In debug builds, freed memory is overwritten with
`0xDD` so use-after-free bugs show up quickly.

### `Scratch`: temporaries by name, results kept in place

A `Scope` frees everything made since it opened, so a result made inside it is freed
too. `Scratch` turns this around: it is a temporary area you allocate into by name, and
everything else is kept. What plain `make` makes, in your code or in helpers that know
nothing about `Scratch`, is made where it will stay.

```cpp
#include <topstack/scratch.hpp>

Tree* build(const Input& in) {
    topstack::Scratch tmp;
    auto* work = tmp.make<Work>(in);          // temporary: freed with tmp
    Tree* t = topstack::make<Tree>(in.size()); // kept, never moves
    fill(*t, *work);                          // what fill makes with make: kept too
    return t;
}                                             // work freed here; the tree stays
```

- `tmp` has the same calls as a `Stack` (`make`, `alloc`, `make_array`, the `try_`
  versions), and `tmp.stack()` for code that takes a `Stack&`. What is made on it is
  freed at its closing brace, destructors and all, like a `Scope`, including by `fail`.
- Each thread has two scratch stacks, made on its first `Scratch`. Nested Scratches take
  turns between them, so they work at any depth of nesting or recursion, and a function
  can put its results on its caller's scratch stack (pass `tmp.stack()` down).
- Use the innermost `Scratch`: allocating on an outer one while a newer one on the same
  stack is open would have the newer one free it. Debug builds stop the program.
- Small links can't cross stacks: a `Ref` in `tmp`'s data can't point at kept data on
  the plain stack, or the other way. Link temporaries to kept data with raw pointers.
- Kept results are freed by whatever `Scope` is around the call.

### `GrowBuf<T>`: an array that grows in place

```cpp
topstack::GrowBuf<Token> tokens;              // on a stack lent by the thread's set
topstack::GrowBuf<Token> mine(*stack);        // or on a stack you choose

Token* t = tokens.push(kind, start, length);  // constructs in place; nullptr if out of space
tokens.size(); tokens[3]; for (Token& t : tokens) { ... }

topstack::GrowBuf<char> text;
char* p = text.extend(n);                     // n more elements at once, uninitialized
text.truncate(10);                            // keep the first 10 elements
text.clear();                                 // empty it; refills from the same place
```

- Elements never move, so pointers and references to them stay valid until the buffer
  is destroyed.
- Destroying the buffer destroys its elements and gives its space back.
- A buffer can be moved, for example returned from a function, and keeps growing in its
  new home. A moved-from buffer may only be destroyed or assigned to.
- A push is a compare and a store; it only leaves that fast path to commit more memory
  or to resume after being sealed.
- `extend(n)` adds `n` elements in one step without initializing them (for element
  types that need no constructor, such as bytes); it is the way to write variable-size
  records into a byte buffer. It returns `nullptr` if out of space.
- `truncate(n)` keeps the first `n` elements and destroys the rest; `clear()` destroys
  them all. Either way the buffer keeps its place, so it can be refilled without giving
  its stack back.
### `StackSet` and the default stacks

A `StackSet` owns up to 64 stacks. Stack 0 is for plain allocations; stacks 1 to 63 are
lent to growing buffers, the lowest free one first, and taken back when the buffer is
destroyed. Freed stacks keep their memory for the next buffer.

Every thread gets its own set the first time it needs one (`topstack::default_set()`),
and the stack-free forms use it: `GrowBuf<T> buf;`, `topstack::make<T>(...)`,
`topstack::alloc(...)`, `topstack::Scope scope;`. You can create your own set too:

```cpp
topstack::StackSet set(std::size_t(1) << 30, std::size_t(256) << 20);   // 1 GB plain, 256 MB buffers
topstack::GrowBuf<int> xs(set);
```

More than 63 buffers growing at once on one set is treated as a bug (most likely
buffers that are never destroyed) and stops the program. If the operating system
refuses to reserve a stack, the buffer has no stack and every push returns `nullptr`.

### `StackResource`: the standard containers on a stack

`StackResource` (in `topstack/pmr.hpp`) is a `std::pmr::memory_resource`, so the
standard `std::pmr` containers can keep their memory on a stack:

```cpp
{
    topstack::Scope scope;
    topstack::StackResource res;                    // the thread's plain stack, or res(stack)
    std::pmr::vector<int> v(&res);
    std::pmr::unordered_map<std::pmr::string, int> counts(&res);
    ...                                             // allocations are bumps of the top
}                                                   // the scope frees it all at once
```

It works like `std::pmr::monotonic_buffer_resource`, but grows in place instead of in
chunks, and frees back to any scope instead of only all at once. Freeing gives memory
back when it is the newest thing on the stack (`Stack::free_top`); everything else
waits for the scope. Three rules:

- **Destroy the containers before the scope that frees their memory ends**: declare
  them after the `Scope`, not before.
- **A growing vector leaves its old buffers behind** until the scope ends, because they
  aren't at the top any more: `reserve()` up front, or use a `GrowBuf` for big arrays.
- **One thread**, like the stack it uses. It throws `std::bad_alloc` when the stack runs
  out, as `memory_resource` requires.
This keeps ordinary C++ layout (8-byte pointers, the containers' own node formats), so
it gives topstack's allocation speed, not its smaller layouts. It is the easiest way to
move existing code onto a stack, and lets strings and vectors inside topstack nodes
live on a stack too.

### `RecordBuf`: records of different sizes, back to back

`RecordBuf` (in `topstack/records.hpp`) stores records of several kinds in one buffer,
each at its own size, like Goose's variable-size enums. Each kind is a plain struct; a
`Text` or `Array` field holds a run of chars or elements whose length is stored in the
record:

```cpp
struct Tick {};
struct Move { int32_t id; int16_t dx, dy; };
struct Say  { int32_t id; topstack::Text<uint8_t> text; };   // up to 255 chars
struct Quit { int32_t id; uint8_t code = 0; };

topstack::RecordBuf<Tick, Move, Say, Quit> log;   // its own stack, grows in place

log.push(Move{7, 1, -1});                         // 9 bytes: a tag and the fields
log.push(Say{7, "hello"});                        // 11 bytes: 1 + 4 + 1 + 5
Say s = log.push(Say{8, topstack::room(3)});      // room for 3 chars, filled after
s.text[0] = 'h'; s.text[1] = 'e'; s.text[2] = 'y';

log.for_each(topstack::overload{                  // one lambda per kind, like a match
    [&](const Tick&)   { ... },
    [&](const Move& m) { ... m.dx ... },
    [&](const Say& s)  { ... s.text.view() ... },
    [&](const Quit& q) { ... },
});
```

- **Layout:** a one-byte tag (the kind's position in the list), then the fields in
  declaration order with no padding between them. A `Text<Len>` or `Array<T, Len>` is its
  length, stored as `Len`, then its elements. `Move` takes 9 bytes where a
  `std::variant` of these four kinds takes 24.
- **Kinds are plain structs** (no constructors or base classes; default values are
  fine) of up to 32 fields, each trivially copyable or a `Text` or `Array`. The library
  finds the fields itself, with the C++20 technique Boost.PFR uses.
- **Reading:** `for_each` hands each handler a copy of the record, whose `Text`s point
  at their chars in the buffer, so they can be kept and changed. A handler missing for
  a kind is a compile error. `edit` takes records by reference and writes their fixed
  fields back.
- **Growing a record:** `log.open(Say{9, ""})` starts a record whose last `Text` or
  `Array` grows with `append` until `close()` or the end of its block, in place, since
  it is the top of its stack.
- **Undo:** `auto m = log.mark();` and later `log.truncate(m);` drop every record pushed
  after the mark.
- **No `log[i]`:** a record's position depends on the sizes before it. `bytes()` before a
  push is the record's offset, and `read_at(offset, ...)` reads it back; store offsets
  in records to link them (a `Ref` can't be a record field, since records are copied).
- **Checks:** a `Text` longer than its length type holds stops the program, in release
  builds too; using a mark another `truncate` went past, or reading while a record is
  open, is caught in debug builds.
On Goose's records benchmark (`bench/records_topstack_api.cpp`), it is as fast as the
hand-packed version, with the same 143 MB. From `bench/results/2026-11-28_records_api.txt`,
GCC / Clang: `RecordBuf` 583 / 595 ms, hand-packed 653 / 579 ms, Goose 567 / 662 ms,
Goose's expert C++ 1293 / 1207 ms (386 MB).

### `fail` and `catch_from`: return an error from any depth

`fail` (in `topstack/fail.hpp`) sends an error straight back to a caller any number of
calls up, like Goose's `return ... from`. The functions in between keep plain
signatures and check nothing:

```cpp
int parse_age(std::string_view s) {
    int v = 0;
    auto [end, ec] = std::from_chars(s.data(), s.data() + s.size(), v);
    if (ec != std::errc{} || end != s.data() + s.size()) topstack::fail("bad age");
    return v;
}
int load(std::string_view s) { return parse_age(s) + 1; }    // nothing about errors

auto r = topstack::catch_from<const char*>(load, "forty");   // or a lambda
if (r.failed) ... r.error ...                                // "bad age"
else          ... r.value ...
```

- **Which `catch_from`:** `fail(e)` goes to the innermost running `catch_from` of `e`'s
  type and skips the others, so catches of different error types can be nested. With
  none, the program stops.
- **The error** must be trivially copyable: a code, an enum, a struct of numbers, a
  string literal. On failure, `value` is default-constructed.
- **Memory:** on the way, the Scopes and GrowBufs in the functions `fail` leaves are
  ended as their destructors would end them (stacks rewound, elements destroyed,
  buffers' stacks given back), and `catch_from` rewinds the plain stack to where it was,
  freeing everything made since it began.
- **The rule:** those functions can't have other local objects with destructors (a
  `std::string`, a `std::vector`, a `unique_ptr`, a lock), since `fail` jumps over them
  with `longjmp` instead of unwinding like an exception. Objects made on a stack with
  `make()` are fine.
- **Cost:** one `setjmp` per `catch_from` and nothing per call while nothing fails. The
  bookkeeping makes each Scope and GrowBuf 32 bytes larger; `-DTOPSTACK_NO_FAIL`, for
  the whole program, removes it along with `fail.hpp`.
- **Against Goose:** Goose names the function to return from (`from load`) where
  topstack picks the `catch_from` by error type, and its compiler checks a flag after
  each call on the way instead of jumping, so it needs no bookkeeping in objects.
On Goose's calc benchmark (`bench/calc_topstack_fail.cpp`), where a quarter of the
inputs fail, it is as fast as the same parser returning error codes through every
level. From `bench/results/2026-11-29_calc_fail.txt`, GCC / Clang: `fail` 726 / 684 ms,
error codes 726 / 679 ms, Goose 664 / 682 ms, Goose's expert C++ (arena and error
codes) 721 / 695 ms, all 8.3 MB.

### `Ref<T>`, `OptRef<T>` and `Packed<T>`: 4-byte links, packed nodes

```cpp
struct Expr { std::uint8_t tag; };
struct Bin  : Expr { topstack::Ref<Expr> l, r; };            // 9 bytes
struct Num  : Expr { topstack::Packed<std::int32_t> v; };    // 5 bytes

Bin* b = topstack::make<Bin>(Expr{1}, left, right);
Expr* l = b->l.get();                 // also b->l->..., *b->l, b->l == p
```

- A `Ref<T>` is 4 bytes: the signed distance from the link to its target, as in Goose's
  self-relative references. Following it is one addition.
- **`Ref<T>` is never null, `OptRef<T>` may be,** like Goose's `T&` and `T&?`. Use
  `OptRef` where a link can be missing (a leaf's children, the end of a list) and `Ref`
  everywhere else: it skips the null check on every read and write, which makes
  link-heavy code faster (an LRU cache 7%, the interp benchmark 11% with GCC).
  `link = nullptr` and `if (link)` only compile for an `OptRef`; in debug builds, reading
  a `Ref` before it was set, or setting it to null through a pointer, stops the program.
- The target must be within 2 GB of the link, which is always true within one stack.
- Copying a link (or a struct containing one) recomputes the offset for the new place;
  copying raw bytes with `memcpy` does not.
- Links and `Packed<T>` have alignment 1, so a node made of a tag, links and `Packed`
  fields has no padding, and such nodes sit back to back on the stack.
- **Checks:** storing a target that is too far away (or at the link's own address) is
  checked in debug builds, like `assert`. Define `TOPSTACK_CHECKED_REFS` to keep the
  checks in release builds too. On the benchmarks they cost 0 to 10% (tree, with GCC), and
  24% on bintrees with Clang, where storing links is almost all the work.
### `Ref16<T>` and `OptRef16<T>`: 2-byte links for big structures

```cpp
struct Bin : Expr { topstack::Ref16<Expr> l, r; };          // 5 bytes instead of 9
```

`Ref16<T>` is used exactly like `Ref<T>`, in half the space, and `OptRef16<T>` like
`OptRef<T>`:

- A target within 16 KB of the link is stored directly in the 2 bytes.
- A farther target gets a *relay*: a 4-byte slot that holds the real offset. Each 64 KB
  region of a stack has its own relay table, found from the link's own address, so a
  `Ref16` needs no extra arguments. Relays are freed together with the data they belong
  to, including by a `Scope`.
- In structures built bottom-up, like trees whose children are made before their
  parent, almost every link is near; the benchmark trees end up with a few hundred
  relays among millions of links.
### `Link8<T>` and `OptLink8<T>`: 1-byte links, set once

```cpp
struct Tree { topstack::Packed<std::int32_t> v; topstack::OptLink8<Tree> left, right; };  // 6 bytes
Tree* t = topstack::make<Tree>(7, l, r);
t->left->v;                                     // read like a Ref
```

- A target within 64 bytes of the link is stored directly in its one byte.
- A farther target gets an *anchor*: a 4-byte `Ref` to the target, made on the stack
  right after the node, and the link's byte points at the anchor. A `Scope` frees
  anchors together with their nodes.
- An anchor can only be put right after a node while that node is the newest thing on
  its stack, so **a `Link8` gets its target when its node is made, and never changes
  after that**: it can't be assigned or copied. The node it points to can still be
  changed. Make such nodes with `make`, keep them small (an anchor has to be within 63
  bytes of its link), and don't put far links in `GrowBuf` elements; each of these is
  checked, and breaking it stops the program with a message.
- `Link8<T>` is never null, `OptLink8<T>` may be, as with `Ref` and `OptRef`.
Use it for data that is built once, bottom-up, and then read: trees, parsed
expressions, syntax trees. Children made just before their parent are almost always
within 64 bytes, so nearly every link takes one byte.

### Which link to use

Smaller links take a few more instructions to store and follow. When the data fits in
the CPU's cache, that shows and wider links are faster; when it doesn't, smaller nodes
mean fewer cache misses and can be faster too. Measured on this machine (faster
compiler of the two):

| Benchmark | Data | `Ref` (4 bytes) | `Ref16` (2 bytes) | `Link8` (1 byte) |
|---|---|---|---|---|
| bintrees | trees of at most a few MB, rebuilt millions of times | **370 ms**, 17.9 MB | 404 ms, 9.9 MB | 462 ms, **8.3 MB** |
| tree | one tree of 33 million nodes | 1120 ms, 386 MB | **872 ms**, 259 MB | 1110 ms, **202 MB** |
| interp | one expression tree, about 22 MB | 101 ms, 21.6 MB | 96 ms, 15.8 MB | **90 ms, 13.2 MB** |
| sexp | a parsed text, about 380 MB, much of it the text | **1677 ms**, 379 MB | 1725 ms, **323 MB** | (not ported) |

So: `Ref` for small, hot data or data that changes; `Ref16` for big structures;
`Link8` for the least memory on data that is built once, where it is also the fastest
on interp. On tree, `Link8` uses 22% less memory than `Ref16` but is 27% slower here
(on another machine it was faster), so measure on yours.

### HeapPool: `heap_new`, `heap_delete` and `Escape<T>`

`<topstack/heap_pool.hpp>`. A replacement for `new` and `delete`, for objects that don't
fit a stack: each type gets a pool of its own, on each thread, and a `Scope` frees what
was made inside it.

```cpp
// Outside any Scope: like new and delete.
Node* a = topstack::heap_new<Node>(1);          // constructor arguments, as with make
topstack::heap_delete(a);

// Inside a Scope: everything heap_new makes is freed at the Scope's closing brace.
{
    topstack::Scope scope;
    Node* list = nullptr;
    for (int i = 0; i < 1000; ++i) list = topstack::heap_new<Node>(i, list);
    Node* tmp = topstack::heap_new<Node>(7);
    topstack::heap_delete(tmp);                 // deleting early is allowed too
}                                               // the 1000 nodes are freed here
```

**`Escape<T>`, for an object that outlives the Scope it is made in.** It belongs to the
Scope one level out instead, and is used like a pointer:

```cpp
// Temporaries under this function's Scope; only the result leaves.
topstack::Escape<Node> sum_of(int n) {
    topstack::Scope scope;
    int sum = 0;
    for (int i = 1; i <= n; ++i) sum += topstack::heap_new<Node>(i)->value;   // freed at }
    return topstack::Escape<Node>(sum);         // owned by the caller's Scope
}

{
    topstack::Scope outer;
    topstack::Escape<Node> total = sum_of(10);  // total->value is 55
}                                               // freed here
```

With no Scope one level out, an `Escape` object belongs to nobody, like a `heap_new`
object outside any Scope: `heap_delete` it yourself. There is no way to turn a
`heap_new` pointer into an `Escape`, since its Scope rewinds it at the brace; the type
is what lets the verifier allow an `Escape` to leave a Scope and refuse a `heap_new`
pointer that does.

- **Memory only ever holds one type.** Each 4 KB page belongs to one type's pool for
  good, even after it is freed and reused, so a pointer kept past `heap_delete` reads
  another object of the same type, never some other type's bytes. A `heap_delete` of a
  pointer HeapPool didn't hand out, or one into the middle of an object, stops the
  program.
- **Deleting twice:** for an object a Scope owns, or an `Escape` object, a second
  delete stops the program. For an object made outside any Scope, it isn't caught: the
  slot goes onto the free list twice, and two later `heap_new` calls can return the same
  object. The verifier rejects double deletes in code it certifies, and
  topstack-heap-convert reports them.
- **Deleting through a base pointer** works: `heap_delete(shape)` finds the object's
  real pool and checks its vtable against the pool's type.
- **Inside a Scope, `heap_new` is a bump allocation** on that type's own stack, and the
  Scope rewinds it, running destructors first. A program that doesn't use HeapPool pays
  only a few thread-local counter updates per Scope.
- **Deleting inside a Scope gives the slot back to that Scope.** The newest object's slot is
  used again at once. The others wait, and once that type's stack would need more memory, the
  Scope that made them uses them again, so a Scope that stays open for the whole program can make
  and delete forever. Only objects made with `heap_new` whose type needs no destructor: the
  slots of the others, and of `Escape` objects, mostly wait until their Scope ends.
- **A pointer kept too long finds an object of the same type and the same Scope.** An inner
  Scope never gets an outer one's slot, and until the slot is used again the old values are
  still there. It may be a different object by then, so this is no reason to use it.
- **Memory** comes from the system in 32 MB segments, of which only what is used is made
  writable. `topstack::heap_trim()` gives this thread's empty memory back now, and
  `heap_resident_bytes()` says how much is in use.
- **Certified code** can use `heap_new`, `heap_delete` and `Escape`: the verifier checks
  that no `heap_new` pointer outlives its Scope. It also lets you delete a node you found, in a
  table or a tree: a leftover pointer can't corrupt memory, but it may lead to a newer node, and
  the report warns only about the plain cases (`verifier/README.md`, "Deleting a node you found"). A function or method that opens no Scope may make objects for its caller, such
  as a list's `push_back` that links a new node into the object; the caller's Scope owns
  them. Pointers can be compared (`p == q`), and a queue or stack of node pointers is a
  `GrowBuf` of a one-field struct (`struct NodeRef { Node* p = nullptr; };`).
  To turn an existing program's `new` and `delete` into these, see
  [topstack-heap-convert](#converting-new-and-delete-topstack-heap-convert).
- **Linux and macOS:** it uses `mmap`.

### `HashMap<K, V>`: keys to values, looked up by index

`<topstack/hash_map.hpp>`. An open-addressing hash table in TopStack memory: one control
byte per slot (empty, deleted, or 7 bits of the key's hash) and, separately, the slots,
each holding a key and its value together. A lookup walks the dense control bytes and
reads a slot only when its 7 bits match.

```cpp
topstack::HashMap<std::uint32_t, int> counts;     // or counts(my_stack_set)
int i = counts.find(key);                         // -1 when absent
if (counts.found(i)) counts.value(i) += 1;        // like it != end(), it->second
else if (!counts.put(key, 1)) return;             // false: out of memory
counts.remove(key);                               // true if it was there
int n = counts.get_or(key, 0);                    // the value, or 0 when absent
counts.for_each([](std::uint32_t k, int& v) { /* ... */ });
```

- **Lookups give an index, not an iterator.** An index never points outside the table.
  After `put`, `remove` or growth it may name a different entry; `value(i)` and `key(i)`
  stop the program if it names none.
- **Keys and values must be trivially copyable** (scalars and plain structs): growth
  copies them. Struct keys are hashed byte by byte, so they need no padding and no
  float fields; otherwise pass a hash of your own as the third template argument.
- **String keys are views:** `std::string_view` or `topstack::Text`. The map doesn't copy
  the characters, so they must outlive it, for example in a `GrowBuf`. They hash with
  Goose's string hash. `std::string` keys aren't allowed: each would be a heap allocation.
- **Memory:** the control bytes and the slots each grow on a stack of their own from a
  `StackSet` (the default one unless you pass one); while growing, the map briefly uses
  four. A map holds at most 2 GB of slots, like any stack.
- **Certified use (V65):** with scalar keys and values, the verifier certifies code that
  uses the map only through `if (!m.put(k, v)) return ...;`, `V x = m.get_or(k, d);`,
  `bool x = m.contains(k);`, `m.remove(k);`, `m.size()` and `m.clear()`, locally or through a
  `HashMap<K, V>&` parameter. The index API (`find`, `value`, `find_or_put`), `for_each` and
  struct or string keys stay outside the certified subset.

### `SlotArray<T>`: positions you choose, each empty or full

`<topstack/slot_array.hpp>`. The building block for containers that put things at
positions they compute: hash tables, ring buffers, sparse sets, grids. Unlike `GrowBuf`
(a sequence with no holes) and `SlotPool` (which picks the slot), you pick the position and
any position can be empty.

```cpp
topstack::SlotArray<Connection> slots;
if (!slots.resize(64)) return;          // 64 empty slots
slots.emplace(5, args...);              // build a Connection in slot 5, in place
if (slots.has(5)) slots.get(5).send();  // get() stops the program on an empty slot
slots.erase(5);                         // runs ~Connection on it
slots.for_each([](std::size_t i, Connection& c) { /* full slots only */ });
```

- **Every slot always holds a valid `T`**: an empty one holds a default-constructed `T`.
  As with `SlotPool`, a pointer kept past `erase` reads an empty object, never dead memory.
- **`erase` runs the destructor of the object being erased**, then builds a fresh empty
  one in its place.
- **Objects are built in place and never move**, even as the array grows, so `T` needs a
  default constructor but need not be copyable or movable.
- **Each slot has a mark byte**: 0 when empty, 1 to 255 when full. A container can keep a
  small tag of its own there (`set_mark`) and scan `marks()` without touching the slots.
- The slots and the marks each grow on a stack of their own from a `StackSet`.

### `Str`: a string whose characters never move

`<topstack/str.hpp>`. A string that can grow without moving, so pointers to its characters
stay good until it is freed or cut shorter:

```cpp
topstack::Scope s;
topstack::Str a = "user:";        // freed when s closes
topstack::Str b = "other";
a += "12345";                     // b may be in the way: then a goes on in another piece
topstack::Str k = topstack::Str::keep("for later");   // no Scope owns it: k.free() ends it
```

A `Str` is 8 bytes. Copying it gives another name for the same string; `copy()` makes a new
one. Using a string that was freed, or whose `Scope` has closed, stops the program. `s[i]` is
not checked against `size()`. Certified code can use `Str`,
except `view()`, `reader()` and `for (char c : s)`; there every `s[i]` needs `i` proved in range.

A string that grew may be in several pieces. How to use it fast:

| To | Use |
|---|---|
| go through every character | `for (char c : s)` |
| use `s[i]` in a loop, string in one piece | `std::string_view v = s.view();` then `v[i]` |
| the same, maybe in several pieces | `auto r = s.reader();` then `r[i]`, or `s.flat().view()` |
| keep a string in one piece | `s.reserve(n)` while it is empty |
| join strings many times | one string: `clear()`, then `+=` |
| sort many strings | sort their views |
| look up by string | `HashMap<Str, V>` |
| name a part of a text that stays | a `std::string_view`, no `Str` |

`view()` of a string in several pieces stops the program. Short strings made and dropped at
once are slower than `std::string`'s, which keeps them inside itself.

### `SlotPool<T>`: objects freed one at a time

For objects that don't die in stack order (cache entries, graph nodes being edited,
entities in a game), like Goose's `slot_pool`. A freed slot is reused by a later `make`.

```cpp
#include <topstack/slot_pool.hpp>

struct Node { int value = 0; Node* next = nullptr; };

topstack::SlotPool<Node> pool;           // on stacks lent by the thread's set
Node* n = pool.make(Node{1, nullptr});   // reuses the most recently freed slot, or adds one
std::size_t i = pool.make_index(2, n);   // the same, returning the slot's index
pool[i].value += 1;
pool.free(n);                            // or pool.free_index(i)
pool.index_of(n); pool.slots(); pool.live();
```

- Slots never move (they are a `GrowBuf`), so pointers to them stay valid while the
  pool lives.
- **A freed slot always holds a value of its type:** it is reset to `T{}` and later
  reused. A stale pointer to it reads whatever is there now, never freed memory: safe,
  as in Goose, but probably not what you meant. Use `SafePtr` (below) to stop instead.
- `T` needs `T{}` and move assignment. `make` returns `nullptr` if the pool is out of space.
- **Checks:** `free_index` of an index outside the pool stops the program in every
  build; a slot freed twice is caught in debug builds (`TOPSTACK_POOL_CHECKS=1` keeps that
  check in release builds).

### Using every core: `parallel_for`, `parallel_sum`, `update_all`

The rule is one line through memory, drawn at the call:

- **Older than the call:** every task may read it, and none may write it.
- **Made by the task:** its own. What it makes outside a `Scope` of its own then belongs to
  the caller's `Scope`, as in an ordinary loop.
- **The exception:** the one piece a task is handed, which is its to write.

So there are no locks, nothing to mark in the types, and the result is the ordinary loop's
for any number of threads. The verifier checks the rule and that the loop itself is safe.

```cpp
#include <topstack/parallel.hpp>

// out[i] is this task's; everything else is read-only, `out` included.
topstack::parallel_for(out, [&](std::size_t i, int& slot) { slot = work(in[i]); });

long long total = topstack::parallel_sum(n, [&](std::size_t i) { return cost(in[i]); });

// Many requests that change shared items: first read and ask, then make the changes.
topstack::update_all(accounts, requests.size(),
    [&](std::size_t i, topstack::Changes<int>& change) {
        if (accounts[requests[i].from].balance >= 10) change(requests[i].from, -10);
    },
    [](Account& a, int amount) { if (a.balance + amount >= 0) a.balance += amount; });
```

- **The work is split for you.** If the other threads are asleep, the calling thread starts
  alone and wakes them only if it expects 100 microseconds of work or more to be left after
  the first 20: waking them can take that long. If they are
  still awake from a loop just before, all start at once. The work is cut into up to 64 pieces
  a thread. Each thread takes its own share first and then helps with what is left of the
  others', so one slow element holds nobody up. Pieces end on cache-line edges, so two threads
  don't write to one line, except where there are few elements or each takes long.
- **Threads** start at the first call that needs them, stay, and sleep between calls.
  `set_parallel_threads(n)` or `TOPSTACK_THREADS=n` sets how many. A parallel call inside a
  task runs on that task's thread.
- **Whole structures can stay.** Each worker builds on a frame, a stack the calling thread owns,
  so nothing is copied or handed over, and one brace frees it all:

  ```cpp
  topstack::Scope s;
  topstack::parallel_for(trees, [&](std::size_t i, Node*& slot) {
      slot = parse(files[i]);              // plain make inside, however many nodes
      { topstack::Scope mine; ... }        // temporary objects: gone at this brace
  });
  use(trees[0]);                           // freed when s ends
  ```

  It holds for `make`; objects of `heap_new` and `Escape` still end with the task. A `Ref`,
  `Ref16` or `Link8` can't reach from a frame to an older object (another stack): use a pointer
  for that. An object that stays can't have a `GrowBuf` in it, because the buffer belongs to
  the worker; the program stops and says so.
- **`update_all` works in batches** of 65,536 requests (the last argument changes that).
  Requests of a later batch see the changes, those of the same batch don't. Changes to one
  item are made in the order of the requests, and batches are cut by count, never by time, so
  every run gives the same result. **Test again in the second function** what the first one
  tested: two requests can both see the last $10.
- **Popular neighbours are shared out.** If most changes go to items next to each other and one
  change takes long (over about 100 ns, or 50 with 8 threads, which is measured), several threads take parts of that
  range. One item always has one thread, so many changes to a single item can't be sped up.
- **A slot can hold an array.** To count with every core, give each part of the work its own counts, and add them up after:

  ```cpp
  struct Counts { int n[256] = {}; };
  // parts holds 64 Counts; step is data.size() / 64 + 1
  topstack::parallel_for(parts, [&](std::size_t p, Counts& slot) {
      std::size_t i = p * step;
      std::size_t end = i + step;
      while (i < end && i < data.size()) {
          int b = data[i];
          if (b >= 0 && b < 256) { slot.n[b] = slot.n[b] + 1; }
          i = i + 1;
      }
  });
  topstack::parallel_for(total, [&](std::size_t b, int& slot) {
      std::size_t p = 0;
      while (p < parts.size()) { if (b < 256) { slot = slot + parts[p].n[b]; } p = p + 1; }
  });
  ```
- **`parallel_sum` of doubles** is the same for any number of threads, but its last digits can
  differ from a plain loop's.

If you know networks, these are the ways to share one wire: `parallel_for` gives each task a
channel, with the cache-line edges as the gaps between them; `update_all` takes turns in time;
`parallel_sum` lets everyone talk at once and separates the totals afterwards.

### `Queue<T>`: for threads that keep running

A server has no moment when all its tasks are done, so it needs another tool. The simplest
safe server is one thread that owns the data and takes requests from a queue.
The verifier doesn't read `Queue` yet.

```cpp
#include <topstack/queue.hpp>

topstack::Queue<Request> requests(1024);     // any number of threads on either side
requests.push(r);                            // waits while it is full
Request r;
while (requests.pop(r)) handle(r);           // waits while it is empty; false once closed and empty
requests.close();                            // no more: what is in it can still be taken
```

- **It holds plain values and copies them.** Don't send a pointer to memory that its owner may
  free before the other side is done with it.
- **`try_push` and `try_pop`** return false at once where `push` and `pop` would wait.
- **Its room is allocated once,** when it is made, with an ordinary `new`: it doesn't live on a
  stack, so any thread may destroy it once no other uses it.

### `Tracked<T>` and `SafePtr<T>`: pointers that know when their object is gone

A `Tracked<T>` is a `T` with a generation number; a `SafePtr<T>` made from it checks that
number on every use. Using one after its object was destroyed (its `Scope` ended, or
its pool slot was freed) stops the program with a message, in every build.

```cpp
#include <topstack/safe_ptr.hpp>

topstack::SafePtr<Node> p;
{
    topstack::Scope scope;
    p = topstack::make<topstack::Tracked<Node>>(1, nullptr);
    p->value += 1;                  // fine
}
if (!p.alive()) { ... }             // the object is gone
p->value;                           // stops: used after its object was destroyed
```

- `*t` and `t->` reach a `Tracked<T>`'s value. A `SafePtr<Derived>` converts to a
  `SafePtr<Base>`, as raw pointers do.
- **Cost:** a generation table shared by all threads, one load and compare per use.
  Keep raw pointers for hot paths and `SafePtr` where lifetimes are hard to follow.

### `Inspector`: what the stacks hold

```cpp
#include <topstack/inspect.hpp>

topstack::Inspector insp;           // the thread's default set; or insp(set, "parser")
...
insp.report();                      // a table: each stack's role, use, memory, a hint
```

`snapshot()` returns the same numbers as data: which stacks are plain, lent to a growing
buffer or free, and how much each one uses, has committed and has in RAM.

## Finding where Scopes go: topstack-scopes

A `Scope` frees everything made since it opened, so it's safe in a function only when
nothing the function makes, or anything it calls makes, is still used after it returns.
`tools/topstack-scopes` checks that across a whole project and writes the Scopes in.
Your code doesn't change apart from the lines it adds.

It's a Clang tool, built on its own (Ubuntu: `apt install llvm-18-dev libclang-18-dev`):

```sh
cmake -S tools/topstack-scopes -B tools/topstack-scopes/build
cmake --build tools/topstack-scopes/build
tools/topstack-scopes/tests/check.sh
```

It reads your project from `compile_commands.json` (CMake writes one with
`-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`):

```sh
topstack-scopes -p build --project             # where Scopes can go
topstack-scopes -p build --project --explain   # and why each other function gets none
topstack-scopes -p build --project --fix       # write them in
```

```
tree.cpp:14: warning: nothing 'tree_local' allocates outlives it; add `topstack::Scope scope;`
use.cpp:5: warning: nothing 'use_add' allocates outlives it; add `topstack::Scope scope;`
loops.cpp:15: warning: nothing one iteration of this loop in 'many_trees' allocates outlives the iteration; add `topstack::Scope scope;`
```

A Scope goes at the start of a function body, or of a loop body when each iteration's
memory is done with by the end of the iteration. It names the stack the memory is on:
`Scope scope;` for the plain stack, `Scope scope(s);` for a `Stack&` parameter or a
global. With `--project`, naming files reports on just those (and the project's headers
they include) while still reading the whole project. Files named without `--project`
are read alone: calls into other files count as unknown code, and templates from
headers get no Scope, since other files may use them with other types. `--low-memory`
keeps one file parsed at a time: slower, same answers.

To see suggestions while building, set it as CMake's clang-tidy:
`set(CMAKE_CXX_CLANG_TIDY /path/to/topstack-scopes)`. Each file is then read alone, as
above, so it suggests fewer; `--project` is the full answer.

How it decides: for every function it works out which stacks it leaves memory on, and
whether that memory can leave it — returned, stored through a parameter or `this`, kept
in a global, passed to code it can't see. Callers get the callee's answers, round after
round across the project, until nothing changes. It follows lambdas (and what they
capture by reference), virtual calls (any override in the project), calls through
function pointers (any function of that type whose address is taken), destructors,
templates (a Scope only where every instance agrees), and indices: a number made from a
pointer difference counts as a pointer, as do numbers read from wherever such numbers
are stored.

It assumes no undefined behavior, that C library functions don't use topstack, that
function pointers and virtual calls only reach code in the project, and one thread per
stack. It doesn't yet look at `if` blocks or other plain blocks, or at stacks it can't
name at the start of the function (a local `unique_ptr<Stack>`), and code outside
`compile_commands.json` is unknown, so a function calling it gets no Scope. The Scope
is named `scope`; a function that already has a `scope` needs it renamed.


### heap_new and Escape

The tool knows HeapPool's rules. Any open Scope owns the objects `topstack::heap_new`
makes inside it, whatever stack the Scope is for, so a function or loop body gets a
Scope only when none of its heap_new objects outlives it, and then just one plain
`topstack::Scope scope;`, which serves for the heap objects and the plain stack. A
`topstack::Escape<T>` belongs to the Scope one level out. The tool counts the function's
own Scopes open at the Escape:

- two or more: the owner is inside the function, and nothing leaves it;
- one: the owner is the caller's innermost Scope, so the object is treated like a
  returned heap_new object, and a caller that keeps it inside can get a Scope;
- none: the owner depends on Scopes the tool might add, so it adds none to that
  function or its callers.

A loop body around an Escape never gets a Scope, because that Scope would become the
owner.

## Converting new and delete: topstack-heap-convert

`tools/topstack-migration/topstack_heap_convert.py` turns plain `new` and `delete` into
`topstack::heap_new` and `topstack::heap_delete`, adds the Scopes, and runs the verifier
on the result. It needs libclang for Python.

```
python3 tools/topstack-migration/topstack_heap_convert.py src.cpp -o out.cpp \
    --hoist-print-args --scopes tools/topstack-scopes/build/topstack-scopes \
    --verify verifier/certify.py --goose path/to/goose --include include \
    --drop-refused-deletes -- -std=c++20 -Iinclude
```

- The swap alone keeps what the program does: outside any Scope a heap_new object lives
  until heap_delete. `new T` becomes `heap_new<T>()`, which zeroes the object.
- Without `--auto-certify` it leaves alone, and lists, `new T[n]` and `delete[]`, placement new, `new auto`, news
  written by a macro, a new handed to a smart pointer or a class with its own destructor,
  and a delete of memory from any of those.
- Every heap_delete whose pointer, or a copy of it (a variable, a struct it was stored
  in), is used or deleted again on a path that can run after it in the same function is
  reported as a use after free or a double delete. The original program has the same
  bug. The check follows branches, loops, return and throw: a use in the other branch of
  an if, or after a return, is not reported, and a variable given a new value after the
  delete no longer counts. Reading a field through the pointer before the delete
  (`Node* next = p->next;`) makes no copy, and a null test of a freed pointer is not a
  use. The check stays inside one function: a copy handed to another function and used
  there is the verifier's to catch.
- `--scopes` lets topstack-scopes add the Scopes that are safe.
- `--verify` runs the verifier and says what each refusal means.
- `--drop-refused-deletes` removes a heap_delete the verifier refuses (the pointer was
  copied or passed on first, or made in an outer block) when a Scope opened earlier in
  the same function frees the object anyway and nothing uses it after the delete, then
  checks again. Memory then comes back at the Scope's brace, not at the delete.
- `--auto-certify` rewrites the rest of the program toward the certified subset. It also turns
  arrays (`new T[n]`, `malloc`, `T a[n]` handed to a function, `T**` tables, `std::array`,
  `std::vector`, also as class fields and function results) into `GrowBuf`s. It adds no bounds
  checks: an index the verifier cannot show to be in range is reported with its line and the
  test to write there. See `tools/topstack-migration/README.md` for the list.
- `--hoist-print-args` copies printf arguments that aren't plain locals into locals,
  since the certified subset prints only those.

`tools/topstack-migration/tests/check.sh` (set `GOOSE` for the verifier part) runs it on six
correct and eight buggy programs.

## Tests

`./test.sh` builds each test twice, normally and with AddressSanitizer and
UndefinedBehaviorSanitizer, builds three of them again with `TOPSTACK_NO_FAIL` and, where
liburing is installed, four with `TOPSTACK_PREFAULT`, then two small programs that check
plain-stack-only use and a `GrowBuf` in a global variable. The threaded headers run under
ThreadSanitizer too. It stops at the first failure.

```
tests/stack_test.cpp       Stack, alloc, marks, Scope, make, cleanups
tests/grow_buf_test.cpp    GrowBuf: growth, sealing, ownership, moving, truncate
tests/stack_set_test.cpp   StackSet, default stacks, threads, plain allocations
tests/scratch_test.cpp     Scratch: what is kept, nesting, recursion, fail, threads, the rules
tests/ref_test.cpp         Ref and Packed
tests/ref16_test.cpp       Ref16: near and far links, relays across scopes, slot reuse
tests/link8_test.cpp       Link8: near links, anchors, freeing, the rules
tests/records_test.cpp     RecordBuf: layout, Text and Array, open, edit, mark and truncate
tests/slot_pool_test.cpp   SlotPool: make, free, reuse, indices, the checks
tests/parallel_test.cpp    parallel_for, parallel_sum, update_all: splitting, order, nesting, Scopes in tasks
tests/frames_test.cpp      what tasks make and keep: Scopes, destructors, small links, many callers
tests/queue_test.cpp       Queue: order, waiting, closing, many threads
tests/safe_ptr_test.cpp    Tracked and SafePtr: Scopes, Scratch, reuse, threads
tests/inspect_test.cpp     Inspector: snapshots and reports
tests/pmr_test.cpp         StackResource with the standard pmr containers
tests/fail_test.cpp        fail and catch_from: depths, freeing, nesting, the rules
tests/prefault_test.cpp    TOPSTACK_PREFAULT: contents while the kernel populates ahead
tests/color_test.cpp       stack coloring: offsets, and Ref16 relays at a stack's far end
tests/relay_window_test.cpp  stacks that share a window: links within and between them, reuse
tests/plain_only.cpp       Scope() and make() with only stack.hpp included
tests/global_buf.cpp       a GrowBuf in a global variable exits cleanly
```

The tests that check that rule violations stop the program use `fork`, so they are
POSIX-only. The verifier has its own tests (`verifier/run_tests.py`).

## How it works

- **Stacks share windows, 16 GB of address space aligned to 16 GB:** about 3 GB of data,
  cut into 64 KB regions of which each stack has a run (up to 2 GB), and after it the
  `Ref16` relay tables for all of them. Because of the alignment, any address inside a
  stack finds its window's start by masking off the low bits. Only address space is
  reserved; nothing uses memory until it is written. Two stacks can be neighbors, so
  with checks on, links look up whose regions both ends are in.
- **Stack coloring:** each stack's data starts up to 1 MB into its first region (at most a
  sixteenth of its size), a different number of pages for each stack, so two stacks used
  side by side don't compete for the same cache slots.
- **Committing** happens in steps that start at 64 KB and double, up to 64 MB at a
  time, so a big stack needs few system calls and a small one stays small. Committed
  memory only uses RAM once it is written.
- **Allocation** is an aligned bump of the top, compared against a limit. Everything
  rare (committing, alignment above 4 KB, huge requests) is in a separate cold
  function, so the fast path stays a few instructions.
- **Prefaulting** (`TOPSTACK_PREFAULT`) doesn't touch the fast path: the limit it
  compares against stops at a watermark half a window ahead, so crossing it takes the
  slow path, which sends the next window's request (one `madvise(MADV_POPULATE_WRITE)`
  through a per-thread io_uring) and moves the watermark on. Memory freed by a `Scope`
  and used again isn't requested again.
- **Freeing** moves the top back to a mark. Objects with destructors are recorded in a
  small list of cleanup notes, run newest first. Relay tables of the 64 KB regions that
  were freed completely are cleared at the same time.
- **GrowBuf** keeps its own copy of the top while it grows, and the stack's limit is
  set to zero so any other allocation on that stack takes the slow path and seals the
  buffer first. That is what makes "only the top grows" cheap to enforce.
- **Stacks are lent by number:** a 64-bit mask of which stacks are busy, and
  `countr_zero` to find the lowest free one, which is Goose's assignment rule done at
  runtime.
- **`Ref16` relays:** a far link stores a slot number; the slot lives in the table of
  the 64 KB region the *link* is in. The first 32 slots of every region are packed
  together (256 bytes per region); a region that needs more gets its own table. When a
  region's table is full, a slot whose link no longer refers to it is reused.

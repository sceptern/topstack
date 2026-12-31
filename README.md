<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo/topstack-dark.svg">
    <img src="docs/logo/topstack-light.svg" alt="topstack logo" width="128">
  </picture>
</p>

<h1 align="center">topstack</h1>

<p align="center">
  Fast, compact memory management for C++20.<br>
  Header-only. Apache 2.0.
</p>

<p align="center">
  <a href="docs/GUIDE.md">Guide</a> ·
  <a href="docs/BENCHMARK.md">Benchmarks</a> ·
  <a href="MEMORY_SAFETY.md">Memory safety</a> ·
  <a href="verifier/README.md">Verifier</a>
</p>

topstack replaces `malloc` and `free` with a few *data stacks*. Making an object is a
pointer bump, and a `Scope` frees everything made inside it at its closing brace.
Arrays grow in place without ever moving, and links between objects take 4, 2 or even
1 byte instead of 8.

```cpp
#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <cstdio>

struct Node {
    int value;
    topstack::OptRef<Node> left, right;   // 4-byte links: the node is 12 bytes, not 24
};

Node* build(int depth) {
    if (depth == 0) return topstack::make<Node>(1, nullptr, nullptr);
    Node* l = build(depth - 1);
    Node* r = build(depth - 1);
    return topstack::make<Node>(depth, l, r);   // a pointer bump, no malloc
}

long sum(const Node* n) {
    return n ? n->value + sum(n->left.get()) + sum(n->right.get()) : 0;
}

int main() {
    topstack::Scope scope;                  // everything made below is freed at the }

    Node* root = build(20);                 // two million nodes
    std::printf("%ld\n", sum(root));

    topstack::GrowBuf<long> squares;        // a growing array on a stack of its own
    long* first = squares.push(0L);
    for (long i = 1; i < 1'000'000; ++i)
        squares.push(i * i);                // grows in place: nothing moves
    std::printf("%ld %ld\n", *first, squares[999'999]);   // first is still valid
}
```

No stack was set up by hand: each thread gets its stacks on first use.

## Why use it

- **Faster than hand-written arenas.** Across 16 benchmark programs it is 1.11x faster
  than expert C++ and 1.12x faster than Rust on average, with 1.4x less memory.
- **Smaller data.** `Ref`, `Ref16` and `Link8` are 4-, 2- and 1-byte links. A binary
  tree that takes 34 MB with pointers takes 5.5 MB with `Link8`.
- **Arrays that never move.** Pointers into a `GrowBuf` stay valid while it grows, so
  you can hold on to them.
- **Freeing is one step.** A `Scope` gives back everything made inside it at once, with
  no per-object bookkeeping.
- **Mistakes stop the program** with a message, instead of corrupting memory. A
  [verifier](verifier/README.md) can prove that code in a subset of C++ never faults.
- **Works with what you have.** `StackResource` puts the standard `std::pmr`
  containers on a stack, so you can start without changing your types.

## Install

topstack is header-only and needs C++20. With CMake:

```cmake
include(FetchContent)
FetchContent_Declare(topstack
  GIT_REPOSITORY https://github.com/sceptern/topstack.git
  GIT_TAG main)
FetchContent_MakeAvailable(topstack)

target_link_libraries(your_app PRIVATE topstack::topstack)
```

`add_subdirectory(topstack)` works too. Without CMake, add `include/` to your include
path.

Tested on Linux with GCC 13 and Clang 16 and 18 (also under AddressSanitizer,
UndefinedBehaviorSanitizer and ThreadSanitizer), on macOS with Apple Clang, and on
Windows with MSVC. The benchmarks were run on Linux.

> **Status: v0.2, experimental.** The API may still change.

## What's in it

| Piece | What it's for |
|---|---|
| `Stack`, `Scope`, `make` | a data stack; free everything made since a point |
| `Scratch` | temporaries by name, freed at the end of a block; results kept in place |
| `GrowBuf<T>` | an array that grows in place, on a stack of its own |
| `Ref`, `Ref16`, `Link8` (and `Opt...`) | 4-, 2- and 1-byte links between objects |
| `RecordBuf<Kinds...>` | records of different kinds and sizes, back to back |
| `SlotPool<T>` | objects freed one at a time, slots reused |
| `SlotArray<T>` | slots at positions you choose, each empty or full |
| `HashMap<K, V>` | a hash map: integer, plain-struct and `string_view` keys |
| `Str` | a string that grows without moving |
| `heap_new`, `heap_delete`, `Escape<T>` | heap objects in a pool per type; inside a `Scope`, freed at its closing brace |
| `parallel_for`, `parallel_sum`, `update_all` | loops on every core that can't race |
| `Queue<T>` | hands values from thread to thread |
| `Tracked<T>`, `SafePtr<T>` | pointers that stop the program if used after their object is gone |
| `StackResource` | the standard `std::pmr` containers on a stack |
| `fail`, `catch_from` | return an error from any depth |
| `Inspector` | what each stack holds, for debugging |
| `tools/topstack-scopes` | a Clang tool that finds where `Scope`s can go and writes them in |
| `tools/topstack-migration` | turns `new`/`delete` into `heap_new`/`heap_delete` |

The [guide](docs/GUIDE.md) covers each piece with examples.

## The rules

topstack is fast because it doesn't track objects one by one. In return there are four
rules. Breaking one stops the program with a message saying what happened.

1. **Only the top of a stack grows.** If you put a `GrowBuf` on a `Stack&` yourself and
   then allocate something else on that stack, the buffer can't grow again until that
   is freed. Buffers that get their own stack (the default) never hit this.
2. **Scopes free in order.** Don't use what a `Scope` made after it closes, and don't
   grow a buffer made before the `Scope` inside it, on the same stack.
3. **Build objects that contain links in place,** with `make` or `push(args...)`, not
   as local variables or temporaries. A link stores the distance to its target, so it
   has to live on the same stack:
   ```cpp
   topstack::make<Node>(1, l, r);   // fine
   buf.push(1, l, r);               // fine
   buf.push(Node{1, l, r});         // stops: the temporary isn't on the stack
   ```
4. **Don't share stacks between threads.** Each thread has its own. The parallel calls
   (`parallel_for` and the others) are the exception: their tasks may read everything
   made before the call.

## Performance

On the 16 programs of [Goose's benchmark suite](https://github.com/aardappel/goose/tree/master/bench),
against the expert C++ and Rust versions of the same programs (geometric mean):

| | Speed | Memory |
|---|---|---|
| vs expert C++ | 1.11x faster | 1.44x less |
| vs Rust | 1.12x faster | 1.40x less |

The biggest wins are on interpreters, parsers and event records: up to 2.4x faster
and 4.3x less memory. topstack loses on graph (0.25x), where C++ and Rust use a
compressed layout it has no port of, and on particles against C++ (0.78x). Against
Goose itself it runs at 0.88x the speed with the same memory.

Every program, the settings and how to rerun them: [docs/BENCHMARK.md](docs/BENCHMARK.md).

## Limits

- **Rule breaks are caught at runtime,** not at compile time, except in code the
  verifier certifies.
- **Stacks live in 16 GB windows of address space** (not memory), several to a window; one holds at most 2 GB.
  Tools that cap address space, like Valgrind or `ulimit -v`, may refuse to make stacks.
- **Memory goes back to the OS only when a stack is destroyed.**
- **`fail` leaks plain locals.** It jumps to `catch_from` with `longjmp`, so a local
  `std::string` or `std::vector` in a function it leaves is never destroyed. Use a
  `GrowBuf`, or `make` the object on a stack: topstack cleans those up.
- **Records are plain structs** of up to 32 fields, and links can't be record fields.
- **Strings and containers inside nodes** still use `malloc` unless they are `std::pmr`
  containers given a `StackResource`.
- **Benchmarked on one Linux machine.** Results vary between machines and compilers.

## Roadmap

- A Clang plugin that checks the rules at compile time, then a compiler pass that keeps
  the stack's top in a register.
- Teach AddressSanitizer about `Scope`, so use after a rewind is caught like use after
  `free`.
- `GrowBuf::pop` and `resize`, and `RecordBuf` on C++26 reflection.
- The verifier: more of `HashMap`, `Str`, `parallel_for` and `Queue`.

## Building the tests

```sh
./test.sh                        # every test, normally and with ASan and UBSan
python verifier/run_tests.py     # the verifier's checks (needs Goose and libclang 18)
```

## Credits and license

topstack's design follows the data stacks of the [Goose](https://github.com/aardappel/goose)
language. The benchmark programs and their checksums come
from Goose's benchmark suite; the files copied from it are listed in `NOTICE` and
`bench/LICENSE-goose`.

topstack is released under the Apache License 2.0; see `LICENSE` and `NOTICE`.

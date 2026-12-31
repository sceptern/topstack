# Benchmarks

topstack against Goose, expert C++, Rust, other arenas and the well-known `malloc`s.

**How to read the tables.** Every number says how topstack compares: first how many times
faster it is, then how many times less memory it uses. Above 1.00x, topstack is better;
**bold** means by 10% or more. The last row, always bold, is the average (geometric mean).
The times behind them are in
[the results file](../bench/results/2026-12-30_2256_latest.txt).

- [Against Goose, C++ and Rust](#against-goose-c-and-rust)
- [Huge pages](#huge-pages)
- [Prefaulting](#prefaulting)
- [A real library: cJSON](#a-real-library-cjson)
- [Other allocators](#other-allocators)
- [Many threads](#many-threads)
- [How it was measured](#how-it-was-measured)
- [Reproducing](#reproducing)

## Against Goose, C++ and Rust

All 16 of [Goose's own benchmarks](https://github.com/aardappel/goose/tree/master/bench),
at the largest sizes Goose's runner uses.

| Benchmark | vs Goose | vs expert C++ | vs Rust |
|---|---|---|---|
| bintrees | 0.73x / 1.00x | **1.13x** / **3.99x** | **1.23x** / **3.10x** |
| push | 0.99x / 1.00x | 1.02x / 1.00x | 1.02x / 1.00x |
| tree | **1.18x** / 0.97x | **1.24x** / **1.91x** | **1.58x** / **1.92x** |
| interp | **1.11x** / 0.98x | **1.99x** / **3.74x** | **2.09x** / **2.83x** |
| sexp | 1.06x / 0.89x | **1.74x** / **2.96x** | **1.33x** / **2.05x** |
| sum | 0.98x / 1.00x | 1.00x / 1.00x | 0.99x / 1.00x |
| strlist | 1.02x / **1.12x** | **1.27x** / 1.00x | **1.16x** / **1.14x** |
| records | 1.03x / 1.00x | **2.11x** / **2.70x** | **2.64x** / **4.29x** |
| graph | 0.93x / 1.00x | 1.03x / 1.00x | **1.13x** / 1.00x |
| words | 0.93x / 1.05x | **1.48x** / **1.26x** | **1.37x** / **1.38x** |
| particles | **1.36x** / 1.01x | **1.12x** / 1.00x | **1.38x** / 1.00x |
| lru | 0.92x / 1.00x | 0.97x / 1.02x | 1.03x / 1.00x |
| scene | 1.01x / 0.98x | **1.30x** / **1.32x** | 0.99x / 1.00x |
| calc | 0.96x / 1.00x | 1.03x / 1.00x | 0.90x / 1.00x |
| respond | 0.92x / 1.00x | **1.20x** / 1.00x | **1.41x** / 1.00x |
| blur | 0.81x / 1.00x | 0.99x / 1.00x | 0.89x / 1.00x |
| **geometric mean** | **0.99x / 1.00x** | **1.25x / 1.45x** | **1.26x / 1.41x** |

- **Against expert C++ and Rust, topstack is about 1.25x faster with 1.4x less memory.** The
  biggest wins are on interpreters, parsers and event records. It is behind on lru against
  C++, and on calc and blur against Rust.
- **Against Goose, it is even.** The largest gap is bintrees: Goose keeps the top of its
  stack in a CPU register and has no limit check, while topstack checks the limit, so a full
  stack returns null instead of crashing. Written Goose's way by hand
  (`bench/bintrees_thread.cpp`), the same program takes 25% less time than Goose. Doing that
  automatically needs compiler support; see the [roadmap](../README.md#roadmap).

<details>
<summary>Which version of each program was compared</summary>

What the fastest version on each side uses. After a semicolon: a smaller version, used for
the memory number.

| Benchmark | topstack | Goose | Expert C++ | Rust |
|---|---|---|---|---|
| bintrees | `OptRef`; `OptLink8` | 4-byte links; 1-byte links | vector arena | `Vec` arena |
| push | growing array | growing array | vector + reserve | `Vec` + reserve |
| tree | `OptRef16`; `OptLink8` | 4-byte links; 1-byte links | vector arena | `Vec` arena |
| interp | `Link8` | 4-byte links; 1-byte links | arena | `Vec` arena |
| sexp | `OptRef`; `OptRef16` | 1-byte links | arena + `string_view` | `Vec` arena |
| sum | growing array | growing array | vector + reserve | `Vec` |
| strlist | strings packed together | strings packed together | flat offsets | `Vec<&str>` |
| records | records packed together | records packed together | variant + fixed buffer | enum + `String` |
| graph | CSR; linked | CSR; linked | CSR; linked | CSR; linked |
| words | hand-written hash table; `HashMap` | hand-written hash table; dictionary | hand-written hash table; `unordered_map` | hand-written hash table; `HashMap` |
| particles | structure of arrays | array of structs | structure of arrays | array of structs |
| lru | `Ref` + hand-written hash table | slot pool + hash table | arena + hand-written hash table | hand-written hash table |
| scene | `Ref` | 4-byte links | arena + indices | arena |
| calc | `Ref16` | 2-byte links | arena + error codes | arena + `Result` |
| respond | streaming | streaming | streaming | streaming |
| blur | row pointers | row slices | row pointers | plain indexing |

Goose's 1-byte links are its `&<varint>`: 1 byte for a near target, more for a far one. CSR
(compressed sparse row) keeps all of a graph's edges in one array.

</details>

## Huge pages

By default topstack asks the system for huge pages (2 MB instead of 4 KB) for each stack's
memory beyond its first 2 MB. `TOPSTACK_NO_HUGE_PAGES` turns that off, as in every other
table on this page. Here every program gets them (Linux's `always` setting):

| Benchmark | vs topstack without them | vs expert C++ | vs Goose |
|---|---|---|---|
| tree | **1.22x** / 1.00x | **1.18x** / **1.49x** | **1.22x** / **1.50x** |
| sexp | **1.20x** / 0.99x | **1.23x** / **2.51x** | 1.09x / 0.98x |
| records | **1.30x** / 0.99x | **1.45x** / **2.69x** | 1.01x / 1.01x |
| graph (linked) | **1.11x** / 0.99x | 0.88x / 0.99x | 0.99x / 1.01x |
| words | **1.33x** / 0.99x | **1.25x** / **1.47x** | 0.90x / **1.17x** |
| lru | **1.13x** / 0.99x | 0.95x / 1.03x | 0.93x / 1.02x |
| scene | **1.28x** / 0.99x | 1.09x / **1.31x** | 1.06x / 0.97x |
| **geometric mean** | **1.22x / 0.99x** | **1.13x / 1.53x** | **1.02x / 1.08x** |

- On Ubuntu's default setting (`madvise`), only programs that ask get huge pages. topstack
  asks, so it gets the same gain there with nothing to set: **1.21x faster** on average.
- C++ gets them there only with `GLIBC_TUNABLES=glibc.malloc.hugetlb=1`, and topstack is then
  **1.15x** faster.

## Prefaulting

The first write to each new 4 KB page stops the program while the kernel maps the page.
With `TOPSTACK_PREFAULT` (opt-in; Linux 5.14 or later and liburing), a stack that has
grown past 1 MB asks the kernel to do that ahead of time, on another core.

| Benchmark | vs topstack without it |
|---|---|
| bintrees | 1.01x / 0.85x |
| push | **1.94x** / 0.98x |
| tree | **1.20x** / 0.97x |
| interp | 1.05x / 0.91x |
| sexp | **1.16x** / 0.97x |
| sum | **1.54x** / 0.99x |
| strlist | **1.36x** / 0.93x |
| records | **1.18x** / 0.97x |
| graph | 1.00x / 0.96x |
| words | **1.11x** / 0.96x |
| particles | 0.99x / 0.93x |
| lru | 1.04x / 0.91x |
| scene | **1.11x** / 0.98x |
| calc | 0.99x / 0.89x |
| respond | 0.99x / 0.89x |
| blur | **1.16x** / 0.91x |
| **geometric mean** | **1.16x / 0.94x** |

From an earlier run (`bench/results/2026-11-30_prefault.txt`).

- **It helps programs that keep filling new memory,** and does little for those that reuse
  what they have.
- **It needs 4 KB pages** (`TOPSTACK_NO_HUGE_PAGES`, or a system where huge pages are set to
  `never`) **and a free core.** Where io_uring isn't allowed, as in Docker's default profile,
  the program runs as without it.
- **To turn it on:** `-DTOPSTACK_PREFAULT=ON` with CMake, or `-DTOPSTACK_PREFAULT` on every
  file's command line plus `-luring` (Ubuntu: `apt install liburing-dev`). It changes
  `Stack`, so it must be the same in every file.
- **Destroy a stack on the thread that grew it,** as topstack's rules already ask. A
  request may otherwise still be running when its memory is unmapped, which is safe but
  can cost a little memory.

## A real library: cJSON

[cJSON](https://github.com/DaveGamble/cJSON) moved to topstack in steps, on the three files
of the nativejson-benchmark (`bench/compare_json.sh`):

- **Hooks:** cJSON's own code, unchanged, given a topstack stack through `cJSON_InitHooks`.
- **`OptRef`:** the same parser and output, with 4-byte links and text stored inside the
  nodes.
- **`Link8`:** the same with 1-byte links. The tree can be read and printed, not edited.
- **Fast:** faster number and string parsing on top. That code isn't topstack's and would
  speed up cJSON too.

**Against cJSON itself,** parse and walk:

| File | Hooks | `OptRef` | `Link8` | `OptRef`, fast | `Link8`, fast |
|---|---|---|---|---|---|
| twitter | **1.45x** / **1.11x** | **2.42x** / **1.43x** | **2.07x** / **1.43x** | **3.65x** / **1.33x** | **3.23x** / **1.33x** |
| citm_catalog | **1.45x** / **1.15x** | **2.19x** / **1.77x** | **1.95x** / **1.92x** | **3.94x** / **1.68x** | **3.43x** / **1.77x** |
| canada | **1.35x** / **1.18x** | **1.78x** / **2.84x** | **1.65x** / **3.30x** | **4.73x** / **2.75x** | **4.12x** / **3.06x** |
| **geometric mean** | **1.42x / 1.15x** | **2.11x / 1.93x** | **1.88x / 2.08x** | **4.08x / 1.83x** | **3.57x / 1.93x** |

**Against [RapidJSON](https://rapidjson.org/) 1.1.0,** with the `OptRef`, fast version:

| File and task | vs RapidJSON | vs RapidJSON, inexact numbers |
|---|---|---|
| twitter, parse and walk | **1.88x** / 1.03x | **1.94x** / 1.03x |
| citm_catalog, parse and walk | **2.12x** / **1.41x** | **2.05x** / **1.41x** |
| canada, parse and walk | **2.32x** / **1.43x** | **1.39x** / **1.45x** |
| twitter, parse, walk and print | **1.34x** / 1.00x | **1.31x** / 1.00x |
| citm_catalog, parse, walk and print | **1.60x** / **1.31x** | **1.55x** / **1.31x** |
| canada, parse, walk and print | 0.90x / **1.41x** | 0.67x / **1.39x** |
| **geometric mean** | **1.62x / 1.25x** | **1.40x / 1.25x** |

- **Memory** is the whole program's, input text included. The parsed tree alone is 4 to 7x
  smaller than cJSON's with `OptRef`, and 4 to 10x with `Link8`.
- **RapidJSON prints canada faster,** because cJSON's number format, kept here, can take
  three conversions per number.
- RapidJSON's inexact mode reads 13% of canada's numbers slightly off. Every other version
  reads them exactly.

## Other allocators

**bintrees on other C++ arenas,** each used its fastest way (`bench/compare_arenas.sh`). The
columns are three versions of topstack:

| vs | `StackResource` (8-byte pointers) | `OptRef` | `OptLink8` |
|---|---|---|---|
| `std::pmr::monotonic_buffer_resource` | **1.20x** / **1.48x** | **1.12x** / **2.86x** | 0.86x / **9.05x** |
| C++ vector arena, 32-bit indices | **1.20x** / 1.00x | **1.12x** / **1.93x** | 0.86x / **6.09x** |
| BDE `SequentialPool` | **1.24x** / **1.48x** | **1.17x** / **2.85x** | 0.90x / **9.02x** |
| BDE `SequentialAllocator` | **1.26x** / **1.48x** | **1.18x** / **2.85x** | 0.91x / **9.02x** |
| Folly `SysArena` | **1.26x** / **1.48x** | **1.18x** / **2.86x** | 0.91x / **9.05x** |
| Boost `monotonic_buffer_resource` | **1.37x** / **1.47x** | **1.29x** / **2.84x** | 0.99x / **9.00x** |
| BDE `BufferedSequentialAllocator` | **1.61x** / **1.48x** | **1.51x** / **2.85x** | **1.16x** / **9.02x** |
| **geometric mean** | **1.30x / 1.40x** | **1.22x / 2.70x** | **0.94x / 8.53x** |

- **Small links save the memory:** `OptLink8` uses 6 to 9x less than any other arena here, for
  about 6% more time on average.
- `StackResource` is topstack as a plain `std::pmr` resource. How fast it is depends on the
  CPU: on a 2-core Intel Xeon it was 17% slower than the standard library's.
- mimalloc's heaps, one per tree, aren't in the average because they are far slower:
  `OptRef` is 8.6x faster.
- Rust's `bumpalo` and protobuf's `Arena` ran in other sections: `OptRef` is 1.3x and 1.5x
  faster than them, with 1.9x and 2.9x less memory.

**bintrees on `malloc`,** against topstack with ordinary 8-byte pointers:

| vs | with mimalloc | with tcmalloc | with jemalloc | with glibc |
|---|---|---|---|---|
| C++ `new`/`delete` | **2.88x** / **1.80x** | **3.65x** / **1.22x** | **5.02x** / **1.24x** | **4.94x** / **1.96x** |
| Rust `Box` | **3.55x** / **1.81x** | **4.54x** / **1.22x** | **6.03x** / **1.25x** | **5.97x** / **1.97x** |
| LLVM `BumpPtrAllocator` | 1.02x / **1.44x** | 1.01x / **1.22x** | **1.23x** / **2.80x** | **2.19x** / 1.01x |
| **geometric mean** | **2.19x / 1.68x** | **2.55x / 1.22x** | **3.34x / 1.63x** | **4.01x / 1.58x** |

**Five programs on the two best arenas** (`bench/compare_arenas_more.sh`), first with
topstack's small links, then with the same 8-byte pointers for everyone:

| Benchmark | small links vs BDE | small links vs `std::pmr` | 8-byte pointers vs BDE | 8-byte pointers vs `std::pmr` |
|---|---|---|---|---|
| tree | **1.20x** / **2.98x** | **1.20x** / **2.98x** | 0.86x / 1.00x | 0.85x / 1.00x |
| interp | **1.68x** / **3.79x** | **1.65x** / **3.72x** | 1.06x / 1.02x | 1.04x / 1.01x |
| sexp | **1.64x** / **1.75x** | **1.61x** / **1.68x** | 0.99x / 1.05x | 0.97x / 1.00x |
| calc | 1.02x / 1.00x | 1.02x / 1.00x | 1.08x / 1.00x | 1.07x / 1.00x |
| scene | **1.30x** / **1.20x** | **1.31x** / **1.20x** | 1.01x / 1.00x | 1.02x / 1.00x |
| **geometric mean** | **1.34x / 1.88x** | **1.33x / 1.86x** | **1.00x / 1.01x** | **0.99x / 1.00x** |

- **The small links are what wins.** With the same pointers, topstack is even with both
  arenas on average, and behind them on tree.

## Many threads

Speed only, against four `malloc`s, with the fastest topstack version for each benchmark
(`bench/compare_concurrency.sh`; GCC, median of 3 passes).

**16 threads** (xmalloc: 8 producers):

| Benchmark | vs glibc | vs mimalloc | vs jemalloc | vs tcmalloc |
|---|---|---|---|---|
| threadtest | **11.6x** | **3.60x** | **8.83x** | **4.14x** |
| binary-trees | **13.9x** | **3.40x** | **6.64x** | **12.1x** |
| cache-scratch | **2.48x** | 0.93x | 0.94x | **9.17x** |
| cache-thrash | **1.10x** | 0.91x | 0.89x | **8.78x** |
| larson | 1.05x | 0.98x | 1.01x | 0.93x |
| larson-kept | 1.04x | 0.98x | 0.97x | 0.94x |
| xmalloc | **7.34x** | 0.63x | **1.17x** | **4.75x** |
| **geometric mean** | **3.21x** | **1.30x** | **1.78x** | **4.01x** |

**1 thread** (xmalloc: 1 producer):

| Benchmark | vs glibc | vs mimalloc | vs jemalloc | vs tcmalloc |
|---|---|---|---|---|
| threadtest | **12.0x** | **4.50x** | **11.7x** | **11.1x** |
| binary-trees | **9.30x** | **3.36x** | **6.02x** | **4.59x** |
| cache-scratch | 0.99x | 0.97x | 0.97x | 0.98x |
| cache-thrash | 1.03x | 1.02x | 1.03x | 1.01x |
| larson | 0.81x | 0.34x | 0.50x | 0.41x |
| xmalloc | **4.62x** | 0.89x | 0.58x | **1.37x** |
| **geometric mean** | **2.75x** | **1.29x** | **1.65x** | **1.75x** |

| Benchmark | What it does | topstack version |
|---|---|---|
| threadtest | Each thread allocates batches of 8-byte objects and frees them (Hoard). | `Scope` + `make` |
| binary-trees | The Benchmarks Game, depth 21, one tree per task. | `Scope` + `make`, `parallel_sum` |
| cache-scratch | Passive false sharing (Hoard). | `Scope` + `make` |
| cache-thrash | Active false sharing (Hoard). | `HeapPool` |
| larson | A server: threads free and replace random blocks of 8 to 1,000 bytes, then hand them to a new thread. | `SlotPool` |
| larson-kept | The same, keeping the threads. | `SlotPool` |
| xmalloc | Producers pass objects to consumers, which free them. | `SlotPool` |

- **Where objects die together, topstack is at least 3.4x faster** than every `malloc`
  (threadtest and binary-trees). On binary-trees that costs memory at 16 threads: 610 MB,
  against 132 to 368 MB.
- **Where any size is freed in any order, the best `malloc`s are ahead,** most of all on
  larson with one thread. `SlotPool` holds one C++ type per pool, so the benchmark picks one
  of 64 pools through a table of functions, a jump the CPU rarely guesses right.
- **`SlotPool` runs a slightly different program.** A pool belongs to one thread at a time,
  so in larson the pools move with the blocks, and in xmalloc consumers send objects back
  to their producer.

### Queue

`Queue` against a ring behind a `std::mutex`, passing 4 million numbers (`mpmc`):

| Producers | 1 | 2 | 4 | 8 |
|---|---|---|---|---|
| vs the mutex queue | **4.67x** | **1.77x** | **71.6x** | **173x** |

### Bank transfers with `update_all`

`update_all` changes shared data from every core with no locks: each request reads and
asks for changes, then topstack makes them in the order of the requests, so the result is
the same as a plain loop's. The test is 16 million transfers between a million accounts;
"popular" sends half of them from 16 accounts (`bench/concurrency/bank.cpp`):

```cpp
topstack::update_all(accounts, n,
    [&](std::size_t i, topstack::Changes<int>& change) {   // read, and ask for changes
        const Transfer t = transfer(i, popular);
        change(t.from, -t.amount);
        change(t.to, t.amount);
    },
    [](Account& a, int amount) { a.balance += amount; });  // make one change
```

Speed, against a `std::mutex` or a `std::atomic` for each account:

| Threads | vs mutexes | vs atomics (weaker) | popular: vs mutexes | popular: vs atomics (weaker) |
|---|---|---|---|---|
| 1 | **7.86x** | **1.11x** | **5.19x** | 0.85x |
| 2 | **6.09x** | 0.86x | **4.93x** | 0.84x |
| 4 | **7.06x** | 0.74x | **5.58x** | 0.76x |
| 8 | **7.50x** | 1.02x | **6.94x** | 0.87x |
| 16 | **4.23x** | 0.59x | **6.17x** | 0.62x |
| **geometric mean** | **6.40x** | **0.84x** | **5.72x** | **0.78x** |

- **Mutexes give the same guarantee as `update_all`:** both sides of a transfer happen
  together. **Atomics don't:** another thread can see money that has left one account and
  not reached the other.
- **Leave one hardware thread free** (`TOPSTACK_THREADS`). `update_all` slows down when it
  uses all of them, because each round waits for every thread.

## How it was measured

- One run on one machine: WSL2 (Linux 6.6) on a 16-core AMD Ryzen 9 6900HX, GCC 13.3 and
  Clang 18.1, `-O2`. Each program ran 7 times (the threaded ones 3); the first 2 of the 7 are
  warm-ups and the fastest of the rest counts. Memory is peak resident memory.
- Every program that ran printed exactly what Goose's version prints, or passed its
  benchmark's own checks.
- Programs are built with both GCC and Clang, Goose included, and each side's best build
  counts, except where a section says otherwise. The `malloc` table uses topstack's GCC
  build.
- Speed compares each side's fastest version, memory its smallest.
- topstack's particles marks its arrays as not overlapping (`__restrict`), which the C++
  version doesn't.
- Goose and topstack hash words 8 bytes at a time, C++ and Rust one byte at a time.
- Differences of a few percent are within what changes from run to run. The machine's speed
  drifts, so every ratio compares programs from the same section of the run.
- C++ programs link the C++ standard library statically, so loading it (about 2.4 MB)
  doesn't count against them; Goose and Rust programs don't pay for it either.
- Libraries: mimalloc 3.7.3, jemalloc 5.4.0, tcmalloc 2.19.3, Boost 1.93.0 and protobuf
  v34.2, the latest versions, built from source with [`--libs latest`](#reproducing); and
  Folly v2026.11.23.00, BDE 4.39.0.0 and RapidJSON 1.1.0.

## Reproducing

From `bench/`, with Goose built at `~/programming/goose/build/goose` (or set `GOOSE=`):

```sh
./report.sh                      # everything but the two arena scripts, about two hours
./report.sh --libs latest        # malloc, protobuf, arenas and concurrency, latest libraries
./report.sh hugepages json       # only these scripts
./report.sh --help               # every option
```

The output is saved in `bench/results/`.

**This page used the latest allocator libraries,** not Ubuntu's older packages, which are the
default. `--libs latest` builds mimalloc, jemalloc, tcmalloc, Boost and protobuf from source
into `~/src/topstack-latest-libs`. Only the first run is slow, and it also needs git, cmake,
autoconf, make, curl, xz and pkg-config. To test newer versions,
change the numbers at the top of `bench/latest_libs.sh` and delete that folder, since
libraries already built there are reused.

This page's run, which took 2 hours 48 minutes:

```sh
./report.sh --libs latest compare extra malloc more bumpalo suite protobuf hugepages json concurrency arenas arenas_more
```

| Script | What it runs |
|---|---|
| `compare.sh` | bintrees and push |
| `compare_more.sh` | tree, interp and sexp |
| `compare_suite.sh` | the other 11 benchmarks; `./compare_suite.sh records` runs one |
| `compare_malloc.sh` | bintrees with mimalloc, jemalloc and tcmalloc |
| `compare_extra.sh` | LLVM's allocator and `pinned_vector` |
| `compare_bumpalo.sh`, `compare_protobuf.sh` | Rust's bumpalo, and protobuf's `Arena` |
| `compare_hugepages.sh` | huge pages on and off; asks for sudo to switch the setting, then puts it back |
| `compare_json.sh` | cJSON and RapidJSON; downloads cJSON and the three files |
| `compare_arenas.sh`, `compare_arenas_more.sh` | Folly, BDE, Boost and mimalloc; downloads and builds Folly and BDE |
| `compare_concurrency.sh` | [Many threads](#many-threads); `ONLY="larson bank"` runs some |
| `compare_prefault.sh` | `TOPSTACK_PREFAULT` off and on; not part of `report.sh` |

Beyond GCC and Clang they need:

```sh
sudo apt install llvm-18-dev libmimalloc2.0 libjemalloc2 libtcmalloc-minimal4t64 libprotobuf-dev rapidjson-dev liburing-dev
git clone https://github.com/mknejp/vmcontainer.git ~/programming/vmcontainer   # for compare_extra.sh, or set VMC=
curl --proto '=https' -sSf https://sh.rustup.rs | sh        # for the Rust rows
```

`compare_extra.sh` didn't finish in this page's run because vmcontainer was missing, so
there is no `pinned_vector` row.

# Benchmarks

The full results behind the summary in the [README](../README.md#performance): every
program, every version, and the settings that change them.

## Contents

- [How they were run](#how-they-were-run)
- [Summary](#summary)
- [Times and memory](#times-and-memory)
- [Stack coloring](#stack-coloring)
- [Huge pages](#huge-pages)
- [Prefaulting](#prefaulting)
- [A real library: cJSON](#a-real-library-cjson)
- [Other allocators, on bintrees (depth 19)](#other-allocators-on-bintrees-depth-19)
- [More tree benchmarks on the best arenas](#more-tree-benchmarks-on-the-best-arenas)
- [Where the rest of Goose's speed comes from](#where-the-rest-of-gooses-speed-comes-from)
- [Many threads](#many-threads)
- [Reproducing](#reproducing)

## How they were run

All numbers are from one machine and one run: WSL2 (Linux 6.6) on a 16-core AMD Ryzen 9
6900HX, GCC 13.3 and Clang 18.1, `-O2` (`bench/results/2026-12-29_1638_latest.txt`).
That run used the latest allocator libraries, built from source by `./report.sh --libs
latest`: mimalloc 3.7.3, jemalloc 5.4.0, tcmalloc 2.19.3, Boost 1.93.0 and protobuf
v34.2, with Folly v2026.11.23.00, BDE 4.39.0.0 and RapidJSON 1.1.0. Each program ran
7 times; the first 2 runs are warm-ups and the tables show the fastest of the rest.
Memory is peak resident memory. Every program printed exactly what Goose's own version
prints.

The machine's speed varied more than usual in this run: Goose's bintrees took 265 to
361 ms in different sections. Each section measures Goose again, so compare rows within
one section. Stack coloring and prefaulting are from earlier runs, as noted there, and
the LLVM rows are from programs built for an earlier run (`compare_extra.sh` didn't run
this time; see [Reproducing](#reproducing)).

The benchmarks are all 16 of [Goose's own](https://github.com/aardappel/goose/tree/master/bench)
(`bench/` in the Goose repository), at the largest sizes Goose's runner uses. To keep
the comparison fair:

- **Every side is built with both GCC and Clang**, Goose included, and the faster
  build counts. (Which compiler wins varies a lot: Goose's blur runs 5x faster with
  Clang, its bintrees 20% faster with GCC.)
- **Every version each side has counts.** For Goose that includes its alternative
  versions (a CSR graph, a streaming respond, a dictionary for words) and, for the
  four tree benchmarks, Goose's programs rebuilt with its smallest links
  (`&<varint>`, 1 byte for a near target), which match topstack's `Link8` in memory.
  For topstack it includes all link widths and a version of words with topstack's
  `HashMap`. For C++, Goose's "expert" versions; for Rust, all of Goose's Rust versions.
- **Speed compares each side's fastest version; memory each side's smallest.**
- **Huge pages are off** for everyone, topstack included (it asks for them by default;
  the benchmark scripts build it with `TOPSTACK_NO_HUGE_PAGES`). What they add is in
  [Huge pages](#huge-pages) below.

## Summary

How many times faster topstack is / how many times less memory it uses. Above 1.00x,
topstack wins.

| Benchmark | vs Goose | vs expert C++ | vs Rust |
|---|---|---|---|
| bintrees | 0.74x / 1.00x | **1.19x / 3.94x** | **1.22x / 3.06x** |
| push | 0.99x / 1.00x | 1.00x / 1.00x | 1.03x / 1.00x |
| tree | **1.28x** / 0.97x | **1.32x / 1.91x** | **1.43x / 1.92x** |
| interp | 1.10x / 0.98x | **2.01x / 3.74x** | **2.21x / 2.83x** |
| sexp | 1.04x / 0.89x | **1.72x / 2.96x** | **1.27x / 2.05x** |
| sum | 1.00x / 1.00x | 0.97x / 1.00x | 1.02x / 1.00x |
| strlist | 0.98x / 1.12x | **1.20x** / 1.00x | 1.14x / 1.14x |
| records | 0.96x / 1.00x | **2.15x / 2.70x** | **2.41x / 4.29x** |
| graph | 0.23x / 1.00x | 0.27x / 1.00x | 0.29x / 1.00x |
| words | 0.93x / 1.05x | **1.50x / 1.26x** | **1.45x / 1.38x** |
| particles | 1.01x / 1.00x | 0.77x / 1.00x | 1.00x / 1.00x |
| lru | 0.91x / 1.00x | 0.98x / 1.02x | 0.99x / 1.00x |
| scene | 1.02x / 0.98x | **1.28x / 1.32x** | 0.98x / 1.00x |
| calc | 0.97x / 1.00x | 1.01x / 1.00x | 0.90x / 1.00x |
| respond | 0.77x / 1.00x | 0.97x / 1.00x | 1.14x / 1.00x |
| blur | 0.81x / 1.00x | 0.99x / 1.00x | 0.88x / 1.00x |
| **geometric mean** | **0.88x / 1.00x** | **1.11x / 1.45x** | **1.11x / 1.41x** |

What it shows:

- **Against Goose, Goose is ahead overall** when each side brings its best: topstack
  runs at 0.88x Goose's speed with the same memory. Most of the gap is in three places:
  - **Designs topstack has no port of:** Goose's CSR graph (more than 4x faster than
    the linked graph that topstack, like Goose's main version, builds) and its streaming
    respond. Comparing only the same data structures, topstack is within 3% of Goose's
    speed (**0.97x**) with the same memory.
  - **bintrees** (0.74x): how the allocation compiles inside the recursion, below.
  - **blur** (0.81x): Goose's loop, built with Clang, is faster than the same loop in
    C++ and Rust too. topstack's version uses the expert C++ loop and runs even with it
    (0.99x); it used to be 24% slower, because its two images sat on two stacks whose
    addresses lined up. See [Stack coloring](#stack-coloring).
- **Memory against Goose is even.** With its smallest links, Goose matches topstack's
  1-byte `Link8` (bintrees 8.5 MB each, tree 196 against 202 MB, interp 13.0 against
  13.2 MB) and is smaller on sexp (288 against 323 MB); on words, topstack's `HashMap`
  version is smaller than Goose's dictionary (399 against 417 MB). topstack is faster at
  the same memory on tree (1359 against 1637 ms) and interp (100 against 117 ms).
- **Against expert C++ and Rust: about 1.1x faster with 1.4x less memory**, and up to
  2.4x faster (records against Rust) and 4.3x less memory (records against Rust).
  topstack loses where they use a different design (CSR graph; structure-of-arrays
  particles), by 1 to 3% on sum, lru, respond and blur against C++, and by 1 to 12% on
  lru, scene, calc and blur against Rust. Comparing only the same data structures
  (leaving out their CSR and nested-vector graphs, their streaming responds and C++'s
  structure-of-arrays particles), topstack is **1.25x faster than expert C++ and 1.24x
  faster than Rust**, with the same 1.45x and 1.41x less memory.
- **With [prefaulting](#prefaulting)** (opt-in, Linux), topstack was 14% faster on these
  benchmarks for 7% more memory: about 1.02x Goose's speed overall and 1.13x on the
  same data structures.
- **Against other C++ arenas** (BDE, Folly, Boost, `std::pmr`, LLVM, protobuf,
  mimalloc's heaps), on tree-shaped data: topstack is 1.1 to 1.7x faster on five of six
  benchmarks and 7% faster on the sixth (calc), with 1.2 to 3.7x less memory (6x with
  1-byte links on bintrees). That comes from links smaller than pointers: as a plain
  allocator with the same 8-byte pointers, topstack is about even with the best of them,
  and ahead where small trees are made and thrown away. See
  [Other allocators](#other-allocators-on-bintrees-depth-19).

## Times and memory

Each cell: time, peak memory, and which version. **Bold** marks the best in a row.

| Benchmark | Goose | topstack | Expert C++ | Rust |
|---|---|---|---|---|
| **bintrees**, depth 19 | **361 ms**, 25.5 MB; `&<varint>`: 533 ms, **8.5 MB** | 486 ms, 17.9 MB (`OptRef`); 621 ms, **8.5 MB** (`OptLink8`) | 578 ms, 33.5 MB (vector arena) | 592 ms, 26.0 MB (Vec arena) |
| **push**, 64M items | **726 ms**, 498 MB | 730 ms, 497 MB | 728 ms, 498 MB (vector + exact reserve) | 751 ms, 498 MB (Vec + reserve) |
| **tree**, depth 24 | 1322 ms, 386 MB; `&<varint>`: 1637 ms, **196 MB** | **1033 ms**, 259 MB (`OptRef16`); 1359 ms, 202 MB (`OptLink8`) | 1366 ms, 385 MB (vector arena) | 1476 ms, 386 MB (Vec arena) |
| **interp**, depth 24 | 111 ms, 21.8 MB; `&<varint>`: 117 ms, **13.0 MB** | **100 ms**, 13.2 MB (`Link8`) | 202 ms, 49.4 MB (tagged union + arena) | 221 ms, 37.4 MB (Vec arena) |
| **sexp**, N = 300,000 | 1948 ms, 370 MB; `&<varint>`: 1883 ms, **288 MB** | **1805 ms**, 379 MB (`OptRef`); 1873 ms, 323 MB (`OptRef16`) | 3098 ms, 955 MB (arena + string_view) | 2292 ms, 663 MB (Vec arena) |
| **sum**, 128M items | 854 ms, 490 MB | 858 ms, 490 MB | **833 ms**, 490 MB (vector + reserve) | 878 ms, 490 MB |
| **strlist**, 8M words | **493 ms**, 216 MB | 501 ms, **192 MB** | 602 ms, 193 MB (flat offsets) | 572 ms, 219 MB (`Vec<&str>`) |
| **records**, 16M events | **530 ms, 143 MB** | 553 ms, 143 MB | 1186 ms, 386 MB (variant + fixed buffer) | 1330 ms, 612 MB (enum + String) |
| **graph**, 2M vertices | linked: 5479 ms, 155 MB; CSR: **1323 ms**, 216 MB | linked: 5768 ms, **154 MB** | CSR: 1578 ms, 215 MB; linked: 5059 ms, 154 MB | CSR: 1681 ms, 216 MB |
| **words**, 16M words | 2026 ms, 530 MB; dictionary: **1992 ms**, 417 MB | 2140 ms, 452 MB; `HashMap`: 2773 ms, **399 MB** | 3219 ms, 664 MB (open addressing) | 3094 ms, 669 MB (open addressing) |
| **particles**, 4M | 1819 ms, 93.5 MB | 1792 ms, 93.4 MB | **1378 ms**, 93.2 MB (structure of arrays) | 1799 ms, 93.4 MB |
| **lru**, 32M operations | **3062 ms**, 127 MB | 3373 ms, 127 MB (`Ref`) | 3294 ms, 130 MB (arena + open addressing) | 3342 ms, 127 MB (open addressing) |
| **scene**, depth 16 | 745 ms, **180 MB** | 729 ms, 184 MB (`Ref`) | 933 ms, 242 MB (arena + indices) | **715 ms**, 184 MB (arena) |
| **calc**, 1.6M inputs | 604 ms | 624 ms (`Ref16`) | 629 ms (arena + error codes) | **565 ms** (arena + Result) |
| **respond**, 1.6M requests | DTO: 634 ms; streaming: **504 ms** | DTO: 654 ms | streaming: 636 ms | streaming: 743 ms |
| **blur**, 8192×8192 | **427 ms** | 526 ms | 521 ms (row pointers) | 461 ms |

calc and respond use 8.4 MB in every version, blur 130 MB. words' C++ and Rust
versions hash with FNV-1a, one byte at a time; Goose and topstack use Goose's own hash,
8 bytes at a time. topstack's `HashMap` version of words is the counterpart of Goose's
dictionary version: smaller than its main version, which keeps its own open-addressed
table as Goose's main version does, and slower.

## Stack coloring

Every stack lives in a 16 GB block aligned to 16 GB, which is how a `Ref16` finds its
relay tables. Each stack's data used to start exactly at its block's start, so the same
offset in two stacks had the same low 34 address bits. Code that goes through two
stacks side by side then makes them compete for the same cache slots. Most likely this
is because AMD's Zen cores predict an L1 cache way from a hash of address bits 12 to 27,
and with huge pages even the physical addresses line up. blur's two images are two growing buffers
on two stacks, read and written at the same offsets; that is why it was 24% slower than
the same loop in C++.

Now each stack's data starts a different number of pages into its block, 0 to 1 MB,
spread so that stacks made one after another land far apart. On this machine blur's 16
passes got 20 to 25% faster, and building its two images 1.4x faster with 4 KB pages and
4x faster with huge pages (the default build); in the Nov 30 tables, blur went from
714 to 533 ms. The other benchmarks don't go through two stacks in lockstep and didn't change
beyond run-to-run noise. An Intel Xeon showed no effect either way.

## Huge pages

topstack asks the system for huge pages (2 MB instead of 4 KB) for each stack's memory
beyond its first 2 MB, so big data needs far fewer TLB entries, and turns them off for
the first 2 MB, so small stacks stay small. `TOPSTACK_NO_HUGE_PAGES` turns this off.
Goose turns them off for the first 2 MB too, but never asks for them beyond it, and
glibc's `malloc` only asks when told to (`GLIBC_TUNABLES=glibc.malloc.hugetlb=1`).

What a program gets depends on the system setting
(`/sys/kernel/mm/transparent_hugepage/enabled`). `bench/compare_hugepages.sh` runs
everything under both (`bench/results/2026-12-29_1638_latest.txt`); best of GCC and Clang.

**`madvise`** (Ubuntu's default): only programs that ask get huge pages, so Goose runs
without them. Huge pages off → on:

| Benchmark | topstack | expert C++ (with the tunable) | Goose |
|---|---|---|---|
| tree | 937 → **756 ms** (−19%) | 1275 → 1093 ms (−14%) | 1262 ms |
| sexp | 1762 → **1491 ms** (−15%) | 3151 → 2003 ms (−36%) | 1945 ms |
| records | 558 → **456 ms** (−18%) | 1182 → 657 ms (−44%) | 513 ms |
| graph | 6191 → 5451 ms (−12%) | 5546 → **4897 ms** (−12%) | 5769 ms |
| words | 2589 → **2014 ms** (−22%) | 3671 → 2580 ms (−30%) | 2310 ms |
| lru | 3875 → 3436 ms (−11%) | 3776 → **3329 ms** (−12%) | 3572 ms |
| scene | 949 → **826 ms** (−13%) | 1292 → 923 ms (−29%) | 980 ms |

**`always`**: every program gets huge pages beyond the first 2 MB without asking, Goose
and plain C++ included, so this is like for like:

| Benchmark | topstack | expert C++ | Goose |
|---|---|---|---|
| tree | **903 ms** | 1075 ms | 1122 ms |
| sexp | **1955 ms** | 2674 ms | 2141 ms |
| records | **580 ms** | 944 ms | 653 ms |
| graph | 6064 ms | **5126 ms** | 5733 ms |
| words | 1864 ms | 2420 ms | **1828 ms** |
| lru | 3420 ms | 3256 ms | **3080 ms** |
| scene | **824 ms** | 889 ms | 831 ms |

- **topstack's default is 11 to 22% faster** on these benchmarks, for 0 to 1.0% more
  memory (each stack's last huge page is backed in full), with nothing to set.
- **Under `madvise`, topstack is the fastest on five of the seven;** C++ with the
  tunable wins graph and lru. Part of that lead is that Goose doesn't ask.
- **With huge pages for everyone (`always`), topstack is the fastest on four** (tree,
  sexp, records, scene), and behind on three: Goose wins words (by 2%) and lru (11%),
  C++ wins graph (18%). This part of the run was noisier than the rest: Goose ran sexp
  and records slower here than without huge pages under `madvise`, so take the order
  on the close rows as rough.
- The main tables keep huge pages off for everyone. (With `defrag` at `madvise`, as
  here, a program that doesn't ask only gets huge pages when they're free at once; one
  that asks may wait for the system to make them.)

## Prefaulting

The first write to each new 4 KB page stops the program while the kernel finds, zeroes
and maps the page. For a program that fills hundreds of MB, that is a large part of its
time, and no allocator can avoid it. With `TOPSTACK_PREFAULT` (opt-in; Linux 5.14 or
later and liburing), a stack that has grown past 1 MB asks the kernel, through io_uring,
to do this for a window ahead of its top (an eighth of the stack, 1 to 8 MB), so a
kernel worker does it on another core while the program goes on. It only acts where
pages are 4 KB: built with `TOPSTACK_NO_HUGE_PAGES`, or on a system with transparent huge
pages set to `never`. With huge pages there are 512 times fewer faults, and it would only
use more memory.

Turn it on for the whole program: `-DTOPSTACK_PREFAULT=ON` with CMake, which also links
liburing, or `-DTOPSTACK_PREFAULT` on every file's command line plus `-luring` (Ubuntu:
`apt install liburing-dev`). It adds two members to `Stack`, so it must be the same in
every file. Where io_uring isn't allowed (Docker's default profile, old kernels), the
program runs as without it.

From `bench/results/2026-11-30_prefault.txt` (`bench/compare_prefault.sh`), huge pages
off as in the tables above; topstack's fastest version (best of GCC and Clang) and
smallest memory, without and with prefaulting:

| Benchmark | Time | Ratio | Memory |
|---|---|---|---|
| bintrees | 344 → 341 ms | 0.99x | 5.5 → 6.5 MB |
| push | 527 → 272 ms | 0.52x | 497 → 505 MB |
| tree | 818 → 679 ms | 0.83x | 202 → 208 MB |
| interp | 85 → 81 ms | 0.94x | 13.2 → 14.5 MB |
| sexp | 1599 → 1382 ms | 0.86x | 323 → 334 MB |
| sum | 825 → 536 ms | 0.65x | 490 → 496 MB |
| strlist | 483 → 356 ms | 0.74x | 192 → 207 MB |
| records | 527 → 445 ms | 0.84x | 143 → 148 MB |
| graph | 5404 → 5428 ms | 1.00x | 154 → 161 MB |
| words | 1936 → 1738 ms | 0.90x | 452 → 472 MB |
| particles | 1703 → 1714 ms | 1.01x | 93.0 → 100 MB |
| lru | 3137 → 3017 ms | 0.96x | 126 → 139 MB |
| scene | 684 → 615 ms | 0.90x | 184 → 188 MB |
| calc | 630 → 634 ms | 1.01x | 1.6 → 1.8 MB |
| respond | 626 → 631 ms | 1.01x | 1.6 → 1.8 MB |
| blur | 521 → 450 ms | 0.86x | 130 → 143 MB |
| **geometric mean** | | **0.86x** | **1.07x** |

- **14% faster overall, for 7% more memory.** Programs that write a lot of fresh
  memory gain most: push 1.9x, sum 1.5x, strlist 1.35x, tree, records, sexp and blur
  1.16 to 1.2x. Programs that keep reusing the same memory (bintrees, graph, particles,
  calc, respond) don't change.
- **Memory:** the window ahead of the top, 1.5 to 10% more; small programs pay the 1 MB
  minimum (bintrees 5.5 → 6.5 MB).
- **Applied to the Summary** (two runs combined, so approximate): about 1.02x Goose's
  speed with 0.93x its memory, 1.13x on the same data structures, and 1.28x against
  both expert C++ and Rust.
- **It needs a free core:** on a machine already busy on every core, the zeroing
  competes with the program instead of running beside it.
- A stack should be destroyed on the thread that grew it, as topstack's rules already
  ask; otherwise a request may still be running when its memory is unmapped, which the
  kernel handles safely but can cost a little memory.

## A real library: cJSON

[cJSON](https://github.com/DaveGamble/cJSON) ported three ways, on the three files of
the nativejson-benchmark (`bench/compare_json.sh`), against cJSON itself and
[RapidJSON](https://rapidjson.org/) 1.1.0:

- **Level 1, allocator hooks** (`bench/json/cjson.cpp -DHOOKS=1`): cJSON's own
  `cJSON.c`, unchanged, given a topstack stack through `cJSON_InitHooks`. `free` only
  takes back the newest allocation, and a `Scope` frees each document without
  `cJSON_Delete`.
- **Level 2, topstack layout** (`bench/json/topstack.cpp`): cJSON's parser and printer,
  same algorithm and the same output byte for byte, with a 5-byte header per value
  (`OptRef` links), keys and strings inline, no padding. cJSON's node is 64 bytes plus
  a `malloc` per string.
- **Level 3, `Link8`** (`bench/json/link8.cpp`): level 2 with 1-byte links, built
  bottom-up; parse-only (the tree can be read and printed, not edited).
- **Fast** (`-DFAST=1`): levels 2 and 3 with faster parsing code and the same output:
  `std::from_chars` and `std::to_chars` for numbers instead of cJSON's `strtod`,
  `sprintf` and `sscanf`, and 8 bytes at a time when scanning strings and whitespace.
  This code isn't topstack's; it would speed up cJSON too. Separate rows, so the layout
  and the code are measured apart.
- RapidJSON: `Parse`, `ParseInsitu`, and its default number mode, which is faster but
  reads 13% of canada's numbers one or two steps off the nearest double (a 64-bit
  integer times a power of ten, rounded twice). Every other version reads numbers
  exactly; the script checks that all of them agree.
From `bench/results/2026-12-29_1638_latest.txt`; best of GCC and Clang;
200, 100 and 10 rounds. **Parse and walk**, time and peak memory (the peak includes the
input text and about 1.2 MB for the program itself):

| | twitter (632 KB) | citm_catalog (1.7 MB) | canada (2.3 MB) |
|---|---|---|---|
| cJSON | 417 ms, 4.0 MB | 497 ms, 7.1 MB | 271 ms, 16.5 MB |
| **level 1** (hooks) | 277 ms, 3.9 MB | 335 ms, 6.2 MB | 210 ms, 14.0 MB |
| **level 2** (`OptRef`) | 171 ms, **2.8 MB** | 224 ms, 4.1 MB | 152 ms, 6.0 MB |
| **level 3** (`Link8`) | 195 ms, 3.0 MB | 247 ms, **3.9 MB** | 166 ms, **5.4 MB** |
| **level 2, fast** | **118 ms**, 3.0 MB | **122 ms**, 4.1 MB | **56 ms**, 6.0 MB |
| **level 3, fast** | 130 ms, 3.0 MB | 139 ms, **3.9 MB** | 65 ms, **5.4 MB** |
| RapidJSON `Parse` | 430 ms, 3.5 MB | 369 ms, 6.1 MB | 144 ms, 8.9 MB |
| RapidJSON `ParseInsitu` | 216 ms, 3.1 MB | 259 ms, 5.8 MB | 133 ms, 8.6 MB |
| RapidJSON, inexact numbers | 225 ms, 3.1 MB | 260 ms, 5.8 MB | 78 ms, 8.7 MB |

**The tree itself**, the bytes one parsed document uses (the same on any machine, and
for the fast builds):

| | twitter | citm_catalog | canada |
|---|---|---|---|
| cJSON | 1.87 MB | 3.88 MB | 13.4 MB |
| level 1 | 1.38 MB | 2.86 MB | 10.7 MB |
| level 2 | 0.48 MB | 0.64 MB | 1.95 MB |
| **level 3** | **0.44 MB** | **0.47 MB** | **1.28 MB** |
| RapidJSON `Parse` | 0.76 MB | 1.09 MB | 2.68 MB |
| RapidJSON `ParseInsitu` | 0.44 MB + input | 1.02 MB + input | 2.68 MB + input |

(In situ, the strings stay in the input text, which has to be kept as long as the tree.)

**Parse, walk and print:**

| | twitter | citm_catalog | canada |
|---|---|---|---|
| cJSON | 855 ms | 857 ms | 1203 ms |
| level 1 | 575 ms | 588 ms | 1062 ms |
| level 2 | 390 ms | 381 ms | 1007 ms |
| level 3 | 427 ms | 412 ms | 990 ms |
| level 2, fast | **268 ms** | **211 ms** | 253 ms |
| level 3, fast | 306 ms | 242 ms | 264 ms |
| RapidJSON, best exact | 356 ms | 335 ms | 232 ms |
| RapidJSON, inexact numbers | 349 ms | 324 ms | **172 ms** |

- **Hooks alone make cJSON 1.3 to 1.5x faster**, with no change to cJSON: allocation
  becomes a bump and freeing a document a single step. The tree also shrinks by 20 to
  26% (no `malloc` headers). Printing can use a bit more memory than with `malloc`, because
  cJSON grows its print buffer by copying it and a stack can't take back the old copies.
- **The topstack layout makes it 1.8 to 2.4x faster and 4 to 7x smaller** than cJSON,
  with the same parsing code: the gain is the memory layout alone. That is already
  1.2 to 1.3x faster than RapidJSON's fastest mode on twitter and citm_catalog.
- **Faster parsing code makes level 2 another 1.5 to 2.7x faster**, 3.5 to 4.9x faster
  than cJSON in all. cJSON's own code was its bottleneck: glibc's `strtod` on a copy of
  each number (60% of the instructions on canada), scanning one byte at a time, and
  printing each number with `sprintf`, then reading it back with `sscanf` to check it.
- **Level 2, fast, parses 1.4 to 2.1x faster than every RapidJSON mode**, including
  its inexact one, with less peak memory (3 to 30% less). With printing it is faster on
  twitter (1.3x) and citm_catalog (1.5x); RapidJSON prints canada faster, because
  cJSON's number format, kept here byte for byte, can take three conversions per number.
- **Level 3's tree is 42 to 57% smaller than RapidJSON's**, and levels 2 and 3 have the
  lowest peak memory on every file.
- `Link8` saves 8 to 34% over `OptRef` and costs 9 to 14% of the parse time (10 to 17%
  with the fast code; building bottom-up looks at each key twice).
- The fast builds' peak memory is up to 0.2 MB higher: the code for `from_chars` and
  `to_chars`, linked in statically. Their trees are the same size.

## Other allocators, on bintrees (depth 19)

The well-known C++ arenas on the same program, each node allocated before its children,
16-byte pointer nodes, and every library used both its usual way and its fastest way
(`bench/compare_arenas.sh`: Folly v2026.11.23.00, BDE 4.39.0.0, Boost 1.93.0, mimalloc
3.7.3). From the arenas section of `bench/results/2026-12-29_1638_latest.txt`, best of
GCC and Clang:

| | Time | Memory |
|---|---|---|
| **topstack `StackResource`** (`std::pmr`) | **415 ms** | 33.6 MB |
| **topstack, `OptRef`** | 438 ms | 17.9 MB |
| **topstack, `OptRef16`** | 468 ms | 9.9 MB |
| topstack, 8-byte pointers | 486 ms | 33.9 MB |
| `std::pmr::monotonic_buffer_resource`, one reused buffer | 486 ms | 49.8 MB |
| C++ vector arena with 32-bit indices (Goose's "expert" C++) | 491 ms | 33.5 MB |
| BDE `SequentialAllocator`, rewound / one per tree | 506 / 546 ms | 49.6 / 33.4 MB |
| Folly `SysArena`, cleared per tree | 509 ms | 50.1 MB |
| Bloomberg BDE `SequentialPool`, rewound per tree | 515 ms | 49.6 MB |
| `std::pmr::monotonic_buffer_resource`, one per tree | 535 ms | 33.5 MB |
| Boost `pmr::monotonic_buffer_resource`, reused buffer / one per tree | 553 / 597 ms | 49.5 / 33.2 MB |
| **topstack, `OptLink8`** | 555 ms | **5.5 MB** |
| BDE `BufferedSequentialAllocator`, one reused buffer | 662 ms | 49.6 MB |
| Folly `SysArena`, one per tree | 1161 ms | 33.6 MB |
| mimalloc heap per tree (`mi_heap_destroy`) | 3744 ms | 36.3 MB |

The rest, from the first bintrees section of the same file (Goose 361 ms; topstack
`OptRef` 486 ms and the vector arena 578 ms in that section):

| | Time | Memory |
|---|---|---|
| Rust `Vec` arena | 592 ms | 26.0 MB |
| LLVM `BumpPtrAllocator` | 1123 to 1253 ms | 33.8 MB |
| C++ new/delete | 3145 ms | 65.9 MB |
| Rust `Box` | 3658 ms | 66.0 MB |

Per-node allocation with faster `malloc`s, from the malloc section of the same file
(Goose: 351 ms):

| | Time | Memory |
|---|---|---|
| C++ new/delete with mimalloc / tcmalloc / glibc / jemalloc | 1698 / 2184 / 2829 / 3111 ms | 60 / 41 / 66 / 37 MB |
| Rust `Box` with mimalloc | 2346 ms | 60.5 MB |
| LLVM `BumpPtrAllocator` with tcmalloc / mimalloc | 541 / 570 ms | 40.5 / 48.2 MB |

- **topstack's `OptRef` is 1.11x faster than the fastest other arena** (`std::pmr` with
  a reused buffer) with a third of its memory, and `OptLink8` uses 6 to 9x less memory
  than any of them. This comes from 4-, 2- and 1-byte links, which only work because a
  stack's memory never moves.
- **As a plain allocator, `StackResource` is the fastest here.** Through the same
  `std::pmr` calls as the standard library's arena, in the same allocation order as the
  BDE, Folly and Boost programs, it is 1.17x faster than `monotonic_buffer_resource`
  with a reused buffer, 1.24x faster than BDE's pool and 1.23x faster than Folly's
  arena. That order (each node before its children) lays the tree out in the order the
  check walks it; the other topstack programs make children first, as Goose does. The
  lead depends on the CPU: on a 2-core Intel Xeon, `StackResource` was 17% slower than
  `monotonic_buffer_resource` while running 25% fewer instructions.
- Folly's `SysArena` gets 4 KB blocks from `malloc`: a new one per tree frees them all
  each time, a cleared one keeps them. Boost's `monotonic_buffer_resource` is 1.14x
  slower than the standard library's on the same program (1.5x with Boost 1.83).
  mimalloc's heaps are not bump allocators: they still sort allocations into size
  classes. With mimalloc 3.7.3 a heap per tree is also about 4.5x slower than with
  2.1.2 (1046 ms in the previous run); a separate test of the same program built
  against both versions showed the same gap.
- LLVM's allocator gets and frees its chunks through `malloc`; with glibc's `malloc` on
  this machine that makes it more than twice as slow (1222 ms in the malloc section),
  with tcmalloc it is on par with the others.
- A better `malloc` makes per-node allocation up to 1.7x faster, but it stays more than
  3x slower than an arena: freeing a tree node by node is the cost, not finding memory.
  mimalloc 3.7.3 is the fastest here but uses nearly as much memory as glibc (60 MB;
  Ubuntu's 2.1.2 used 34 MB).
- Rust's `bumpalo`, from the bumpalo section of the same file: bintrees 505 ms / 33.9 MB,
  tree 2309 ms / 770 MB, interp 279 ms / 73 MB, sexp 2130 ms / 838 MB. Its 8-byte
  references and doubling chunks cost both time and memory.
- Google's protobuf `Arena` v34.2, from the protobuf section (Goose 265 ms, topstack
  `OptRef` 365 ms, `std::pmr` with one arena per tree 449 ms): 544 ms and 50 MB with one
  arena reused for every tree, and 1404 to 1423 ms (34 MB) with a new arena or a
  `Reset()` per tree, about 3x slower than `std::pmr` used the same way.
  (`bench/compare_protobuf.sh` runs it; it needs `libprotobuf-dev`, or `./report.sh
  --libs latest` builds it.)

## More tree benchmarks on the best arenas

tree, interp, sexp, calc and scene on BDE's `SequentialPool` and
`std::pmr::monotonic_buffer_resource`, the fastest other arenas above. Each benchmark
is one program (`bench/*_arena.cpp`) built once per arena with 8-byte pointers, so the
allocator is the only difference (`bench/arena.h`): Goose's idiomatic C++ version with
`new` replaced by the arena. Next to them, topstack's own version from the main tables.
From the arenas_more section of `bench/results/2026-12-29_1638_latest.txt`
(`bench/compare_arenas_more.sh`); best of GCC and Clang:

| | topstack, 8-byte pointers | BDE `SequentialPool` | `std::pmr` | topstack's own version |
|---|---|---|---|---|
| tree | 1265 ms, 770 MB | 1265 ms, 770 MB | 1240 ms, 770 MB | **1010 ms, 259 MB** (`OptRef16`) |
| interp | 186 ms, 48.8 MB | 196 ms, 50.0 MB | 193 ms, 49.1 MB | **114 ms, 13.2 MB** (`Link8`) |
| sexp | 3048 ms, 635 MB | 3316 ms, 664 MB | 3229 ms, 635 MB | **2046 ms, 379 MB** (`OptRef`) |
| calc | **751 ms** | 828 ms | 839 ms (reused buffer), 888 ms | 777 ms (`Ref16`) |
| scene | 1068 ms, 220 MB | 1069 ms, 220 MB | 1116 ms, 221 MB | **818 ms, 184 MB** (`Ref`, one array) |

- **As a plain allocator, topstack is about even with both.** On tree and scene the
  three are within 5% of each other. It is ahead on sexp (6 to 9%), and on interp (4 to
  5%) and calc (10 to 12%), where small trees are made and thrown away for every input. (In the
  previous runs tree swapped places between two runs, so differences of a few percent
  there are within how much a 770 MB benchmark varies.)
- **topstack's own versions are 1.23 to 1.71x faster** than either arena on tree,
  interp, sexp and scene, with 1.2 to 3.7x less memory: 2-byte links on tree, 1-byte
  links on interp.
- calc's trees are small enough to stay in the CPU's cache, so smaller links don't help
  there: topstack's own version, with 2-byte links, is 3% slower than with pointers.

## Where the rest of Goose's speed comes from

On `bintrees`, the remaining gap is how the allocation compiles inside the recursion,
not the allocator's design. Goose's allocation is a plain bump: each stack has a guard
region after it and the kernel backs pages as they are first touched, so there is no
limit check, and Goose passes the stack's top into each function and returns it, so it
stays in a CPU register for the whole recursion. topstack's `alloc` keeps the top in
memory and checks the limit, so a full stack returns null instead of crashing.

Written Goose's way by hand (`bench/bintrees_thread.cpp`: the top passed through calls,
no check), the same benchmark runs in **259 ms with GCC, 28% faster than Goose** (361 ms
in the same section). With Clang it takes 492 ms, because Clang doesn't inline the
recursive calls. Removing only the check from topstack, as an experiment, gained 0 to 9%
with GCC and up to 22% with Clang, so the check is only part of the gap; the rest is
still under investigation. Getting this automatically needs compiler support; see the
[roadmap](../README.md#roadmap).

## Many threads

Seven well-known multithreaded allocation benchmarks (`bench/compare_concurrency.sh`),
each run with glibc's malloc, mimalloc, jemalloc and tcmalloc, and with the fastest
TopStack version for it, and a bank-transfer test for `update_all`
([below](#bank-transfers-with-update_all)). Same machine as above, Ubuntu 24.04's packages for the three
other mallocs, GCC 13.3, median of 3 passes (`bench/results/2026-12-29_1909.txt`; xmalloc
and mpmc from `2026-12-29_2236.txt`, a rerun after both were fixed: xmalloc no longer
times setting up each producer's pools, and mpmc sends 4 million numbers, not 20). The
tables show 1 and 16 threads; the results file has 2, 4 and 8 too.

| Benchmark | What it does | TopStack version |
|---|---|---|
| larson | A server: threads free and replace random blocks (8 to 1,000 bytes), then hand them to a new thread (Larson and Krishnan, 1998, as in mimalloc-bench). larson-kept keeps the threads. | `SlotPool` |
| xmalloc | Producers pass objects to consumers, which free them (xmalloc-test). | `SlotPool` |
| threadtest | Each thread allocates batches of 8-byte objects and frees them (Hoard). | `Scope` + `make` |
| cache-scratch | Passive false sharing (Hoard). | `Scope` + `make` |
| cache-thrash | Active false sharing (Hoard). | `HeapPool` |
| binary-trees | The Benchmarks Game, depth 21, one tree per task; also a `std::pmr` arena per tree. | `Scope` + `make`, `parallel_sum` |
| mpmc | Numbers through a bounded queue, against a ring behind a `std::mutex`. | `Queue` |
| bank | Transfers between a million accounts (TinySTM and STAMP), against a mutex or an atomic per account. bank-popular sends half from 16 accounts. | `update_all` |

Speed, lower is better (ms) except larson and xmalloc (million operations a second,
higher is better). **Bold** marks the best in a column.

| | glibc | mimalloc | jemalloc | tcmalloc | TopStack |
|---|---|---|---|---|---|
| threadtest, 1 / 16 threads | 1956 / 532 | 765 / 163 | 1838 / 372 | 1840 / 186 | **161 / 45** |
| binary-trees, 1 / 16 threads | 18357 / 9746 | 6338 / 2567 | 11478 / 4692 | 8668 / 7934 | **1840 / 692** |
| larson, 1 / 16 threads | 28.6 / 87.5 | **58.2 / 105.2** | 40.6 / 97.3 | 43.5 / 101.9 | 21.6 / 84.7 |
| larson-kept, 16 threads | 83.1 | **99.7** | 86.0 | **99.7** | 75.3 |
| cache-scratch, 1 / 16 threads | **1817** / 904 | 1859 / **413** | 1830 / 415 | 1892 / 3327 | 2579 / 597 |
| cache-thrash, 1 / 16 threads | 1706 / **346** | 1699 / 386 | 1676 / 412 | 1689 / 3083 | **1581** / 379 |

The `std::pmr` arena on binary-trees took 2682 / 1161 ms.

Peak memory at 16 threads: larson 94 MB with glibc, 125 with mimalloc, 106 with
jemalloc, 61 with tcmalloc and 75 with `SlotPool`; binary-trees 368, 153, 172 and 137 MB
with the mallocs, 130 with the `std::pmr` arena and **610 MB with TopStack**, which keeps
each task's whole tree in one stack until the task ends. xmalloc uses 18 to 79 MB with
every allocator, and the other benchmarks under 10 MB.

xmalloc and mpmc, 1 / 8 producers:

| | glibc | mimalloc | jemalloc | tcmalloc | TopStack |
|---|---|---|---|---|---|
| xmalloc, million ops/s | 5.6 / 9.5 | 26.3 / **130.9** | 18.5 / 31.4 | 21.3 / 19.0 | **31.3** / 63.7 |

| | `std::mutex` queue | TopStack `Queue` |
|---|---|---|
| mpmc, ms | 381 / 103509 | **109 / 619** |

What it shows:

- **Where objects die together, TopStack is 3.6 to 3.7x faster than the fastest malloc
  at 16 threads:** threadtest (45 against mimalloc's 163 ms) and binary-trees (692
  against 2567 ms; 1.7x faster than a `std::pmr` arena per tree). On binary-trees that
  costs memory: 610 MB against 130 to 368.
- **`Queue` stays fast as producers are added**, 109 to 619 ms from 1 to 8 producers,
  where the mutex queue goes from 0.4 seconds to 1 minute 44.
- **On xmalloc, `SlotPool` is the fastest with up to 2 producers** (31.3 and 53.7
  million operations a second, against mimalloc's 26.3 and 48.0), close behind mimalloc
  at 4 (77.2 against 87.0), and half its speed at 8 (63.7 against 130.9). It is 1.5 to 9x
  faster than glibc, jemalloc and tcmalloc at every count.
- **On larson, where any size is freed in any order, the mallocs are ahead.** `SlotPool`
  is about even with glibc at 16 threads (84.7 against 87.5) and 13 to 20% behind
  mimalloc, jemalloc and tcmalloc, with less memory than all but tcmalloc. larson asks
  for a random size each time, and TopStack's pools are one C++ type per size, so the
  benchmark picks one of 64 pools through a table of functions, a call the processor
  guesses wrong almost every time; malloc picks its size class with arithmetic. With
  every block one size, `SlotPool` was 1.7x faster than glibc on a 4-core machine.
- **On false sharing, TopStack is about even on cache-thrash and behind on
  cache-scratch.** At 16 threads cache-thrash takes 346 to 412 ms with everything but
  tcmalloc (`HeapPool` 379); on cache-scratch `Scope` + `make` takes 597 ms against 413
  and 415 for mimalloc and jemalloc, and 42% longer than glibc with one thread. tcmalloc
  is 8 to 9x slower than the rest on both.
- **The `SlotPool` rows run a slightly different program.** A `SlotPool` belongs to one
  thread at a time, so in larson each slice's pools go to the next thread with the slice,
  and in xmalloc consumers send objects back to the producer that made them. No thread
  frees another thread's memory, which is what the malloc rows are tested on. `Scope` +
  `make` needs objects that die in order, so larson and xmalloc have no version with it.

### Bank transfers with `update_all`

`update_all` changes shared data from every core with no locks: each request first reads
and asks for changes, then TopStack makes them, each item on one thread, in the order of
the requests, so the result is the same as a plain loop's for any number of threads. The
bank test from transactional-memory papers (the "bank" test in TinySTM and STAMP) shows it
best: 16 million transfers of 1 to 100 between a million accounts, every final balance
checked against the other versions. bank-popular sends half the transfers from 16
accounts. From `bench/concurrency/bank.cpp`:

```cpp
topstack::update_all(accounts, n,
    [&](std::size_t i, topstack::Changes<int>& change) {   // read, and ask for changes
        const Transfer t = transfer(i, popular);
        change(t.from, -t.amount);
        change(t.to, t.amount);
    },
    [](Account& a, int amount) { a.balance += amount; });  // make one change
```

Against it: a `std::mutex` per account, locking the lower-numbered account first so two
transfers can't wait on each other forever, which is what most C++ code writes first; and
a `std::atomic` balance per account changed with `fetch_add`. The atomic version is a
lower bound, not a fair rival: the two sides of a transfer are two separate changes, so
another thread can see money that has left one account and not yet reached the other.

Same machine, median of 3 passes (`bench/results/2026-12-29_2338.txt`), ms, lower is
better:

| | 1 thread | 8 threads | 16 threads |
|---|---|---|---|
| bank: `std::mutex` per account | 1841 | 471 | 349 |
| bank: `std::atomic` per account | 397 | 69 | **52** |
| bank: TopStack `update_all` | **297** | **64** | 123 |
| bank-popular: `std::mutex` per account | 1733 | 651 | 628 |
| bank-popular: `std::atomic` per account | 364 | **68** | **59** |
| bank-popular: TopStack `update_all` | **357** | 91 | 125 |

Memory: 50 MB with the mutexes, 10 with atomics, 12 with `update_all`.

- **`update_all` is 2.8 to 7.4x faster than a mutex per account** at every thread count,
  with the same guarantee: each transfer's two changes count as one, and the balances
  come out the same as a plain loop's.
- **Atomics are faster with 2 or more threads**, without that guarantee, except at 8
  threads on bank, where `update_all` is slightly ahead (64 against 69 ms). With one
  thread `update_all` is the fastest of the three.
- **`update_all` slows down only when it uses every hardware thread.** On this 16-thread
  laptop, bank took 59 ms with 15 threads and 114 ms with 16. Each batch takes two rounds,
  and a round ends only when every thread has checked in, so when the system pauses one
  thread, the whole round waits for it. Atomics have no rounds and don't slow down. Until
  this is fixed, leave one hardware thread free (`TOPSTACK_THREADS`).

## Reproducing

From `bench/`, with Goose built at `~/programming/goose/build/goose` (or set `GOOSE=`):

```sh
./report.sh
```

runs everything but the two arena scripts (about two hours) and saves the
output in `bench/results/`. `./report.sh --help` lists the options:

- `./report.sh hugepages json` runs just those two scripts, and so on.
- `./report.sh --arenas` runs the two arena scripts.
- `./report.sh --libs latest` uses the latest mimalloc, jemalloc, tcmalloc, Boost and
  protobuf instead of Ubuntu's, built from source by `./latest_libs.sh` into
  `~/src/topstack-latest-libs` (the first build takes a while). With no script named it
  runs the four scripts that use them (malloc, protobuf, arenas and concurrency); the results file
  name ends in `_latest`. This page's run was
  `./report.sh --libs latest compare extra malloc more bumpalo suite protobuf hugepages json arenas arenas_more`.

The scripts are `compare.sh` (bintrees, push, std::pmr, Goose's C++ and Rust),
`compare_extra.sh` (LLVM's allocator and `pinned_vector`), `compare_malloc.sh`
(mimalloc, jemalloc, tcmalloc), `compare_more.sh` (tree, interp, sexp),
`compare_bumpalo.sh` (Rust's bumpalo), `compare_suite.sh` (the other 11 benchmarks;
`./compare_suite.sh records` runs one), `compare_protobuf.sh` (protobuf's Arena),
`compare_hugepages.sh` (huge pages on and off, under both system settings; it asks for
sudo to switch the setting and puts it back), `compare_json.sh` (cJSON and RapidJSON;
it downloads cJSON and its three JSON files), `compare_arenas.sh` (Folly, BDE, Boost and
mimalloc on bintrees; it downloads and builds Folly and BDE, and needs the packages
listed at its top), `compare_arenas_more.sh` (tree, interp, sexp, calc and scene on
BDE and `std::pmr`), and `compare_concurrency.sh` (the benchmarks in
[Many threads](#many-threads), about half an hour on 16 cores; `ONLY="larson bank"`
runs some). `compare_prefault.sh` (`TOPSTACK_PREFAULT` off and on; it needs
liburing) runs on its own, not from `report.sh`. Requirements beyond GCC and Clang:

```sh
sudo apt install llvm-18-dev libmimalloc2.0 libjemalloc2 libtcmalloc-minimal4t64 libprotobuf-dev rapidjson-dev liburing-dev
git clone https://github.com/mknejp/vmcontainer.git ~/programming/vmcontainer   # for compare_extra.sh, or set VMC=
curl --proto '=https' -sSf https://sh.rustup.rs | sh        # for the Rust rows
```

C++ programs are linked with `-static-libstdc++` so that loading the C++ standard
library (about 2.4 MB) doesn't count against them; Goose and Rust programs don't pay
it either. Each section of a run measures Goose again, and the machine's speed drifts
over a run (by up to 10% in most runs, more in the latest), so compare rows within one
section. Every script builds Goose and the C++ versions with both GCC and Clang, and
Goose's tree benchmarks also with `&<varint>` links (`*_goose_varint`).

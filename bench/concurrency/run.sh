#!/bin/sh
# bench/concurrency/run.sh: builds the concurrency benchmarks and runs them all.
#
#   cd bench/concurrency && ./run.sh            # full run: about 10 minutes on 4 cores with glibc and jemalloc,
#                                               # likely 20 to 30 on 16 cores with all four mallocs
#   ./report.sh concurrency                     # the same from bench/, saved with the other results
#   QUICK=1 ./run.sh                            # small sizes, one pass: checks it all works (about 1 minute)
#
# Settings (environment):
#   THREADS="1 2 4 8"   thread counts (default: 1, 2, 4, ... up to the number of cores, and that number)
#   REPEAT=3            passes; each table shows the median
#   ONLY="larson binary-trees"   run only these (names: larson xmalloc threadtest cache-scratch
#                                 cache-thrash binary-trees mpmc bank)
#   CXX=g++             compiler (clang++ works too)
#   MI= JE= TC=         paths to libmimalloc / libjemalloc / libtcmalloc_minimal .so, if not in LIBDIR
#   LIBDIR=/usr/lib/x86_64-linux-gnu
# mimalloc, jemalloc and tcmalloc are put in with LD_PRELOAD, as bench/compare_malloc.sh does;
# any that isn't installed is skipped. To install them once (Ubuntu):
#   sudo apt install libmimalloc2.0 libjemalloc2 libtcmalloc-minimal4t64
#
# Results: results/summary-<time>.md (tables) and results/raw-<time>.jsonl (every run).
#
# The benchmarks, rewritten from their published descriptions (compare rows within a table,
# not with papers), each with malloc and with the fastest TopStack version we found:
#   larson         Larson and Krishnan (1998), as in mimalloc-bench: a server whose threads free
#                  and replace random blocks (8 to 1,000 bytes), then hand them to a new thread.
#                  larson-kept: the same with the threads kept.          TopStack: SlotPool
#   xmalloc        xmalloc-test: producers pass objects to consumers, which free them.  SlotPool
#   threadtest     Hoard: each thread allocates batches of 8-byte objects and frees them.  Scope + make
#   cache-scratch  Hoard: passive false sharing.                         Scope + make
#   cache-thrash   Hoard: active false sharing.                          HeapPool
#   binary-trees   the Benchmarks Game, depth 21; also a std::pmr arena per tree.
#                                                                        Scope + make, parallel_sum
#   mpmc           4 million numbers through a bounded queue: topstack::Queue against a ring
#                  behind a std::mutex, which slows down sharply when many threads share it.
#   bank           the bank-transfer test from transactional-memory papers: 16 million transfers
#                  between a million accounts, against a mutex per account and atomics.
#                  bank-popular: half the transfers come from 16 accounts.   update_all
# Full run: larson about 2 minutes, binary-trees about 4, the others about 1 each (mpmc up to
# 10 on 16 cores, where the mutex queue is slow).
#
# Read them fairly:
#   - larson and xmalloc ask for any size, and TopStack's pools are one type per size, so the
#     TopStack version picks one of 64 types per operation through a table of functions
#     (common.hpp). With random sizes the processor guesses that call wrong almost every time;
#     malloc finds its size class with arithmetic. That is why glibc leads larson.
#   - A SlotPool belongs to one thread at a time, so its rows run a slightly different program:
#     in larson each slice's pools go to the next thread with the slice, and in xmalloc
#     consumers send objects back to the producer that made them. No thread frees another
#     thread's memory, which is what the malloc rows are tested on. Say so when quoting them.
#     Each SlotPool buffer reserves 16 GB of address space (not memory): fine up to about
#     32 threads, too much for ThreadSanitizer or Valgrind at 4.
#   - Scope + make needs objects that die in order, so larson and xmalloc have no Scope version.
#   - Blocks are left unzeroed, as malloc leaves them. The other TopStack versions are still in
#     the sources, behind -DALLOC_HEAP, -DALLOC_SCOPE and -DALLOC_SLOT.
#   - Every program prints a checksum; the run reports PROBLEMS if two rows disagree.
set -e
cd "$(dirname "$0")"
CXX=${CXX:-g++}
I=${TOPSTACK:-../../include}
[ -f "$I/topstack/heap_pool.hpp" ] || { echo "no topstack/heap_pool.hpp under $I"; exit 1; }
F="-std=c++20 -O2 -DNDEBUG -static-libstdc++ -static-libgcc -DTOPSTACK_NO_HUGE_PAGES -pthread -I$I"
B=build
mkdir -p $B results
echo "building with $CXX..."
# One TopStack version per benchmark: the fastest one in our runs.
for p in larson xmalloc; do
    $CXX $F -DALLOC_SYS $p.cpp -o $B/${p}_sys
    $CXX $F -DALLOC_SLOT $p.cpp -o $B/${p}_slot
done
for p in threadtest cache_scratch cache_thrash binarytrees; do
    $CXX $F -DALLOC_SYS $p.cpp -o $B/${p}_sys
done
$CXX $F -DALLOC_SCOPE threadtest.cpp -o $B/threadtest_scope
$CXX $F -DALLOC_SCOPE cache_scratch.cpp -o $B/cache_scratch_scope
$CXX $F -DALLOC_HEAP cache_thrash.cpp -o $B/cache_thrash_heap
$CXX $F -DALLOC_PMR binarytrees.cpp -o $B/binarytrees_pmr
$CXX $F -DALLOC_SCOPE -DUSE_PARALLEL binarytrees.cpp -o $B/binarytrees_scopepar
$CXX $F -DQ_TOPSTACK mpmc.cpp -o $B/mpmc_topstack
$CXX $F mpmc.cpp -o $B/mpmc_mutex
for v in topstack locks atomic; do $CXX $F -DBANK_$(echo $v | tr a-z A-Z) bank.cpp -o $B/bank_$v; done

LIBDIR=${LIBDIR:-/usr/lib/x86_64-linux-gnu}
find_lib() { ls $LIBDIR/$1 2>/dev/null | head -1; }
export MI=${MI:-$(find_lib 'libmimalloc.so*')}
export JE=${JE:-$(find_lib 'libjemalloc.so*')}
export TC=${TC:-$(find_lib 'libtcmalloc_minimal.so*')}
export CXX
exec python3 run.py

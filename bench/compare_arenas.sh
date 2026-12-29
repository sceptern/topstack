#!/bin/sh
# bintrees (depth 19, as in compare.sh) with four more well-known C++ arenas, next to
# topstack and the standard library's:
#   Folly       folly::SysArena (v2026.11.23.00): a new one per tree, or one clear()ed
#   mimalloc    mi_heap (2.1.2): a heap per tree, freed with mi_heap_destroy;
#               mi_heap_malloc, or mi_heap_malloc_small
#   BDE         Bloomberg's bdlma (4.39.0.0): SequentialAllocator per tree, or one
#               rewind()ed; BufferedSequentialAllocator on a reused buffer; the
#               non-virtual SequentialPool, rewind()ed
#   Boost       boost::container::pmr::monotonic_buffer_resource (1.83), like the
#               standard one: per tree, or on a reused buffer
# Every program must print the same as topstack's.
#
# Needs, once (Ubuntu 24.04):
#   sudo apt install libmimalloc-dev libboost-container-dev cmake ninja-build \
#     libboost-context-dev libboost-filesystem-dev libboost-program-options-dev \
#     libboost-regex-dev libboost-system-dev libboost-thread-dev libgoogle-glog-dev \
#     libgflags-dev libdouble-conversion-dev libfmt-dev libevent-dev libssl-dev \
#     zlib1g-dev libfast-float-dev
# Downloads and builds, once, into bin/libs: Folly's source (configured with CMake, then
# only the two objects its arena links against: malloc detection and number tables;
# the arena itself is header code, compiled with each program's compiler) and BDE's
# source (its bsls, bslma, bslmf, bslscm, bsla, bdlma and bdlscm packages, as a static
# library; the allocators' allocate() is header code too).
# C++ programs link libstdc++ statically, as in compare.sh. mimalloc is linked as the
# shared library Ubuntu ships (there is no static one), which also makes it the
# program's malloc; bintrees makes no other allocations that matter.
# Run from the bench folder. About 15 minutes the first time (the downloads), 5 after.
set -e
B=bin/arenas
L=bin/libs
D=${BT_DEPTH:-19}            # depth; BT_DEPTH=... to change (not D: shells often set it)
F="-std=c++20 -O2 -DNDEBUG -static-libstdc++ -static-libgcc -DTOPSTACK_NO_HUGE_PAGES"
# Newer mimalloc or Boost than Ubuntu's: point these at your own builds, for example
#   MI_FLAGS="-I$HOME/src/mimalloc/include -L$HOME/src/mimalloc/build -Wl,-rpath,$HOME/src/mimalloc/build -lmimalloc"
#   BOOST_FLAGS="-I$HOME/src/boost-1.93.0"   (its container library is header-only by 1.93)
MI_FLAGS=${MI_FLAGS:--lmimalloc}
BOOST_FLAGS=${BOOST_FLAGS:--Wl,-Bstatic -lboost_container -Wl,-Bdynamic}
mkdir -p $B $L

# --- Folly ---
if [ ! -f $L/folly-objs/ToAscii.o ]; then
    [ -d $L/folly ] || git clone -q --depth 1 --branch v2026.11.23.00 https://github.com/facebook/folly.git $L/folly
    mkdir -p $L/folly/_build $L/folly-objs
    (cd $L/folly/_build && cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=20 -DBUILD_TESTS=OFF .. > cmake.log 2>&1 \
        || { echo "Folly's cmake failed: see $L/folly/_build/cmake.log (missing packages?)"; exit 1; })
    (cd $L/folly/_build && ninja folly/memory/CMakeFiles/folly_memory_malloc_obj.dir/Malloc.cpp.o \
                                 folly/lang/CMakeFiles/folly_lang_to_ascii_obj.dir/ToAscii.cpp.o > /dev/null)
    cp $L/folly/_build/folly/memory/CMakeFiles/folly_memory_malloc_obj.dir/Malloc.cpp.o $L/folly-objs/Malloc.o
    cp $L/folly/_build/folly/lang/CMakeFiles/folly_lang_to_ascii_obj.dir/ToAscii.cpp.o $L/folly-objs/ToAscii.o
fi
FOLLY="-I $L/folly -I $L/folly/_build"
FOLLYLIB="$L/folly-objs/Malloc.o $L/folly-objs/ToAscii.o"

# --- BDE ---
BDEINC=""
if [ ! -f $L/libbde_subset.a ]; then
    [ -d $L/bde ] || git clone -q --depth 1 --branch 4.39.0.0 https://github.com/bloomberg/bde.git $L/bde
fi
for d in $L/bde/groups/bsl/* $L/bde/groups/bdl/*; do [ -d $d ] && BDEINC="$BDEINC -I $d"; done
BDEDEF="-DBDE_BUILD_TARGET_OPT -DBDE_BUILD_TARGET_MT"
if [ ! -f $L/libbde_subset.a ]; then
    mkdir -p $L/bde-objs
    for pkg in bsl/bsls bsl/bslma bsl/bslmf bsl/bslscm bsl/bsla bdl/bdlma bdl/bdlscm; do
        for f in $L/bde/groups/$pkg/*.cpp; do
            case $f in *.t.cpp|*.g.cpp) continue;; esac
            g++ -std=c++20 -O2 -DNDEBUG $BDEDEF $BDEINC -c $f -o $L/bde-objs/$(basename $f .cpp).o
        done
    done
    ar rcs $L/libbde_subset.a $L/bde-objs/*.o
fi

# --- the programs ---
for cxx in g++ clang++; do
    c=${cxx%++}; [ $c = g ] && c=gcc
    $cxx $F -DBENCH_N=$D -I ../include bintrees_ref.cpp -o $B/ts_optref_$c
    $cxx $F -DBENCH_N=$D -I ../include bintrees_ref16.cpp -o $B/ts_optref16_$c
    $cxx $F -DBENCH_N=$D -I ../include bintrees_link8.cpp -o $B/ts_optlink8_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=2 -I ../include bintrees_topstack.cpp -o $B/ts_ptr_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=2 -I ../include bintrees_pmr.cpp -o $B/ts_stackresource_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=0 bintrees_pmr.cpp -o $B/std_pmr_pertree_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=1 bintrees_pmr.cpp -o $B/std_pmr_reused_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=1 bintrees.cpp -o $B/cpp_vector_arena_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=0 $FOLLY bintrees_folly.cpp $FOLLYLIB -o $B/folly_pertree_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=1 $FOLLY bintrees_folly.cpp $FOLLYLIB -o $B/folly_cleared_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=0 bintrees_mimalloc.cpp $MI_FLAGS -o $B/mi_heap_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=1 bintrees_mimalloc.cpp $MI_FLAGS -o $B/mi_heap_small_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=0 $BDEDEF $BDEINC bintrees_bde.cpp $L/libbde_subset.a -o $B/bde_seq_pertree_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=1 $BDEDEF $BDEINC bintrees_bde.cpp $L/libbde_subset.a -o $B/bde_seq_rewound_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=2 $BDEDEF $BDEINC bintrees_bde.cpp $L/libbde_subset.a -o $B/bde_buffered_reused_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=3 $BDEDEF $BDEINC bintrees_bde.cpp $L/libbde_subset.a -o $B/bde_pool_rewound_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=0 bintrees_boost.cpp $BOOST_FLAGS -o $B/boost_pmr_pertree_$c
    $cxx $F -DBENCH_N=$D -DVARIANT=1 bintrees_boost.cpp $BOOST_FLAGS -o $B/boost_pmr_reused_$c
done

expect=$(./$B/ts_optref_gcc | md5sum)
for b in $B/*_gcc $B/*_clang; do
    [ "$(./$b | md5sum)" = "$expect" ] || { echo "WRONG OUTPUT: $b"; exit 1; }
done
echo "CPU: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ *//'), $(nproc) cores"
echo
echo "== bintrees, depth $D, every arena (all outputs match)"
python3 timeit.py --exact-rss $B/*_gcc $B/*_clang

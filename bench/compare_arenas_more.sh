#!/bin/sh
# Five more of Goose's benchmarks on the two strongest arenas from compare_arenas.sh,
# next to topstack: tree, interp, sexp, calc and scene, each one program (*_arena.cpp)
# built once per arena, so the allocator is the only difference (see arena.h):
#   *_ts_ptr    topstack, Stack::alloc, with 8-byte pointers like the others
#   *_bde       Bloomberg's bdlma::SequentialPool (BDE 4.39.0.0), rewind()ed per input
#   *_pmr       std::pmr::monotonic_buffer_resource, memory from new/delete
#   calc_pmr_buf  the same on one reused buffer, its fastest form
# and topstack's own version of each (*_ts: smaller links, and for tree and scene one
# array that grows in place; tree_ts16 and interp_ts8 with 2- and 1-byte links, the
# fastest on those two), for what the layout adds. Every program must print the same as
# topstack's own. Sizes are those of compare_more.sh and compare_suite.sh.
# ./compare_arenas_more.sh tree interp runs only those.
# BDE is fetched and built into bin/libs as in compare_arenas.sh (reused if it is
# there). Run from the bench folder. About 10 minutes, 5 more the first time.
set -e
B=bin/arenas_more
L=bin/libs
TD=${TD:-24}; ID=${ID:-24}; SN=${SN:-300000}; CN=${CN:-1600000}; SD=${SD:-16}
F="-std=c++20 -O2 -DNDEBUG -static-libstdc++ -static-libgcc -DTOPSTACK_NO_HUGE_PAGES -I ../include"
mkdir -p $B $L

# --- BDE (as in compare_arenas.sh) ---
[ -f $L/libbde_subset.a ] || [ -d $L/bde ] || git clone -q --depth 1 --branch 4.39.0.0 https://github.com/bloomberg/bde.git $L/bde
BDEINC=""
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
BENCHES=${*:-tree interp sexp calc scene}
size_of() { case $1 in tree) echo $TD;; interp) echo $ID;; sexp) echo $SN;; calc) echo $CN;; scene) echo $SD;; esac; }
for cxx in g++ clang++; do
    c=${cxx%++}; [ $c = g ] && c=gcc
    for b in $BENCHES; do
        n=$(size_of $b)
        rm -f $B/${b}_*-$c
        $cxx $F -DBENCH_N=$n ${b}_topstack.cpp -o $B/${b}_ts-$c
        $cxx $F -DBENCH_N=$n -DARENA=0 ${b}_arena.cpp -o $B/${b}_ts_ptr-$c
        $cxx $F -DBENCH_N=$n -DARENA=1 $BDEDEF $BDEINC ${b}_arena.cpp $L/libbde_subset.a -o $B/${b}_bde-$c
        $cxx $F -DBENCH_N=$n -DARENA=2 ${b}_arena.cpp -o $B/${b}_pmr-$c
        case $b in
            tree)   $cxx $F -DBENCH_N=$n tree_ref16.cpp -o $B/tree_ts16-$c ;;
            interp) $cxx $F -DBENCH_N=$n interp_link8.cpp -o $B/interp_ts8-$c ;;
            calc)   $cxx $F -DBENCH_N=$n -DARENA=3 calc_arena.cpp -o $B/calc_pmr_buf-$c ;;
        esac
    done
done

[ -x bin/peakrss ] || { mkdir -p bin; cc -O2 peakrss.c -o bin/peakrss; }
for b in $BENCHES; do
    expect=$(./$B/${b}_ts-gcc | md5sum)
    for p in $B/${b}_*; do
        [ "$(./$p | md5sum)" = "$expect" ] || { echo "WRONG OUTPUT: $p"; exit 1; }
    done
done
echo "CPU: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ *//'), $(nproc) cores"
echo "(all outputs match topstack's, which match Goose's)"
for b in $BENCHES; do
    echo
    echo "== $b"
    python3 timeit.py --exact-rss $B/${b}_*-gcc $B/${b}_*-clang
done

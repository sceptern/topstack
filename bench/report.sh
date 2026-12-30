#!/bin/sh
# Runs the comparisons and saves the output, for the report. ./report.sh --help for usage.
DEFAULT="compare extra malloc more bumpalo suite protobuf hugepages json concurrency"
ALL="$DEFAULT arenas arenas_more"
LATEST_USES="malloc protobuf arenas concurrency"

usage() {
    cat <<'HELP'
Usage: ./report.sh [--libs system|latest] [SCRIPT...]

Runs comparison scripts in this folder and saves their output to
bench/results/<date>.txt.

Which scripts (as a name or --name; several allowed):
  compare       compare.sh: bintrees against Goose, its C++ and Rust versions, and pmr
  extra         compare_extra.sh: LLVM's BumpPtrAllocator and pinned_vector (needs llvm-18-dev)
  malloc        compare_malloc.sh: new/delete and Rust Box with mimalloc, jemalloc, tcmalloc
  more          compare_more.sh: Goose's tree, interp and sexp benchmarks
  bumpalo       compare_bumpalo.sh: Rust with the bumpalo arena (needs cargo)
  suite         compare_suite.sh: the rest of Goose's benchmark suite
  protobuf      compare_protobuf.sh: Google's protobuf Arena
  hugepages     compare_hugepages.sh: huge pages on and off (asks for sudo once, at the start)
  json          compare_json.sh: cJSON with topstack, against cJSON and RapidJSON
  concurrency   compare_concurrency.sh: larson, xmalloc, Hoard's tests, binary-trees and a
                queue on several threads, against the mallocs (10 to 30 minutes)
  arenas        compare_arenas.sh: Folly, mimalloc heaps, BDE, Boost pmr
  arenas_more   compare_arenas_more.sh: five more benchmarks on the strongest arenas
  --arenas      both arena scripts
With no script named: everything except the two arena scripts (about an hour and three
quarters), or, with --libs latest, the four scripts that use those libraries: malloc
protobuf arenas concurrency.

Which library versions:
  --libs system   Ubuntu's packages (the default)
  --libs latest   the latest mimalloc, jemalloc, tcmalloc (gperftools), Boost and
                  protobuf, built by ./latest_libs.sh into ~/src/topstack-latest-libs
                  (LATEST_LIBS_DIR=... to change). The first build takes a while, mostly
                  for protobuf; later runs reuse it. Only malloc, protobuf, arenas and
                  concurrency use these libraries; the results file name ends in _latest.

Examples:
  ./report.sh                         everything but the arenas, Ubuntu's libraries
  ./report.sh --arenas                both arena scripts
  ./report.sh --libs latest           malloc, protobuf, arenas and concurrency, latest libraries
  ./report.sh --libs latest malloc    compare_malloc.sh alone, latest libraries
  ./report.sh hugepages json          just those two
  ./report.sh concurrency             the multithreaded benchmarks alone

A script that fails is noted and skipped. compare_hugepages.sh reuses the builds of
compare.sh, compare_more.sh and compare_suite.sh; compare_malloc.sh and
compare_protobuf.sh reuse those of compare.sh.
HELP
}

libs=system
WANT=""
while [ $# -gt 0 ]; do
    case $1 in
        -h|--help) usage; exit 0;;
        --libs) [ $# -ge 2 ] || { echo "--libs needs system or latest"; exit 1; }; libs=$2; shift;;
        --libs=*) libs=${1#--libs=};;
        --arenas) WANT="$WANT arenas arenas_more";;
        --*) WANT="$WANT ${1#--}";;
        *) WANT="$WANT $1";;
    esac
    shift
done
case $libs in system|latest) ;; *) echo "--libs takes system or latest, not '$libs'"; exit 1;; esac
if [ -z "$WANT" ]; then
    if [ $libs = latest ]; then WANT=$LATEST_USES; else WANT=$DEFAULT; fi
fi
WANT=$(echo $WANT)
for w in $WANT; do
    case " $ALL " in *" $w "*) ;; *) echo "unknown script: $w (./report.sh --help lists them)"; exit 1;; esac
done

LIBS_USED="Ubuntu's packages"
if [ $libs = latest ]; then
    ./latest_libs.sh || { echo "latest_libs.sh failed; see the logs in ${LATEST_LIBS_DIR:-$HOME/src/topstack-latest-libs}"; exit 1; }
    . bin/latest_libs.env
    for w in $WANT; do
        case " $LATEST_USES " in *" $w "*) ;; *) echo "note: $w doesn't use these libraries, so --libs latest changes nothing for it";; esac
    done
fi

# Ask for sudo now rather than an hour in, and keep it fresh.
keepalive=""
case " $WANT " in *" hugepages "*)
    if [ "${HUGE_ALWAYS:-1}" = 1 ] && sudo -v; then
        while sleep 60; do sudo -n -v 2> /dev/null || break; done &
        keepalive=$!
    fi;;
esac

mkdir -p results
out=results/$(date +%Y-%m-%d_%H%M)
[ $libs = latest ] && out=${out}_latest
out=$out.txt
{
    echo "topstack comparison, $(date)"
    rev=$(git rev-parse --short HEAD 2> /dev/null) && { git diff --quiet HEAD 2> /dev/null || rev="$rev, with local changes"; }
    echo "topstack: ${rev:-unknown}"
    echo "machine: $(uname -sr), $(nproc) cores"
    echo "compilers: $(g++ --version | head -1); $(clang++ --version | head -1)"
    echo "libraries: $LIBS_USED"
    echo "scripts: $WANT"
    for w in $WANT; do
        s=./compare_$w.sh
        [ $w = compare ] && s=./compare.sh
        echo
        $s || echo "($s failed)"
    done
} 2>&1 | tee "$out"
[ -n "$keepalive" ] && kill $keepalive 2> /dev/null
echo
echo "saved to bench/$out"

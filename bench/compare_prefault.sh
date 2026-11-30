#!/bin/bash
# Measures TOPSTACK_PREFAULT: every topstack program of the summary benchmarks, built
# with GCC and Clang, without and with prefaulting, at the sizes compare_suite.sh,
# compare.sh and compare_more.sh use. Huge pages off, as in the README's tables
# (prefaulting only acts where pages are 4 KB). Prints each benchmark's time and peak
# memory (topstack's fastest version, smallest memory, as the summary counts them) and
# the geometric means, and saves it all in bench/results.
#
#   bench/compare_prefault.sh          (QUICK=1: tiny sizes, to check it runs)
set -e
cd "$(dirname "$0")"
command -v clang++ >/dev/null || { echo "needs clang++"; exit 1; }
B=bin/prefault; rm -rf $B; mkdir -p $B
gcc -O2 peakrss.c -o bin/peakrss

# Is prefaulting going to happen here? (io_uring allowed, pages 4 KB)
cat > $B/probe.cpp <<'E'
#include <topstack/stack.hpp>
#include <cstdio>
int main() {
    bool ring = topstack::os::Prefaulter::of_this_thread() != nullptr;
    std::printf("io_uring %s, pages %s\n", ring ? "available" : "NOT available (prefaulting does nothing)",
                topstack::os::small_pages() ? "4 KB" : "huge");
}
E
g++ -std=c++20 -DTOPSTACK_PREFAULT -DTOPSTACK_NO_HUGE_PAGES -I ../include $B/probe.cpp -o $B/probe -luring
./$B/probe

F="-std=c++20 -O2 -DNDEBUG -static-libstdc++ -static-libgcc -DTOPSTACK_NO_HUGE_PAGES -I ../include"
q() { if [ -n "$QUICK" ]; then echo $(( $1 / $2 )); else echo $1; fi; }
# group  name  source  defines (comma-separated)
LIST="
bintrees  bt_ptr       bintrees_topstack.cpp     -DBENCH_N=$(q 19 2),-DVARIANT=2
bintrees  bt_u32       bintrees_topstack.cpp     -DBENCH_N=$(q 19 2),-DVARIANT=3
bintrees  bt_ref       bintrees_ref.cpp          -DBENCH_N=$(q 19 2)
bintrees  bt_ref16     bintrees_ref16.cpp        -DBENCH_N=$(q 19 2)
bintrees  bt_link8     bintrees_link8.cpp        -DBENCH_N=$(q 19 2)
push      push         push_topstack.cpp         -DBENCH_N=$(q 64000000 1000)
tree      tree         tree_topstack.cpp         -DBENCH_N=$(q 24 2)
tree      tree_ref16   tree_ref16.cpp            -DBENCH_N=$(q 24 2)
tree      tree_link8   tree_link8.cpp            -DBENCH_N=$(q 24 2)
interp    interp       interp_topstack.cpp       -DBENCH_N=$(q 24 2)
interp    interp_ref16 interp_ref16.cpp          -DBENCH_N=$(q 24 2)
interp    interp_link8 interp_link8.cpp          -DBENCH_N=$(q 24 2)
sexp      sexp         sexp_topstack.cpp         -DBENCH_N=$(q 300000 1000)
sexp      sexp_ref16   sexp_ref16.cpp            -DBENCH_N=$(q 300000 1000)
sum       sum          sum_topstack.cpp          -DBENCH_N=$(q 128000000 1000)
strlist   strlist      strlist_topstack.cpp      -DBENCH_N=$(q 8000000 1000)
records   records      records_topstack.cpp      -DBENCH_N=$(q 16000000 1000)
records   records_api  records_topstack_api.cpp  -DBENCH_N=$(q 16000000 1000)
graph     graph        graph_topstack.cpp        -DBENCH_N=$(q 2000000 1000)
words     words        words_topstack.cpp        -DBENCH_N=$(q 16000000 1000)
particles particles    particles_topstack.cpp    -DBENCH_N=$(q 4000000 1000)
lru       lru          lru_topstack.cpp          -DBENCH_N=$(q 32000000 1000)
scene     scene        scene_topstack.cpp        -DBENCH_N=$(q 16 4)
calc      calc         calc_topstack.cpp         -DBENCH_N=$(q 1600000 1000)
calc      calc_fail    calc_topstack_fail.cpp    -DBENCH_N=$(q 1600000 1000)
respond   respond      respond_topstack.cpp      -DBENCH_N=$(q 1600000 1000)
blur      blur         blur_topstack.cpp         -DBENCH_N=$(q 8192 16)
"
echo "building..."
echo "$LIST" | while read -r group name src defs; do
    [ -z "$name" ] && continue
    d=$(echo $defs | tr , ' ')
    for cxx in g++ clang++; do
        c=gcc; [ $cxx = clang++ ] && c=clang
        $cxx $F $d $src -o $B/$name-$c-off &
        $cxx $F $d -DTOPSTACK_PREFAULT $src -o $B/$name-$c-on -luring &
        wait
    done
    a=$(./$B/$name-gcc-off | md5sum); b=$(./$B/$name-gcc-on | md5sum)
    [ "$a" = "$b" ] || { echo "$name: output differs with prefaulting"; exit 1; }
done

mkdir -p results
out=results/$(date +%Y-%m-%d)_prefault.txt
raw=$B/times.txt; : > $raw
echo "timing (each program 7 times, interleaved)..."
echo "$LIST" | while read -r group name src defs; do
    [ -z "$name" ] && continue
    python3 timeit.py --exact-rss ./$B/$name-gcc-off ./$B/$name-gcc-on ./$B/$name-clang-off ./$B/$name-clang-on |
        sed "s|^|$group $name |" | tee -a $raw
done

{
    echo "TOPSTACK_PREFAULT, huge pages off, $(date)"
    ./$B/probe
    echo "CPU: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //'), $(nproc) threads; kernel $(uname -r)"
    echo
    python3 - "$raw" <<'E'
import math, re, sys
from collections import defaultdict
rows = defaultdict(lambda: defaultdict(dict))   # group -> name -> (compiler, mode) -> (ms, MB)
order = []
for line in open(sys.argv[1]):
    m = re.match(r"(\S+) (\S+)\s+\S+-(gcc|clang)-(off|on)\s+([\d.]+) ms\s+([\d.]+) MB", line)
    if m:
        g, n = m[1], m[2]
        if g not in order: order.append(g)
        rows[g][n][m[3], m[4]] = (float(m[5]), float(m[6]))
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs))
print(f"{'benchmark':10s} {'time off':>9s} {'time on':>9s} {'ratio':>6s}   {'MB off':>8s} {'MB on':>8s} {'ratio':>6s}")
tr, mr = [], []
for g in order:
    v = rows[g].values()
    t0 = min(r[c, "off"][0] for r in v for c in ("gcc", "clang"))
    t1 = min(r[c, "on"][0] for r in v for c in ("gcc", "clang"))
    m0 = min(r[c, "off"][1] for r in v for c in ("gcc", "clang"))
    m1 = min(r[c, "on"][1] for r in v for c in ("gcc", "clang"))
    tr.append(t1 / t0); mr.append(m1 / m0)
    print(f"{g:10s} {t0:8.1f}ms {t1:8.1f}ms {t1/t0:6.3f}   {m0:7.1f}M {m1:7.1f}M {m1/m0:6.3f}")
print(f"\ngeometric mean, on / off: time {gm(tr):.3f}, memory {gm(mr):.3f}")
print("(time: topstack's fastest version, best of GCC and Clang; memory: its smallest)")
E
} | tee $out
echo
echo "saved in bench/$out (raw times in bench/$raw)"

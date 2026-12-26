#!/bin/sh
# bench/parallel/compare.sh [threads]    parallel.hpp and queue.hpp against plain C++, Rust (Rayon, bumpalo) and Go.
# Needs g++; cargo and go are used if installed. Cargo downloads its libraries once.
cd "$(dirname "$0")" && T=${1:-8} && I=${TOPSTACK:-../..}/include && mkdir -p build && : > build/rows.txt
[ -f "$I/topstack/parallel.hpp" ] || { echo "no topstack/parallel.hpp in $I"; exit 1; }
g++ -std=c++20 -O2 -DNDEBUG -w bench_combined.cpp -o build/cpp -pthread && g++ -std=c++20 -O2 -DNDEBUG -w -I"$I" store.cpp -o build/store -pthread && g++ -std=c++20 -O2 -DNDEBUG -w -I"$I" trees.cpp -o build/trees -pthread &&
g++ -std=c++20 -O2 -DNDEBUG -w -I"$I" keep.cpp -o build/keep -pthread && g++ -std=c++20 -O2 -DNDEBUG -w -I"$I" neighbours.cpp -o build/neighbours -pthread && g++ -std=c++20 -O2 -DNDEBUG -w -I"$I" queue.cpp -o build/queue -pthread || exit 1
rust=; if command -v cargo >/dev/null; then cargo build -q --release --manifest-path rust/Cargo.toml --target-dir build/rust && rust=1; fi
go=; if command -v go >/dev/null; then (cd go && go build -o ../build/gobench .) && go=1; fi
echo "Trees: 6000 tasks, each building and adding up a tree of 4095 nodes"
./build/trees $T | sed 's/(check.*//'; [ -n "$rust" ] && ./build/rust/release/trees $T | sed 's/(check.*//'
echo; echo "Kept trees: 2000 trees of 4095 nodes, built in parallel and kept by the caller"
./build/keep $T | sed 's/ *(.*//'; [ -n "$rust" ] && ./build/rust/release/keep $T | sed 's/ *(.*//'
echo; echo "update_all with popular neighbours"; ./build/neighbours $T
echo; echo "Queue: a small server"; ./build/queue $T
echo; echo "Store: 16 million requests on a million items (a few minutes)"
echo "TopStack..."; ./build/store $T >> build/rows.txt; echo "C++..."; ./build/cpp $T rows >> build/rows.txt
[ -n "$rust" ] && echo "Rust..." && ./build/rust/release/bench $T >> build/rows.txt
[ -n "$go" ] && echo "Go..." && ./build/gobench $T >> build/rows.txt
grep -v "^ROW" build/rows.txt | grep WRONG
echo "$T threads"; python3 table.py build/rows.txt

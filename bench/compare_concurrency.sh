#!/bin/sh
# Multithreaded allocation benchmarks (larson, xmalloc, Hoard's threadtest and cache tests,
# binary-trees, an MPMC queue): malloc under glibc, mimalloc, jemalloc and tcmalloc against
# the fastest TopStack version of each (concurrency/run.sh describes them). Uses MI, JE and TC from
# ./report.sh --libs latest when they are set.
cd "$(dirname "$0")/concurrency" && exec ./run.sh

#!/bin/sh
# Builds every test twice (normally, and with AddressSanitizer and
# UndefinedBehaviorSanitizer) and runs it. Stops with a non-zero exit status at
# the first failure, so CI notices.
set -e
mkdir -p build
CXX=${CXX:-g++}                  # CXX=clang++-16 ./test.sh to use another compiler
F="-std=c++20 -Wall -Wextra -I include"
SAN="-O1 -g -fsanitize=address,undefined"

run() {
    # $1: program, $2: environment settings for it (optional). Show only the last line,
    # unless it failed: then show all of it.
    if env $2 ./"$1" > "$1.log" 2>&1; then
        tail -1 "$1.log"
    else
        cat "$1.log"
        echo "FAILED: $1"
        exit 1
    fi
}

for t in stack_test grow_buf_test stack_set_test ref_test ref16_test link8_test pmr_test records_test fail_test prefault_test color_test slot_pool_test inspect_test scratch_test safe_ptr_test hash_map_test slot_array_test heap_pool_test heap_reuse_test str_test parallel_test frames_test queue_test stack_free_top_test compact_stack_test compact_stack_untyped_test relay_window_test; do
    echo "== $t"
    $CXX $F tests/$t.cpp -o build/$t -pthread
    run build/$t
    $CXX $F $SAN tests/$t.cpp -o build/${t}_asan -pthread
    # catch_from's frames must be on the real stack. Clang 18's ASan moves locals to
    # "fake stacks" on the heap by default, so it's turned off for the tests where fail()
    # jumps over Scopes.
    opts=""
    case $t in
        fail_test|compact_stack_untyped_test) opts="ASAN_OPTIONS=detect_stack_use_after_return=0" ;;
    esac
    run build/${t}_asan "$opts"
done
# The threaded headers again under ThreadSanitizer, where it runs (some kernels' address layouts stop it).
if echo 'int main() { return 0; }' | $CXX -x c++ - -o build/tsan_probe -fsanitize=thread 2>/dev/null && ./build/tsan_probe 2>/dev/null; then
    for t in parallel_test frames_test queue_test; do
        $CXX $F -w -O1 -g -fsanitize=thread tests/$t.cpp -o build/${t}_tsan -pthread
        run build/${t}_tsan
    done
    echo "== ThreadSanitizer ok"
fi
# The rest of the library with fail()/catch_from turned off (TOPSTACK_NO_FAIL).
for t in stack_test grow_buf_test records_test; do
    $CXX $F -DTOPSTACK_NO_FAIL tests/$t.cpp -o build/${t}_nofail
    run build/${t}_nofail
done
echo "== TOPSTACK_NO_FAIL ok"
# Prefaulting (TOPSTACK_PREFAULT) needs liburing: built only where it's installed.
if echo 'int main() { return 0; }' | $CXX -x c++ - -o build/uring_probe -luring 2>/dev/null &&
   [ -f /usr/include/liburing.h ]; then
    for t in prefault_test stack_test grow_buf_test stack_set_test; do
        $CXX $F -DTOPSTACK_PREFAULT -DTOPSTACK_NO_HUGE_PAGES tests/$t.cpp -o build/${t}_prefault -luring
        run build/${t}_prefault
        $CXX $F $SAN -DTOPSTACK_PREFAULT -DTOPSTACK_NO_HUGE_PAGES tests/$t.cpp -o build/${t}_prefault_asan -luring
        run build/${t}_prefault_asan
    done
    echo "== TOPSTACK_PREFAULT ok"
else
    echo "== TOPSTACK_PREFAULT skipped (needs liburing: apt install liburing-dev)"
fi
$CXX $F tests/plain_only.cpp -o build/plain_only && ./build/plain_only && echo "== plain_only ok"
$CXX $F tests/global_buf.cpp -o build/global_buf && ./build/global_buf && echo "== global_buf ok"

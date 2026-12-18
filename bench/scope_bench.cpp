// Scope-owned heap_new against explicit heap_delete and new/delete.
// Usage: scope_bench <test>   prints "ns=<ns per object>"
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <vector>

struct Item { long v[4]; };
struct Owner { long v[3]; static inline long n = 0; ~Owner() { n += v[0]; } };
static volatile long sink;

template <class F> static void timed(const char* name, double objs, F f) {
    auto t0 = std::chrono::steady_clock::now();
    f();
    double ns = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count();
    std::printf("%s ns=%.2f\n", name, ns / objs);
}

int main(int argc, char** argv) {
    const char* t = argc > 1 ? argv[1] : "empty";
    constexpr int R = 50, N = 200000;
    std::vector<Item*> v(N);
    std::vector<Owner*> w(N);
    // An empty Scope: what the hook adds to every Scope (no heap use).
    if (!std::strcmp(t, "empty")) {
        timed(t, 1e8, [] { for (long i = 0; i < 100000000; ++i) { topstack::Scope s; sink = i; } });
    }
    // 50 rounds of making 200k objects, then freeing all of them.
    if (!std::strcmp(t, "explicit")) {   // heap_new + heap_delete, no Scope
        timed(t, double(R) * N, [&] { for (int r = 0; r < R; ++r) { for (int i = 0; i < N; ++i) v[i] = topstack::heap_new<Item>(); for (int i = 0; i < N; ++i) topstack::heap_delete(v[i]); } });
    }
    if (!std::strcmp(t, "explicit_in_scope")) {   // same, inside one Scope per round
        timed(t, double(R) * N, [&] { for (int r = 0; r < R; ++r) { topstack::Scope s; for (int i = 0; i < N; ++i) v[i] = topstack::heap_new<Item>(); for (int i = 0; i < N; ++i) topstack::heap_delete(v[i]); } });
    }
    if (!std::strcmp(t, "scope")) {      // heap_new, the Scope destroys them at the brace
        timed(t, double(R) * N, [&] { for (int r = 0; r < R; ++r) { topstack::Scope s; for (int i = 0; i < N; ++i) v[i] = topstack::heap_new<Item>(); } });
    }
    if (!std::strcmp(t, "glibc")) {
        timed(t, double(R) * N, [&] { for (int r = 0; r < R; ++r) { for (int i = 0; i < N; ++i) v[i] = new Item(); for (int i = 0; i < N; ++i) delete v[i]; } });
    }
    // Escape<Item> made in an inner Scope, owned and freed by the outer one.
    if (!std::strcmp(t, "escape")) {
        timed(t, double(R) * N, [&] { for (int r = 0; r < R; ++r) { topstack::Scope outer; { topstack::Scope inner; for (int i = 0; i < N; ++i) v[i] = topstack::Escape<Item>(); } } });
    }
    // Same with a type whose destructor does work.
    if (!std::strcmp(t, "dtor_explicit")) {
        timed(t, double(R) * N, [&] { for (int r = 0; r < R; ++r) { for (int i = 0; i < N; ++i) w[i] = topstack::heap_new<Owner>(Owner{{i, 0, 0}}); for (int i = 0; i < N; ++i) topstack::heap_delete(w[i]); } });
    }
    if (!std::strcmp(t, "dtor_scope")) {
        timed(t, double(R) * N, [&] { for (int r = 0; r < R; ++r) { topstack::Scope s; for (int i = 0; i < N; ++i) w[i] = topstack::heap_new<Owner>(Owner{{i, 0, 0}}); } });
    }
    // A small Scope per iteration with a few objects in it (10M objects).
    if (!std::strcmp(t, "small_scope")) {
        timed(t, 1e7, [&] { for (int i = 0; i < 2500000; ++i) { topstack::Scope s; for (int k = 0; k < 4; ++k) v[k] = topstack::heap_new<Item>(); } });
    }
    if (!std::strcmp(t, "small_explicit")) {
        timed(t, 1e7, [&] { for (int i = 0; i < 2500000; ++i) { for (int k = 0; k < 4; ++k) v[k] = topstack::heap_new<Item>(); for (int k = 0; k < 4; ++k) topstack::heap_delete(v[k]); } });
    }
    // Inside a Scope, make and delete in turn (newest-first deletes free at once).
    if (!std::strcmp(t, "churn_in_scope")) {
        timed(t, 1e7, [&] { topstack::Scope s; for (int i = 0; i < 10000000; ++i) { Item* x = topstack::heap_new<Item>(); sink = x->v[0]; topstack::heap_delete(x); } });
    }
    if (!std::strcmp(t, "churn")) {
        timed(t, 1e7, [&] { for (int i = 0; i < 10000000; ++i) { Item* x = topstack::heap_new<Item>(); sink = x->v[0]; topstack::heap_delete(x); } });
    }
    sink = Owner::n;
    return 0;
}

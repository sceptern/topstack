// binary-trees: the Computer Language Benchmarks Game's allocation benchmark, run on every
// core the way its fastest entries do.
//
// A "stretch" tree of depth N+1 is built and dropped; a long-lived tree of depth N is built
// and kept to the end; then for each depth d = 4, 6, ..., N, 2^(N-d+4) trees of depth d are
// built, checked (nodes counted) and dropped. The trees of each depth are shared out over the
// threads. The output is the Benchmarks Game's, so every variant must print the same lines.
//
//   ./binarytrees [threads=4] [depth=21]
// malloc:   new and delete per node (the standard library's operator new calls malloc,
//           so LD_PRELOAD swaps the allocator under it).
// pmr:      a std::pmr::monotonic_buffer_resource per tree, as the fast C++ entries use
//           a pool per tree; its big blocks come from malloc.
// heappool: heap_new and heap_delete per node, the drop-in for new and delete.
// scope:    make inside a Scope per tree; the brace frees the tree at once.
// scope+parallel_sum (-DALLOC_SCOPE -DUSE_PARALLEL): the same trees, shared out by
//           topstack::parallel_sum on TopStack's own threads instead of std::thread.
#include "common.hpp"
#include <memory_resource>
#if defined(USE_PARALLEL)
#include <topstack/parallel.hpp>
#endif

namespace {
struct Node { Node* l; Node* r; };

#if defined(ALLOC_PMR)
using Arena = std::pmr::monotonic_buffer_resource;
Node* make(Arena& a, int d) {
    Node* n = static_cast<Node*>(a.allocate(sizeof(Node), alignof(Node)));
    if (d > 0) { n->l = make(a, d - 1); n->r = make(a, d - 1); } else { n->l = n->r = nullptr; }
    return n;
}
#else
Node* make(int d) {
#if defined(ALLOC_SCOPE)
    Node* n = topstack::make<Node>();
#elif defined(ALLOC_HEAP)
    Node* n = topstack::heap_new<Node>();
#else
    Node* n = new Node;
#endif
    if (d > 0) { n->l = make(d - 1); n->r = make(d - 1); } else { n->l = n->r = nullptr; }
    return n;
}
void drop(Node* n) {
#if !defined(ALLOC_SCOPE)
    if (n->l) { drop(n->l); drop(n->r); }
#if defined(ALLOC_HEAP)
    topstack::heap_delete(n);
#else
    delete n;
#endif
#else
    (void)n;
#endif
}
#endif

long check(const Node* n) { return n->l ? 1 + check(n->l) + check(n->r) : 1; }

// Builds, checks and drops one tree of depth d.
long one_tree(int d) {
#if defined(ALLOC_PMR)
    Arena a;
    return check(make(a, d));
#elif defined(ALLOC_SCOPE)
    topstack::Scope s;
    return check(make(d));
#else
    Node* t = make(d);
    const long c = check(t);
    drop(t);
    return c;
#endif
}
} // namespace

int main(int argc, char** argv) {
    const int T = cb::arg_int(argc, argv, 1, 4);
    const int N = std::max(6, cb::arg_int(argc, argv, 2, 21));
#if defined(USE_PARALLEL)
    topstack::set_parallel_threads(unsigned(T));
#endif
    const auto t0 = cb::Clock::now();
    std::string out;
    char line[128];

    std::snprintf(line, sizeof line, "stretch tree of depth %d\t check: %ld\n", N + 1, one_tree(N + 1));
    out += line;

#if defined(ALLOC_PMR)
    Arena keep_arena;
    Node* keep = make(keep_arena, N);
#else
#if defined(ALLOC_SCOPE)
    topstack::Scope outer;
#endif
    Node* keep = make(N);
#endif

    for (int d = 4; d <= N; d += 2) {
        const long iters = 1L << (N - d + 4);
#if defined(USE_PARALLEL)
        const long total = topstack::parallel_sum(std::size_t(iters), [&](std::size_t) { return one_tree(d); });
        std::snprintf(line, sizeof line, "%ld\t trees of depth %d\t check: %ld\n", iters, d, total);
        out += line;
        continue;
#endif
        std::atomic<long> next{0}, sum{0};
        auto work = [&] {
            long s = 0;
            for (long i; (i = next.fetch_add(64, std::memory_order_relaxed)) < iters;)
                for (long j = i; j < std::min(iters, i + 64); ++j) s += one_tree(d);
            sum += s;
        };
        std::vector<std::thread> w;
        for (int t = 1; t < T; ++t) w.emplace_back(work);
        work();
        for (auto& x : w) x.join();
        std::snprintf(line, sizeof line, "%ld\t trees of depth %d\t check: %ld\n", iters, d, sum.load());
        out += line;
    }
    std::snprintf(line, sizeof line, "long lived tree of depth %d\t check: %ld\n", N, check(keep));
    out += line;
#if !defined(ALLOC_PMR) && !defined(ALLOC_SCOPE)
    drop(keep);
#endif
    const double ms = cb::ms_since(t0);
    std::uint64_t h = 1469598103934665603ull;
    for (unsigned char c : out) h = (h ^ c) * 1099511628211ull;
    if (std::getenv("BT_PRINT")) std::fputs(out.c_str(), stdout);
#if defined(ALLOC_PMR)
    const char* name = "pmr";
#elif defined(USE_PARALLEL)
    const char* name = "scope+parallel_sum";
#else
    const char* name = cb::alloc_name();
#endif
    std::printf("RESULT bench=binary-trees alloc=%s threads=%d depth=%d ms=%.1f rss_mb=%.1f check=%016llx\n", name, T, N, ms, cb::peak_rss_mb(), (unsigned long long)h);
}

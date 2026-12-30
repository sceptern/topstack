// threadtest: Hoard's threadtest (Berger et al., ASPLOS 2000). Each thread repeatedly
// allocates a batch of small objects and then frees them all, with nothing shared between
// threads. It measures how well the allocator's fast path scales across cores.
//
// 1,000 rounds; in each, 100,000 objects of 8 bytes split evenly over the threads, so the
// total work is the same for any thread count. Lower time is better.
//
//   ./threadtest [threads=4] [rounds=1000] [objects=100000]
// heappool: heap_new / heap_delete, one object at a time.
// scope:    make inside a Scope; the Scope's brace frees the batch at once.
#include "common.hpp"

namespace { struct Obj { long long v; }; }

int main(int argc, char** argv) {
    const int T = cb::arg_int(argc, argv, 1, 4);
    const int rounds = cb::arg_int(argc, argv, 2, 1000);
    const int objects = cb::arg_int(argc, argv, 3, 100000);
    const int per = objects / T;
    std::atomic<long long> check{0};
    const auto t0 = cb::Clock::now();
    std::vector<std::thread> w;
    for (int t = 0; t < T; ++t)
        w.emplace_back([&] {
            std::vector<Obj*> a(per);
            long long sum = 0;
            for (int r = 0; r < rounds; ++r) {
#if defined(ALLOC_SCOPE)
                topstack::Scope s;
                for (int i = 0; i < per; ++i) a[i] = topstack::make<Obj>(Obj{i + r});
                for (int i = 0; i < per; ++i) sum += a[i]->v;
#else
                for (int i = 0; i < per; ++i) {
#if defined(ALLOC_HEAP)
                    a[i] = topstack::heap_new<Obj>(Obj{i + r});
#else
                    a[i] = static_cast<Obj*>(std::malloc(sizeof(Obj)));
                    a[i]->v = i + r;
#endif
                }
                for (int i = 0; i < per; ++i) {
                    sum += a[i]->v;
#if defined(ALLOC_HEAP)
                    topstack::heap_delete(a[i]);
#else
                    std::free(a[i]);
#endif
                }
#endif
            }
            check += sum;
        });
    for (auto& x : w) x.join();
    const double ms = cb::ms_since(t0);
    const long long ops = (long long)rounds * per * T;
    std::printf("RESULT bench=threadtest alloc=%s threads=%d ms=%.1f ops=%lld mops_per_s=%.3f rss_mb=%.1f check=%lld\n",
                cb::alloc_name(), T, ms, ops, ops / ms / 1000.0, cb::peak_rss_mb(), check.load());
}

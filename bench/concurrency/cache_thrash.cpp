// cache-thrash: Hoard's test for active false sharing (Berger et al., ASPLOS 2000).
//
// Each thread, with nothing shared, over and over allocates a small object, writes every
// byte of it many times, and frees it. An allocator that gives two threads objects on the
// same cache line makes their writes fight over it. Total work is fixed: 1,000 objects split
// over the threads, each written 500,000 times. Lower time is better.
//
//   ./cache_thrash [threads=4] [objects=1000] [writes=500000]
#include "common.hpp"

namespace { struct Obj { char b[8]; }; }

int main(int argc, char** argv) {
    const int T = cb::arg_int(argc, argv, 1, 4);
    const int objects = cb::arg_int(argc, argv, 2, 1000);
    const int writes = cb::arg_int(argc, argv, 3, 500000);
    constexpr int N = sizeof(Obj);
    const int per = objects / T;
    std::atomic<long long> total{0};
    const auto t0 = cb::Clock::now();
    std::vector<std::thread> w;
    for (int t = 0; t < T; ++t)
        w.emplace_back([&] {
            long long sum = 0;
            for (int i = 0; i < per; ++i) {
#if defined(ALLOC_SCOPE)
                topstack::Scope s;
                Obj* o = topstack::make<Obj>();
#elif defined(ALLOC_HEAP)
                Obj* o = topstack::heap_new<Obj>();
#else
                Obj* o = static_cast<Obj*>(std::malloc(sizeof(Obj)));
#endif
                volatile char* b = o->b;
                for (int k = 0; k < N; ++k) b[k] = 0;
                for (int j = 0; j < writes; ++j)
                    for (int k = 0; k < N; ++k) b[k] = char(b[k] + 1);
                sum += (unsigned char)b[N - 1];
#if defined(ALLOC_HEAP)
                topstack::heap_delete(o);
#elif defined(ALLOC_SYS)
                std::free(o);
#endif
            }
            total += sum;
        });
    for (auto& x : w) x.join();
    const double ms = cb::ms_since(t0);
    std::printf("RESULT bench=cache-thrash alloc=%s threads=%d ms=%.1f rss_mb=%.1f check=%lld\n", cb::alloc_name(), T, ms, cb::peak_rss_mb(), total.load());
}

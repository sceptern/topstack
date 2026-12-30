// cache-scratch: Hoard's test for passive false sharing (Berger et al., ASPLOS 2000).
//
// The main thread allocates one small object per thread, side by side, and gives each thread
// its own. Each thread frees the object it was given, then over and over allocates an object,
// writes every byte of it many times, and frees it. An allocator that hands a thread back
// the object it just freed puts every thread on the same cache line, and the writes then
// fight over that line. Total work is fixed: 1,000 objects split over the threads, each
// written 100,000 times. Lower time is better, and on a good allocator it falls as threads
// are added.
//
//   ./cache_scratch [threads=4] [objects=1000] [writes=500000] [size=8]
// scope: the given objects are made on the main thread's stack, which a thread can't free,
//        so it leaves its own alone; its objects are made inside a Scope on its own stack.
#include "common.hpp"

namespace { template <int N> struct Obj { char b[N]; }; }

template <int N> static double run(int T, int objects, int writes, long long& check) {
    using O = Obj<N>;
    std::vector<O*> given(T);
    for (int t = 0; t < T; ++t) {
#if defined(ALLOC_SCOPE)
        given[t] = topstack::make<O>();
#elif defined(ALLOC_HEAP)
        given[t] = topstack::heap_new<O>();
#else
        given[t] = static_cast<O*>(std::malloc(sizeof(O)));
#endif
    }
    std::atomic<long long> total{0};
    const int per = objects / T;
    const auto t0 = cb::Clock::now();
    std::vector<std::thread> w;
    for (int t = 0; t < T; ++t)
        w.emplace_back([&, t] {
#if defined(ALLOC_HEAP)
            topstack::heap_delete(given[t]);
#elif defined(ALLOC_SYS)
            std::free(given[t]);
#endif
            long long sum = 0;
            for (int i = 0; i < per; ++i) {
#if defined(ALLOC_SCOPE)
                topstack::Scope s;
                O* o = topstack::make<O>();
#elif defined(ALLOC_HEAP)
                O* o = topstack::heap_new<O>();
#else
                O* o = static_cast<O*>(std::malloc(sizeof(O)));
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
    check = total.load();
    return cb::ms_since(t0);
}

int main(int argc, char** argv) {
    const int T = cb::arg_int(argc, argv, 1, 4);
    const int objects = cb::arg_int(argc, argv, 2, 1000);
    const int writes = cb::arg_int(argc, argv, 3, 500000);
    const int size = cb::arg_int(argc, argv, 4, 8);
#if defined(ALLOC_SCOPE)
    topstack::Scope outer;
#endif
    long long check = 0;
    double ms = size <= 8 ? run<8>(T, objects, writes, check) : run<64>(T, objects, writes, check);
    std::printf("RESULT bench=cache-scratch alloc=%s threads=%d ms=%.1f rss_mb=%.1f check=%lld\n", cb::alloc_name(), T, ms, cb::peak_rss_mb(), check);
}

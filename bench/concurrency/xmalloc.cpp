// xmalloc-test: threads that only allocate hand their objects to threads that only free them
// (Lever and Boreham's test, in mimalloc-bench as xmalloc-testN). Every free is of an object
// another thread allocated, which is the hardest case for a per-thread allocator.
//
// P producers each make objects of 8 to 512 bytes, write into them, and pass them on in
// batches of 256 through a queue; P consumers read each object and free it. Batches are
// recycled, so the only allocation is of the objects. The score is objects per second.
//
// SlotPool (ALLOC_SLOT): a SlotPool belongs to one thread, so a consumer can't free into
// a producer's pool. Consumers check the objects and send the batch back to the producer
// that made it, which frees them before it fills the batch again. Every object still
// crosses threads twice, but no thread frees another's memory: a different program.
// Each producer's 64 pools are set up before the clock starts and freed after it stops.
//
//   ./xmalloc [producers=2] [million_objects=10]       (as many consumers as producers)
#include "common.hpp"
#include <topstack/queue.hpp>

namespace {
constexpr int kBatch = 256;
struct Batch { int n; int owner; void* p[kBatch]; std::uint32_t sz[kBatch]; };
}

int main(int argc, char** argv) {
    const int P = cb::arg_int(argc, argv, 1, 2);
    const long long total = (long long)cb::arg_int(argc, argv, 2, 10) * 1000000;
    const long long per = total / P;
    const int nbatches = 64 * P;
    std::vector<Batch> pool(nbatches);
    topstack::Queue<Batch*> full{std::size_t(nbatches)};
#if defined(ALLOC_SLOT)
    // Each producer gets its batches back, with the objects it made still in them.
    std::vector<std::unique_ptr<topstack::Queue<Batch*>>> back;
    for (int t = 0; t < P; ++t) back.push_back(std::make_unique<topstack::Queue<Batch*>>(std::size_t(nbatches)));
    for (int i = 0; i < nbatches; ++i) { pool[i].n = 0; pool[i].owner = i % P; back[i % P]->push(&pool[i]); }
    auto empty_of = [&](int t) -> topstack::Queue<Batch*>& { return *back[t]; };
    // The pools are made before the clock starts and freed after it stops, as larson does:
    // setting up 64 pools maps and unmaps memory, which takes a lock that all threads share.
    std::vector<std::unique_ptr<cb::SlotPools>> sets;
    for (int t = 0; t < P; ++t) sets.push_back(std::make_unique<cb::SlotPools>());
#else
    topstack::Queue<Batch*> empty{std::size_t(nbatches)};
    for (auto& b : pool) empty.push(&b);
    auto empty_of = [&](int) -> topstack::Queue<Batch*>& { return empty; };
#endif
    std::atomic<std::uint64_t> made_sum{0}, freed_sum{0};
    std::atomic<long long> freed{0};

    const auto t0 = cb::Clock::now();
    std::vector<std::thread> prod, cons;
    for (int t = 0; t < P; ++t)
        prod.emplace_back([&, t] {
#if defined(ALLOC_SLOT)
            cb::t_slots = sets[t].get();
#endif
            cb::Rng r(100 + t);
            std::uint64_t sum = 0;
            for (long long done = 0; done < per;) {
                Batch* b;
                empty_of(t).pop(b);
#if defined(ALLOC_SLOT)
                for (int i = 0; i < b->n; ++i) cb::obj_free(b->p[i], b->sz[i]);   // back from a consumer
#endif
                b->n = int(std::min<long long>(kBatch, per - done));
                for (int i = 0; i < b->n; ++i) {
                    const std::uint32_t n = 8 + r.below(512 - 8 + 1);
                    unsigned char* o = static_cast<unsigned char*>(cb::obj_alloc(n));
                    o[0] = static_cast<unsigned char>(n);
                    o[n - 1] = static_cast<unsigned char>(n >> 1);
                    b->p[i] = o; b->sz[i] = n;
                    sum += n;
                }
                done += b->n;
                full.push(b);
            }
            made_sum += sum;
#if defined(ALLOC_SLOT)
            // Wait for every batch to come back before the pools go away.
            for (int k = 0; k < nbatches / P; ++k) { Batch* b; empty_of(t).pop(b); }
            cb::t_slots = nullptr;
#endif
        });
    for (int t = 0; t < P; ++t)
        cons.emplace_back([&] {
            Batch* b;
            std::uint64_t sum = 0;
            long long cnt = 0;
            while (full.pop(b)) {
                for (int i = 0; i < b->n; ++i) {
                    unsigned char* o = static_cast<unsigned char*>(b->p[i]);
                    const std::uint32_t n = b->sz[i];
                    if (o[0] != static_cast<unsigned char>(n) || o[n - 1] != static_cast<unsigned char>(n >> 1)) { std::puts("WRONG object contents"); std::abort(); }
                    sum += n;
#if !defined(ALLOC_SLOT)
                    cb::obj_free(o, n);
#endif
                }
                cnt += b->n;
                empty_of(b->owner).push(b);
            }
            freed_sum += sum;
            freed += cnt;
        });
    for (auto& t : prod) t.join();
    full.close();
    for (auto& t : cons) t.join();
    const double ms = cb::ms_since(t0);
    const bool ok = made_sum.load() == freed_sum.load() && freed.load() == per * P;
    std::printf("RESULT bench=xmalloc alloc=%s threads=%d producers=%d ms=%.1f ops=%lld mops_per_s=%.3f rss_mb=%.1f check=%s\n",
                cb::alloc_name(), 2 * P, P, ms, freed.load(), freed.load() / ms / 1000.0, cb::peak_rss_mb(),
                ok ? std::to_string(made_sum.load()).c_str() : "WRONG");
}

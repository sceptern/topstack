// mpmc: a bounded multi-producer, multi-consumer queue under load, the kind of test used for
// Dmitry Vyukov's bounded MPMC queue, which topstack::Queue is built on.
//
// P producers push 20 million numbers in total through one queue with room for 1,024, and
// P consumers pop them and add them up. No memory is allocated while it runs.
//   topstack  topstack::Queue<long long>
//   mutex     the same ring of 1,024 behind one std::mutex, with two condition variables:
//             what most C++ code writes first.
// Lower time is better.
//
//   ./mpmc [producers=2] [million_items=20]        (as many consumers as producers)
#include "common.hpp"
#include <condition_variable>
#include <mutex>
#if defined(Q_TOPSTACK)
#include <topstack/queue.hpp>
#endif

namespace {
#if defined(Q_TOPSTACK)
using Q = topstack::Queue<long long>;
const char* kName = "topstack";
#else
class Q {
public:
    explicit Q(std::size_t room) : buf_(room) {}
    bool push(long long v) {
        std::unique_lock<std::mutex> l(m_);
        not_full_.wait(l, [&] { return n_ < buf_.size() || closed_; });
        if (closed_) return false;
        buf_[(head_ + n_++) % buf_.size()] = v;
        l.unlock();
        not_empty_.notify_one();
        return true;
    }
    bool pop(long long& v) {
        std::unique_lock<std::mutex> l(m_);
        not_empty_.wait(l, [&] { return n_ > 0 || closed_; });
        if (n_ == 0) return false;
        v = buf_[head_]; head_ = (head_ + 1) % buf_.size(); --n_;
        l.unlock();
        not_full_.notify_one();
        return true;
    }
    void close() { { std::lock_guard<std::mutex> l(m_); closed_ = true; } not_empty_.notify_all(); not_full_.notify_all(); }
private:
    std::vector<long long> buf_;
    std::size_t head_ = 0, n_ = 0;
    bool closed_ = false;
    std::mutex m_;
    std::condition_variable not_full_, not_empty_;
};
const char* kName = "mutex";
#endif
} // namespace

int main(int argc, char** argv) {
    const int P = cb::arg_int(argc, argv, 1, 2);
    const long long total = (long long)cb::arg_int(argc, argv, 2, 20) * 1000000;
    const long long per = total / P;
    Q q(1024);
    std::atomic<long long> sum{0}, count{0};
    const auto t0 = cb::Clock::now();
    std::vector<std::thread> prod, cons;
    for (int t = 0; t < P; ++t)
        prod.emplace_back([&, t] { for (long long i = 0; i < per; ++i) q.push(t * per + i); });
    for (int t = 0; t < P; ++t)
        cons.emplace_back([&] { long long v, s = 0, c = 0; while (q.pop(v)) { s += v; ++c; } sum += s; count += c; });
    for (auto& x : prod) x.join();
    q.close();
    for (auto& x : cons) x.join();
    const double ms = cb::ms_since(t0);
    const long long n = per * P;
    const bool ok = count.load() == n && sum.load() == n * (n - 1) / 2;
    std::printf("RESULT bench=mpmc alloc=%s threads=%d producers=%d ms=%.1f ops=%lld mops_per_s=%.3f rss_mb=%.1f check=%s\n",
                kName, 2 * P, P, ms, n, n / ms / 1000.0, cb::peak_rss_mb(), ok ? std::to_string(sum.load()).c_str() : "WRONG");
}

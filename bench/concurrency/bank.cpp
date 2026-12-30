// bank: the bank-transfer test from transactional-memory papers (such as the "bank" test in
// TinySTM and the STAMP suite): many threads move money between accounts, and every
// account's final balance must be what one thread doing the transfers in order would get.
//
// 1,048,576 accounts start at 0, and T threads make 16 million transfers in total, each of
// 1 to 100 between two different accounts (balances may go negative, as in those tests).
// With a popular share above 0, that share of the transfers comes from one of 16 accounts,
// the way a few busy accounts take much of the traffic in a real system.
//   topstack  topstack::update_all: each request asks for two changes, -amount to one account
//             and +amount to the other, and TopStack makes them with no locks, each account
//             on one thread, in the order of the requests.
//   locks     a std::mutex per account; a transfer locks both, the lower-numbered first so
//             that two transfers can't wait on each other forever: what most C++ code
//             writes first.
//   atomic    each balance a std::atomic, changed with fetch_add. Fastest, but the two sides
//             of a transfer are two separate changes, so another thread can see money that
//             has left one account and not yet reached the other. Here as the lower bound.
// Lower time is better. The check is a hash of every final balance: all three must agree.
//
//   ./bank [threads=2] [million_transfers=16] [popular_percent=0]
#include "common.hpp"
#include <algorithm>
#include <mutex>
#if defined(BANK_TOPSTACK)
#include <topstack/parallel.hpp>
#endif

namespace {
using u64 = std::uint64_t;
constexpr std::size_t kAccounts = std::size_t(1) << 20;
inline u64 mix(u64 x) { x += 0x9e3779b97f4a7c15; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9; x = (x ^ (x >> 27)) * 0x94d049bb133111eb; return x ^ (x >> 31); }
struct Transfer { std::uint32_t from, to; int amount; };
// Transfer i is the same in every version and on every thread count.
inline Transfer transfer(u64 i, u64 popular) {
    const u64 k = mix(i);
    std::uint32_t from = (k >> 40) % 100 < popular ? std::uint32_t((k & 15) * 65521 % kAccounts) : std::uint32_t(k & (kAccounts - 1));
    std::uint32_t to = std::uint32_t((k >> 20) & (kAccounts - 1));
    if (to == from) to = (to + 1) & (kAccounts - 1);
    return {from, to, int((k >> 48) % 100) + 1};
}
inline u64 hash_balance(u64 h, std::size_t i, long long b) { return h + mix(i) * u64(b); }

#if defined(BANK_TOPSTACK)
const char* kName = "topstack";
struct Account { long long balance = 0; };
#elif defined(BANK_ATOMIC)
const char* kName = "atomic";
#else
const char* kName = "locks";
#endif
} // namespace

int main(int argc, char** argv) {
    const int T = cb::arg_int(argc, argv, 1, 2);
    const u64 n = u64(cb::arg_int(argc, argv, 2, 16)) * 1000000;
    const u64 popular = u64(cb::arg_int(argc, argv, 3, 0));
    u64 check = 0;
    double ms = 0;

#if defined(BANK_TOPSTACK)
    topstack::set_parallel_threads(unsigned(T));
    topstack::GrowBuf<Account> accounts;
    for (std::size_t i = 0; i < kAccounts; ++i) if (!accounts.push(Account{})) std::abort();
    const auto t0 = cb::Clock::now();
    topstack::update_all(accounts, n,
        [&](std::size_t i, topstack::Changes<int>& change) {   // read, and ask for changes
            const Transfer t = transfer(i, popular);
            change(t.from, -t.amount);
            change(t.to, t.amount);
        },
        [](Account& a, int amount) { a.balance += amount; });  // make one change
    ms = cb::ms_since(t0);
    for (std::size_t i = 0; i < kAccounts; ++i) check = hash_balance(check, i, accounts[i].balance);
#else
# if defined(BANK_ATOMIC)
    std::vector<std::atomic<long long>> balance(kAccounts);
    for (auto& b : balance) b.store(0, std::memory_order_relaxed);
# else
    std::vector<long long> balance(kAccounts, 0);
    std::vector<std::mutex> lock(kAccounts);
# endif
    const auto t0 = cb::Clock::now();
    std::vector<std::thread> threads;
    for (int t = 0; t < T; ++t)
        threads.emplace_back([&, t] {
            for (u64 i = n * u64(t) / u64(T); i < n * u64(t + 1) / u64(T); ++i) {
                const Transfer x = transfer(i, popular);
# if defined(BANK_ATOMIC)
                balance[x.from].fetch_add(-x.amount, std::memory_order_relaxed);
                balance[x.to].fetch_add(x.amount, std::memory_order_relaxed);
# else
                std::lock_guard<std::mutex> first(lock[std::min(x.from, x.to)]);    // always the lower
                std::lock_guard<std::mutex> second(lock[std::max(x.from, x.to)]);   // first: no deadlock
                balance[x.from] -= x.amount;
                balance[x.to] += x.amount;
# endif
            }
        });
    for (auto& th : threads) th.join();
    ms = cb::ms_since(t0);
    for (std::size_t i = 0; i < kAccounts; ++i) check = hash_balance(check, i, balance[i]);
#endif
    std::printf("RESULT bench=bank alloc=%s threads=%d popular=%d ms=%.1f ops=%llu mops_per_s=%.3f rss_mb=%.1f check=%llu\n",
                kName, T, int(popular), ms, (unsigned long long)n, double(n) / ms / 1000.0, cb::peak_rss_mb(), (unsigned long long)check);
}

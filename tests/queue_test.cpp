// queue.hpp: nothing lost, nothing twice, each producer's values in order, and nobody left waiting.
#include <topstack/queue.hpp>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <thread>
#include <vector>

static std::atomic<int> failures{0};
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); ++failures; } } while (0)
struct Msg { int from; long long n; long long check; };

static void many(int producers, int consumers, std::size_t room, long long each, bool pauses) {
    topstack::Queue<Msg> q(room);
    std::atomic<long long> count{0}, total{0};
    std::vector<std::thread> p, c;
    for (int k = 0; k < producers; ++k) p.emplace_back([&, k] { for (long long i = 0; i < each; ++i) { CHECK(q.push(Msg{k, i, i * 7 + k})); if (pauses && i % 97 == 0) std::this_thread::sleep_for(std::chrono::microseconds(50)); } });
    for (int k = 0; k < consumers; ++k) c.emplace_back([&, k] {
        std::vector<long long> last(std::size_t(producers), -1); Msg m; long long n = 0, t = 0;
        while (q.pop(m)) { CHECK(m.check == m.n * 7 + m.from); CHECK(m.n > last[std::size_t(m.from)]); last[std::size_t(m.from)] = m.n; ++n; t += m.n; if (pauses && k == 0 && n % 89 == 0) std::this_thread::sleep_for(std::chrono::microseconds(80)); }
        count += n; total += t; });
    for (auto& t : p) t.join();
    q.close();
    for (auto& t : c) t.join();
    CHECK(count == producers * each); CHECK(total == producers * (each * (each - 1) / 2));
    Msg m; CHECK(!q.pop(m)); CHECK(!q.push(Msg{})); CHECK(!q.try_push(Msg{})); CHECK(!q.try_pop(m));
}

// An owner slower than its senders: they sleep, and each must be woken while there is room, also when the owner takes only some and stops.
static void slow_owner(int senders, std::size_t room, int each, int take) {
    topstack::Queue<Msg> q(room);
    std::atomic<int> sent{0}, done{0};
    std::vector<std::thread> p;
    for (int k = 0; k < senders; ++k) p.emplace_back([&, k] { for (int i = 0; i < each; ++i) if (q.push(Msg{k, i, 0})) ++sent; ++done; });
    Msg m;
    for (int i = 0; i < take; ++i) { CHECK(q.pop(m)); std::this_thread::sleep_for(std::chrono::microseconds(150)); }
    const int fit = std::min(senders * each, take + int(room));      // room is a power of two here
    for (int i = 0; i < 20000 && sent < fit; ++i) std::this_thread::sleep_for(std::chrono::microseconds(500));
    CHECK(sent == fit);
    q.close();
    for (auto& t : p) t.join();
    CHECK(done == senders);
}

int main() {
    for (std::size_t room : {2, 4, 64}) { slow_owner(8, room, 20, 40); slow_owner(6, room, 30, 180); slow_owner(40, room, 1, 10); }
    { topstack::Queue<int> q(3); int v = 0; CHECK(!q.try_pop(v)); for (int i = 0; i < 4; ++i) CHECK(q.try_push(i)); CHECK(!q.try_push(9)); for (int i = 0; i < 4; ++i) { CHECK(q.try_pop(v)); CHECK(v == i); } CHECK(!q.try_pop(v)); }
    { topstack::Queue<int> q(4); CHECK(q.push(1)); CHECK(q.push(2)); q.close(); int v = 0; CHECK(q.pop(v) && v == 1); CHECK(q.pop(v) && v == 2); CHECK(!q.pop(v)); }
    for (std::size_t room : {1, 2, 16, 1024}) for (int p : {1, 3}) for (int c : {1, 4}) { many(p, c, room, 20000, false); many(p, c, room, 1500, true); }
    // Everyone asleep when it closes: waiting for a value, and waiting for room. Both, many times.
    for (int r = 0; r < 200; ++r) {
        topstack::Queue<int> empty(8), full(2); CHECK(full.push(1)); CHECK(full.push(2));
        std::vector<std::thread> w;
        for (int k = 0; k < 3; ++k) { w.emplace_back([&] { int v; CHECK(!empty.pop(v)); }); w.emplace_back([&] { CHECK(!full.push(3)); }); }
        if (r % 4 == 0) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        empty.close(); full.close();
        for (auto& t : w) t.join();
    }
    // A worker that owns its data, asked through one queue and answering through another.
    topstack::Queue<Msg> ask(64), answer(64);
    std::thread owner([&] { std::vector<long long> mine(100); Msg m; while (ask.pop(m)) { mine[std::size_t(m.from)] += m.n; m.check = mine[std::size_t(m.from)]; answer.push(m); } answer.close(); });
    long long sum = 0; for (int i = 0; i < 5000; ++i) { ask.push(Msg{i % 100, i, 0}); Msg m{}; CHECK(answer.pop(m)); sum += m.n; } ask.close(); owner.join(); CHECK(sum == 5000LL * 4999 / 2);
    std::printf(failures ? "queue_test FAILED\n" : "queue_test passed\n");
    return failures != 0;
}

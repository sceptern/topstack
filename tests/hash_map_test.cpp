#include <topstack/hash_map.hpp>

#include <cstdint>
#include <cstdio>
#include <unordered_map>

#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

using topstack::HashMap;
using topstack::StackSet;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

// Runs f in a child process; true if it stopped with abort() (POSIX only).
template <class F>
static bool aborts(F f) {
    std::fflush(stdout);
    pid_t pid = fork();
    if (pid == 0) {
        int devnull = open("/dev/null", O_WRONLY);
        dup2(devnull, 2);
        f();
        _exit(0);
    }
    int status = 0;
    waitpid(pid, &status, 0);
    return WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT;
}

struct Point {
    std::int32_t x = 0;
    std::int32_t y = 0;
    bool operator==(const Point&) const = default;
};

struct Stats {
    int hits = 0;
    double total = 0;
};

static void basics() {
    HashMap<std::uint32_t, int> m;
    CHECK(m.empty() && m.find(7) == -1 && !m.found(m.find(7)));
    CHECK(m.put(7, 70) && m.put(8, 80) && m.size() == 2);
    int i = m.find(7);
    CHECK(m.found(i) && m.key(i) == 7 && m.value(i) == 70);
    m.value(i) += 1;
    CHECK(m.value(m.find(7)) == 71);
    CHECK(m.put(7, 5) && m.size() == 2 && m.value(m.find(7)) == 5);
    CHECK(m.remove(7) && !m.remove(7) && m.size() == 1 && !m.contains(7) && m.contains(8));
    m.clear();
    CHECK(m.empty() && !m.contains(8) && m.capacity() >= 16);
}

// Random puts, removes and lookups, checked against std::unordered_map.
static void against_std() {
    HashMap<std::uint64_t, std::int64_t> m;
    std::unordered_map<std::uint64_t, std::int64_t> ref;
    std::uint64_t s = 12345;
    bool same = true;
    for (int step = 0; step < 400000; ++step) {
        s = s * 6364136223846793005ull + 1442695040888963407ull;
        std::uint64_t key = (s >> 33) % 5000;
        int op = static_cast<int>((s >> 20) % 10);
        if (op < 5) {
            same &= m.put(key, step);
            ref[key] = step;
        } else if (op < 8) {
            same &= m.remove(key) == (ref.erase(key) == 1);
        } else {
            int i = m.find(key);
            auto it = ref.find(key);
            same &= m.found(i) == (it != ref.end());
            if (it != ref.end() && m.found(i)) same &= m.value(i) == it->second;
        }
        same &= m.size() == ref.size();
    }
    CHECK(same);
    std::size_t visited = 0;
    bool values = true;
    m.for_each([&](std::uint64_t k, std::int64_t& v) {
        ++visited;
        values &= ref.count(k) && ref[k] == v;
    });
    CHECK(visited == ref.size() && values);
}

static void struct_keys_and_values() {
    HashMap<Point, Stats> m;
    for (int i = 0; i < 1000; ++i) {
        Point p{i % 37, i % 11};
        int j = m.find(p);
        if (m.found(j)) {
            m.value(j).hits += 1;
            m.value(j).total += i;
        } else {
            if (!m.put(p, Stats{1, double(i)})) ++failures;
        }
    }
    // (i % 37, i % 11) repeats every 407 values.
    CHECK(m.size() == 407);
    int j = m.find(Point{0, 0});
    CHECK(m.found(j) && m.value(j).hits == 3 && m.value(j).total == 0 + 407 + 814);
}

// Many removes leave tombstones; the table rebuilds instead of filling up with them.
static void tombstones() {
    HashMap<int, int> m;
    CHECK(m.reserve(100));
    std::size_t cap = m.capacity();
    bool ok = true;
    for (int round = 0; round < 1000; ++round) {
        for (int k = 0; k < 50; ++k) ok &= m.put(round * 50 + k, k);
        for (int k = 0; k < 50; ++k) ok &= m.remove(round * 50 + k);
    }
    CHECK(ok && m.empty() && m.capacity() == cap);
}

static void own_stack_set() {
    StackSet set;
    HashMap<int, int> m(set);
    bool ok = true;
    for (int k = 0; k < 100000; ++k) ok &= m.put(k, -k);
    CHECK(ok && m.size() == 100000 && m.value(m.find(99999)) == -99999);
}

static void stale_indices() {
    CHECK(aborts([] {
        HashMap<int, int> m;
        (void)m.value(-1);
    }));
    CHECK(aborts([] {
        HashMap<int, int> m;
        m.put(1, 1);
        int i = m.find(1);
        m.remove(1);
        (void)m.value(i);
    }));
}

int main() {
    basics();
    against_std();
    struct_keys_and_values();
    tombstones();
    own_stack_set();
    stale_indices();
    std::printf(failures ? "%d FAILED\n" : "all passed\n", failures);
    return failures ? 1 : 0;
}

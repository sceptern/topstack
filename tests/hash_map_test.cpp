#include <topstack/hash_map.hpp>
#include <topstack/records.hpp>

#include <string>
#include <string_view>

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

#define CHECK_QUIET(cond) do { if (!(cond)) { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__); ++failures; } } while (0)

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

// String keys are views: the characters live in a buffer that outlives the map.
static void text_keys() {
    topstack::GrowBuf<char> text;
    const char* words[] = {"pear", "apple", "fig", "apple", "pear", "apple", "kiwi"};
    std::size_t starts[7], lens[7];
    for (int w = 0; w < 7; ++w) {
        std::size_t n = std::string_view(words[w]).size();
        char* p = text.extend(n);
        CHECK_QUIET(p != nullptr);
        starts[w] = static_cast<std::size_t>(p - text.data());
        lens[w] = n;
        for (std::size_t j = 0; j < n; ++j) p[j] = words[w][j];
    }
    HashMap<std::string_view, int> counts;
    for (int w = 0; w < 7; ++w) {
        std::string_view key(text.data() + starts[w], lens[w]);
        int i = counts.find(key);
        if (counts.found(i)) counts.value(i) += 1;
        else CHECK_QUIET(counts.put(key, 1));
    }
    // A key from somewhere else finds the same entry: equality compares characters.
    std::string probe = "apple";
    CHECK(counts.size() == 4 && counts.value(counts.find(probe)) == 3);
    CHECK(counts.value(counts.find("pear")) == 2 && !counts.contains("plum"));

    HashMap<topstack::Text<>, int> by_text;
    CHECK(by_text.put(topstack::Text<>(std::string_view(text.data() + starts[0], lens[0])), 9));
    CHECK(by_text.value(by_text.find(topstack::Text<>(std::string_view("pear")))) == 9);
}

static void find_or_put_works() {
    HashMap<int, int> m;
    int i = m.find_or_put(5, 10);
    CHECK(m.found(i) && m.value(i) == 10 && m.size() == 1);
    int j = m.find_or_put(5, 99);            // existing: left alone
    CHECK(j == i && m.value(j) == 10 && m.size() == 1);
    CHECK(m.put(5, 99) && m.value(m.find(5)) == 99);   // put overwrites
    // Counting through growth and removals matches std::unordered_map.
    std::unordered_map<int, int> ref;
    HashMap<int, int> c;
    std::uint64_t s = 99;
    bool same = true;
    for (int step = 0; step < 200000; ++step) {
        s = s * 6364136223846793005ull + 1442695040888963407ull;
        int key = static_cast<int>((s >> 33) % 3000);
        if ((s >> 20) % 5 == 0) {
            same &= c.remove(key) == (ref.erase(key) == 1);
        } else {
            int k = c.find_or_put(key, 0);
            same &= k >= 0;
            if (k >= 0) c.value(k) += 1;
            ref[key] += 1;
        }
    }
    same &= c.size() == ref.size();
    for (auto& [k, v] : ref) same &= c.found(c.find(k)) && c.value(c.find(k)) == v;
    CHECK(same);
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

static void get_or_works() {
    HashMap<int, int> m;
    CHECK(m.get_or(1, -5) == -5);
    CHECK(m.put(1, 10) && m.put(2, 20));
    CHECK(m.get_or(1, -5) == 10 && m.get_or(2, -5) == 20 && m.get_or(3, -5) == -5);
    m.remove(1);
    CHECK(m.get_or(1, -5) == -5 && m.get_or(2, -5) == 20);
    const HashMap<int, int>& c = m;
    CHECK(c.get_or(2, 0) == 20);
}

int main() {
    basics();
    get_or_works();
    against_std();
    struct_keys_and_values();
    tombstones();
    text_keys();
    find_or_put_works();
    own_stack_set();
    stale_indices();
    std::printf(failures ? "%d FAILED\n" : "all passed\n", failures);
    return failures ? 1 : 0;
}

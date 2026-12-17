#include <topstack/slot_array.hpp>

#include <cstdio>
#include <string>
#include <vector>

#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

using topstack::SlotArray;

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

// Records which objects are destroyed, to check the right destructor runs at the right time.
static std::vector<int> destroyed;
struct Tracer {
    int id = 0;                       // 0: an empty slot's object
    Tracer() = default;
    explicit Tracer(int i) : id(i) {}
    Tracer(const Tracer&) = delete;   // never copied or moved: built in place
    Tracer& operator=(const Tracer&) = delete;
    ~Tracer() { if (id != 0) destroyed.push_back(id); }
};

static void basics() {
    SlotArray<int> a;
    CHECK(a.size() == 0 && a.count() == 0 && !a.has(0));
    CHECK(a.resize(8) && a.size() == 8 && a.count() == 0);
    CHECK(!a.has(3) && a.mark(3) == 0);
    a.emplace(3, 30);
    a.emplace(7, 70);
    CHECK(a.has(3) && a.get(3) == 30 && a.count() == 2 && a.mark(3) == 1);
    a.get(3) += 1;
    CHECK(a.get(3) == 31);
    a.erase(3);
    CHECK(!a.has(3) && a.count() == 1 && a.has(7));
    a.emplace(3, 5);                  // a slot can be filled again
    CHECK(a.get(3) == 5);
    int seen = 0, sum = 0;
    a.for_each([&](std::size_t i, int& v) { ++seen; sum += static_cast<int>(i) + v; });
    CHECK(seen == 2 && sum == 3 + 5 + 7 + 70);
}

// erase runs the destructor of the object being erased, right then.
static void destructors() {
    destroyed.clear();
    {
        SlotArray<Tracer> a;
        a.resize(4);
        a.emplace(0, 10);
        a.emplace(2, 20);
        a.emplace(3, 30);
        a.erase(2);
        CHECK(destroyed == std::vector<int>{20});
        a.truncate(3);                 // drops slot 3, holding 30
        CHECK(destroyed == (std::vector<int>{20, 30}) && a.count() == 1 && a.size() == 3);
        a.clear();
        CHECK(destroyed == (std::vector<int>{20, 30, 10}) && a.count() == 0);
        a.emplace(1, 40);
    }                                  // the array's end destroys what is left
    CHECK(destroyed == (std::vector<int>{20, 30, 10, 40}));
}

// Slots never move, and a pointer kept past erase reads a valid empty object.
static void stable_and_stale() {
    SlotArray<std::string> a;
    a.resize(2);
    std::string& s = a.emplace(1, "hello, a string long enough to live on the heap");
    const std::string* before = &s;
    CHECK(a.resize(100000) && &a.get(1) == before);
    a.erase(1);
    CHECK(before->empty());            // the stale pointer sees the empty object
}

static void marks() {
    SlotArray<int> a;
    a.resize(16);
    a.emplace(4, 1);
    a.set_mark(4, 0x5A);
    CHECK(a.mark(4) == 0x5A && a.has(4) && a.marks()[4] == 0x5A && a.marks()[5] == 0);
}

static void own_stack_set() {
    topstack::StackSet set;
    SlotArray<long> a(set);
    bool ok = a.resize(1000);
    for (std::size_t i = 0; i < 1000; i += 3) a.emplace(i, static_cast<long>(i));
    long sum = 0;
    a.for_each([&](std::size_t, long& v) { sum += v; });
    CHECK(ok && a.count() == 334 && sum == 3 * (333 * 334 / 2));
}

static void misuse_stops() {
    CHECK(aborts([] { SlotArray<int> a; a.resize(2); (void)a.get(0); }));
    CHECK(aborts([] { SlotArray<int> a; a.resize(2); a.emplace(2, 1); }));
    CHECK(aborts([] { SlotArray<int> a; a.resize(2); a.emplace(1, 1); a.emplace(1, 2); }));
    CHECK(aborts([] { SlotArray<int> a; a.resize(2); a.erase(1); }));
    CHECK(aborts([] { SlotArray<int> a; a.resize(2); a.emplace(0, 1); a.set_mark(0, 0); }));
}

int main() {
    basics();
    destructors();
    stable_and_stale();
    marks();
    own_stack_set();
    misuse_stops();
    std::printf(failures ? "%d FAILED\n" : "all passed\n", failures);
    return failures ? 1 : 0;
}

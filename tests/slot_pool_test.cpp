#include <topstack/slot_pool.hpp>

#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

using topstack::SlotPool;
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

struct Enemy { int id = 0; float x = 0, y = 0; };

// Holds a resource while its id isn't 0; counts how many are held.
struct Handle {
    static inline int open = 0;
    int id = 0;
    Handle() = default;
    explicit Handle(int i) : id(i) { if (id) ++open; }
    Handle(Handle&& o) noexcept : id(std::exchange(o.id, 0)) {}
    Handle& operator=(Handle&& o) noexcept {
        if (this != &o) { if (id) --open; id = std::exchange(o.id, 0); }
        return *this;
    }
    ~Handle() { if (id) --open; }
};

// Throws from its constructor when asked to.
struct Picky {
    int v = 0;
    Picky() = default;
    explicit Picky(int x) : v(x) { if (x < 0) throw std::runtime_error("negative"); }
};

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    // make, then free in any order: the slot freed last is the one reused.
    {
        SlotPool<Enemy> pool;
        Enemy* a = pool.make(1, 1.f, 1.f);
        Enemy* b = pool.make(2, 2.f, 2.f);
        Enemy* c = pool.make(3, 3.f, 3.f);
        CHECK(a && b && c && a != b && b != c);
        CHECK(a->id == 1 && b->id == 2 && c->id == 3);
        CHECK(pool.slots() == 3 && pool.live() == 3);
        pool.free(b);
        CHECK(pool.slots() == 3 && pool.live() == 2);
        pool.free(a);
        Enemy* d = pool.make(4, 4.f, 4.f);
        Enemy* e = pool.make(5, 5.f, 5.f);
        CHECK(d == a && e == b);                       // last freed, first reused
        CHECK(d->id == 4 && e->id == 5 && c->id == 3);
        Enemy* f = pool.make(6, 6.f, 6.f);
        CHECK(f == c + 1 && pool.slots() == 4 && pool.live() == 4);
    }

    // Slots never move: pointers taken early stay valid through a million makes.
    {
        SlotPool<Enemy> pool;
        Enemy* first = pool.make(-1, 0.f, 0.f);
        bool made = true;
        for (int i = 0; i < 1'000'000; i++) made &= pool.make(i, 0.f, 0.f) != nullptr;
        CHECK(made && first->id == -1 && pool.slots() == 1'000'001);
        CHECK(pool.index_of(first) == 0 && &pool[0] == first);
    }

    // Plain structs: a freed slot keeps its old value until it's reused; then a pointer
    // kept past free() sees the new object, never anything that isn't an Enemy.
    {
        SlotPool<Enemy> pool;
        Enemy* a = pool.make(7, 1.f, 2.f);
        Enemy* stale = a;
        pool.free(a);
        CHECK(stale->id == 7 && stale->y == 2.f);
        Enemy* b = pool.make(8, 3.f, 4.f);
        CHECK(b == stale && stale->id == 8 && stale->y == 4.f);
    }

    // Types that own something: free() releases it at once and leaves an empty T.
    {
        {
            SlotPool<Handle> pool;
            Handle* a = pool.make(1);
            Handle* b = pool.make(2);
            (void)pool.make(3);
            CHECK(Handle::open == 3);
            pool.free(b);
            CHECK(Handle::open == 2 && b->id == 0);    // released, slot holds Handle{}
            Handle* d = pool.make(4);
            CHECK(d == b && d->id == 4 && Handle::open == 3);
            pool.free(a);
            CHECK(Handle::open == 2);
        }
        CHECK(Handle::open == 0);                       // the pool destroys every slot
    }
    {
        SlotPool<std::string> pool;
        std::string* s = pool.make(100, 'x');
        pool.free(s);
        CHECK(s->empty());
        std::string* t = pool.make("again");
        CHECK(t == s && *t == "again");
    }

    // Indices.
    {
        SlotPool<int> pool;
        for (int i = 0; i < 10; i++) (void)pool.make(i * 10);
        CHECK(pool[7] == 70 && pool.index_of(&pool[7]) == 7);
        pool.free_index(7);
        pool.free_index(2);
        CHECK(pool.live() == 8);
        int* p = pool.make(-2);
        CHECK(pool.index_of(p) == 2 && pool[2] == -2);
        CHECK(pool.make_index(-7) == 7 && pool[7] == -7);   // reuses the slot freed first
        CHECK(pool.make_index(100) == 10 && pool[10] == 100 && pool.slots() == 11);
    }

    // recycle_all: everything free, memory kept, slots reused from 0 up.
    {
        SlotPool<Handle> pool;
        Handle* first = pool.make(1);
        for (int i = 2; i <= 5; i++) (void)pool.make(i);
        pool.recycle_all();
        CHECK(pool.live() == 0 && pool.slots() == 5 && Handle::open == 0);
        Handle* a = pool.make(10);
        Handle* b = pool.make(11);
        CHECK(a == first && b == first + 1 && Handle::open == 2);
        pool.free(b);                                   // the free list still works after
        CHECK(pool.make(12) == b && pool.live() == 2);
    }

    // A constructor that throws while reusing a slot leaves the slot free.
    {
        SlotPool<Picky> pool;
        Picky* a = pool.make(1);
        pool.free(a);
        bool threw = false;
        try { (void)pool.make(-1); } catch (const std::runtime_error&) { threw = true; }
        CHECK(threw && pool.live() == 0);
        Picky* b = pool.make(2);
        CHECK(b == a && b->v == 2 && pool.live() == 1);
    }

    // Several pools and a GrowBuf at once, on one set.
    {
        StackSet set;
        SlotPool<Enemy> enemies(set);
        SlotPool<int> scores(set);
        topstack::GrowBuf<int> log(set);
        bool ok = true;
        for (int i = 0; i < 10'000; i++) {
            Enemy* e = enemies.make(i, 0.f, 0.f);
            int* s = scores.make(i * 2);
            ok &= e && s && log.push(i) != nullptr;
            if (i % 3 == 0) { enemies.free(e); scores.free(s); }
        }
        CHECK(ok && enemies.live() == 6666 && scores.live() == 6666 && log.size() == 10'000);
    }

    // Out of space: make returns nullptr, and freed slots are still reused.
    {
        StackSet set(std::size_t(1) << 20, 64 << 10);   // 64 KB per buffer stack
        SlotPool<std::uint64_t> pool(set);
        std::uint64_t* last = nullptr;
        std::size_t made = 0;
        while (std::uint64_t* p = pool.make(made)) { last = p; made++; }
        CHECK(made > 0 && made == pool.slots());
        pool.free(last);
        CHECK(pool.make(std::uint64_t(42)) == last && *last == 42);
        CHECK(pool.make(std::uint64_t(43)) == nullptr);
    }

    // A moved pool keeps its slots where they were.
    {
        SlotPool<int> a;
        int* p = a.make(5);
        SlotPool<int> b(std::move(a));
        CHECK(b.index_of(p) == 0 && *p == 5);
        b.free(p);
        CHECK(a.live() == 0 && a.slots() == 0);       // moved-from: empty (using it is a bug, like a GrowBuf)
        CHECK(b.make(6) == p && b.live() == 1);
    }

    // Rule violations stop the program.
    CHECK(aborts([] { SlotPool<int> pool; (void)pool.make(1); int x = 0; pool.free(&x); }));
    CHECK(aborts([] {
        SlotPool<Enemy> pool; Enemy* e = pool.make(1, 0.f, 0.f);
        pool.free(reinterpret_cast<Enemy*>(reinterpret_cast<char*>(e) + 4));   // inside a slot
    }));
    CHECK(aborts([] {
        SlotPool<int> a, b; (void)a.make(1); int* q = b.make(2); a.free(q);    // another pool's
    }));
#if TOPSTACK_POOL_CHECKS
    CHECK(aborts([] { SlotPool<int> pool; (void)pool.make(1); pool.free_index(1); }));
    CHECK(aborts([] { SlotPool<int> pool; int* p = pool.make(1); pool.free(p); pool.free(p); }));
    CHECK(aborts([] {
        SlotPool<int> pool; (void)pool.make(1); pool.recycle_all(); pool.free_index(0);
    }));
#endif

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

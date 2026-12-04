#include <topstack/fail.hpp>
#include <topstack/safe_ptr.hpp>
#include <topstack/scratch.hpp>
#include <topstack/slot_pool.hpp>

#include <cstdint>
#include <cstdio>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#ifndef _WIN32
#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

using topstack::SafePtr;
using topstack::Scope;
using topstack::Scratch;
using topstack::Stack;
using topstack::StackSet;
using topstack::Tracked;
using topstack::make;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

#ifndef _WIN32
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
#endif

struct Node { int v; std::string name; };
struct Base { int b = 1; virtual ~Base() = default; };
struct Derived : Base { int d = 2; };
struct Enemy { int hp = 0; };

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    // Alive while its Scope is open; destroyed when it ends.
    {
        SafePtr<Node> p;
        {
            Scope scope;
            auto* n = make<Tracked<Node>>(1, "one");
            p = n;
            CHECK(p.alive() && p->v == 1 && p.get() == &n->value && (*p).name == "one");
        }
        CHECK(!p.alive() && p);                 // still set, no longer alive
    }

    // The same with a Scratch.
    {
        SafePtr<Node> p;
        {
            Scratch tmp;
            p = tmp.make<Tracked<Node>>(2, "two");
            CHECK(p.alive());
        }
        CHECK(!p.alive());
    }

    // Kept objects stay alive: made with plain make inside a Scratch.
    {
        Scope outer;
        SafePtr<Node> p;
        {
            Scratch tmp;
            (void)tmp.make<Tracked<Node>>(0, "temp");
            p = make<Tracked<Node>>(3, "kept");
        }
        CHECK(p.alive() && p->name == "kept");
    }

    // The memory is reused by a new object at the same address: the old SafePtr is
    // still caught, the new one works.
    {
        Scope outer;
        SafePtr<Node> old_p, new_p;
        Tracked<Node>* first;
        Tracked<Node>* second;
        { Scope s; first = make<Tracked<Node>>(4, "first"); old_p = first; }
        { Scope s; second = make<Tracked<Node>>(5, "second"); new_p = second;
          CHECK(second == first && !old_p.alive() && new_p.alive() && new_p->v == 5); }
    }

    // The whole stack is destroyed: the check doesn't touch its memory, so this is safe
    // (and clean under AddressSanitizer).
    {
        SafePtr<Node> p;
        {
            auto [s, err] = Stack::create();
            p = s->make<Tracked<Node>>(6, "on a stack that goes away");
            CHECK(p.alive());
        }
        CHECK(!p.alive());
    }

    // A local variable, and the heap.
    {
        SafePtr<int> local;
        { Tracked<int> x = 7; local = x; CHECK(local.alive() && *local == 7); }
        CHECK(!local.alive());
        auto* h = new Tracked<int>(8);
        SafePtr<int> heap = h;
        CHECK(heap.alive());
        delete h;
        CHECK(!heap.alive());
    }

    // A copy or a move is a new object; assigning a new value ends the old one.
    {
        Tracked<Node> a(9, "a");
        SafePtr<Node> pa = a;
        Tracked<Node> b = a;
        Tracked<Node> c = std::move(b);
        SafePtr<Node> pc = c;
        CHECK(pa.alive() && pc.alive() && pa != pc && c->v == 9);
        a = Tracked<Node>(10, "new a");
        CHECK(!pa.alive() && a->v == 10 && pc.alive());
        SafePtr<Node> pa2 = a;
        CHECK(pa2.alive() && pa2->name == "new a");
    }

    // SlotPool: freeing a slot ends its object; reusing the slot makes a new one.
    {
        StackSet set;
        topstack::SlotPool<Tracked<Enemy>> pool(set);
        Tracked<Enemy>* e = pool.make(Enemy{100});
        SafePtr<Enemy> pe = e;
        CHECK(pe.alive() && pe->hp == 100);
        pool.free(e);
        CHECK(!pe.alive());
        Tracked<Enemy>* again = pool.make(Enemy{50});
        SafePtr<Enemy> pa = again;
        CHECK(again == e && !pe.alive() && pa.alive() && pa->hp == 50);
    }

    // Conversions: to a base class and to const; null.
    {
        Tracked<Derived> d;
        SafePtr<Base> pb = d;
        SafePtr<Derived> pd = d;
        SafePtr<const Derived> pcd = pd;
        CHECK(pb->b == 1 && pcd->d == 2 && pb.alive());
        SafePtr<Node> none;
        SafePtr<Node> also_none = nullptr;
        CHECK(!none && none.get() == nullptr && !none.alive() && none == nullptr && none == also_none);
    }

    // fail() through a Scope: the cleanup notes run, so the objects are destroyed.
    {
        static SafePtr<Node> seen;
        auto r = topstack::catch_from<int>([] {
            Scope scope;
            seen = make<Tracked<Node>>(11, "failed");
            topstack::fail(3);
        });
        CHECK(r.failed && !seen.alive());
    }

    // Slots are reused: a million objects made and destroyed use only a few.
    {
        std::vector<SafePtr<int>> ptrs;
        for (int round = 0; round < 1000; round++) {
            Scope scope;
            for (int i = 0; i < 1000; i++) {
                auto* t = make<Tracked<int>>(i);
                if (i == 0) ptrs.push_back(t);
            }
        }
        bool all_dead = true;
        for (auto& p : ptrs) all_dead = all_dead && !p.alive();
        CHECK(all_dead && topstack::detail::slot_shared().table->used() < 64 * 1024);
    }

    // A slot whose counter reaches its last value is never used again, so an old SafePtr
    // can't match a new object by coincidence. (Counters set by hand to get there.)
    {
        using namespace topstack::detail;
        std::uint32_t s = take_slot();
        gens[s].store(last_gen - 1);
        retire_slot(s);
        bool reused = false;
        std::vector<std::uint32_t> taken;
        for (int i = 0; i < 200; i++) { taken.push_back(take_slot()); reused = reused || taken.back() == s; }
        for (auto t : taken) retire_slot(t);
        CHECK(!reused && gens[s].load() == last_gen);

        std::uint32_t r = take_slot();
        gens[r].store(last_gen - 2);
        std::uint32_t same = renew_slot(r);      // one more use left
        std::uint32_t moved = renew_slot(same);  // worn out: a fresh slot
        CHECK(same == r && moved != r && gens[r].load() == last_gen);
        retire_slot(moved);
    }

    // Threads: objects made on one thread, checked on another; many threads at once.
    {
        SafePtr<Node> from_thread;
        Tracked<Node>* made = nullptr;
        std::thread t([&] { made = new Tracked<Node>(12, "thread"); from_thread = made; });
        t.join();
        CHECK(from_thread.alive() && from_thread->v == 12);
        std::thread killer([&] { delete made; });
        killer.join();
        CHECK(!from_thread.alive());

        std::vector<std::thread> workers;
        std::vector<int> ok(8, 0);
        for (int w = 0; w < 8; w++) {
            workers.emplace_back([&ok, w] {
                bool good = true;
                for (int round = 0; round < 200; round++) {
                    std::vector<SafePtr<int>> mine;
                    {
                        Scope scope;
                        for (int i = 0; i < 100; i++) mine.push_back(make<Tracked<int>>(i));
                        for (auto& p : mine) good = good && p.alive();
                    }
                    for (auto& p : mine) good = good && !p.alive();
                }
                ok[w] = good;
            });
        }
        for (auto& w : workers) w.join();
        bool all = true;
        for (int v : ok) all = all && v;
        CHECK(all);
    }

#ifndef _WIN32
    // Rule violations: using a destroyed object, or a null SafePtr.
    CHECK(aborts([] {
        SafePtr<Node> p;
        { Scope scope; p = make<Tracked<Node>>(1, "x"); }
        (void)p->v;
    }));
    CHECK(aborts([] {
        SafePtr<Node> p;
        { Scratch tmp; p = tmp.make<Tracked<Node>>(1, "x"); }
        (void)p.get();
    }));
    CHECK(aborts([] {
        SafePtr<Node> p;
        (void)p->v;
    }));
#endif

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

// Tests for heap_pool.hpp. Death tests fork and expect an abort.
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

struct Account { long balance, limit; Account(long b, long l) : balance(b), limit(l) {} };
struct Message { char text[16]; };
struct Shape { virtual ~Shape() {} virtual int sides() const = 0; long id = 0; };
struct Square : Shape { int sides() const override { return 4; } long w = 1; };
struct Tri : Shape { int sides() const override { return 3; } long w = 2; };
struct Big { char data[4000]; };
struct alignas(64) Wide { long x; };
struct Logged { static inline std::string log; char c; explicit Logged(char x) : c(x) {} ~Logged() { log += c; } long pad; };
struct Payload { long v[6]; };
struct Tree { Tree* kid = nullptr; static inline int dead = 0; Tree() {} ~Tree() { topstack::heap_delete(kid); ++dead; } long pad; };
struct Counted { static inline int live = 0; Counted() { ++live; } ~Counted() { --live; } long pad[3]; };

static int failures = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); ++failures; } } while (0)

template <class F> bool dies(F f) {
    fflush(nullptr);
    pid_t pid = fork();
    if (pid == 0) { int fd = open("/dev/null", 1); dup2(fd, 2); f(); _exit(0); }
    int st; waitpid(pid, &st, 0);
    return WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT;
}

int main() {
    // Same type reuses its own slots; different types never share a page.
    Account* a = topstack::heap_new<Account>(100, 500);
    CHECK(a->balance == 100 && a->limit == 500);
    topstack::heap_delete(a);
    Account* a2 = topstack::heap_new<Account>(1, 2);
    CHECK(a2 == a);
    Message* m = topstack::heap_new<Message>();
    CHECK((reinterpret_cast<std::uintptr_t>(m) >> 12) != (reinterpret_cast<std::uintptr_t>(a2) >> 12));

    // Many objects across several blocks, all distinct and aligned.
    std::vector<Account*> v;
    for (int i = 0; i < 20000; ++i) v.push_back(topstack::heap_new<Account>(i, i));
    for (int i = 0; i < 20000; ++i) CHECK(v[i]->balance == i);
    for (auto* p : v) topstack::heap_delete(p);
    Wide* w = topstack::heap_new<Wide>();
    CHECK(reinterpret_cast<std::uintptr_t>(w) % 64 == 0);
    topstack::heap_delete(w);
    Big* b = topstack::heap_new<Big>();
    std::memset(b->data, 1, sizeof b->data);
    topstack::heap_delete(b);

    // Constructors and destructors run.
    { Counted* c = topstack::heap_new<Counted>(); CHECK(Counted::live == 1); topstack::heap_delete(c); CHECK(Counted::live == 0); }

    // Delete through a base pointer finds the real pool.
    Shape* s = topstack::heap_new<Square>();
    Shape* t = topstack::heap_new<Tri>();
    CHECK(s->sides() == 4 && t->sides() == 3);
    topstack::heap_delete(s);
    topstack::heap_delete(t);
    CHECK(topstack::heap_new<Square>() == s);

    // A topstack::Scope owns what heap_new makes inside it and destroys it at
    // the brace, newest first. Outside any Scope, nothing is owned.
    {
        Logged::log.clear();
        Logged* loose = topstack::heap_new<Logged>('x');
        CHECK(topstack::scope_owned() == 0);
        {
            topstack::Scope sc;
            topstack::heap_new<Logged>('a');
            topstack::heap_new<Logged>('b');
            CHECK(topstack::scope_owned() == 2);
        }
        CHECK(Logged::log == "ba");
        CHECK(topstack::scope_owned() == 0);
        topstack::heap_delete(loose);
        CHECK(Logged::log == "bax");
    }
    // Inside a Scope, heap_new takes the next slot on its type's Scope stack.
    // Deleting the newest object frees its slot at once; deleting an older one
    // holds its slot until the brace, or until everything above it is deleted.
    {
        Account* x;
        {
            topstack::Scope sc;
            x = topstack::heap_new<Account>(1, 1);
            Account* y = topstack::heap_new<Account>(2, 2);
            topstack::heap_delete(x);                       // y is newer: x's slot waits
            CHECK(x->balance == 1);                         // with its contents
            Account* z = topstack::heap_new<Account>(3, 3);
            CHECK(z != x);
            topstack::heap_delete(z);                       // newest: freed at once
            CHECK(topstack::heap_new<Account>(4, 4) == z);  // so it is reused
            topstack::heap_delete(z);
            topstack::heap_delete(y);                       // y, then the waiting x, freed
            CHECK(topstack::heap_new<Account>(6, 6) == x);
            CHECK(topstack::scope_owned() == 0);            // no destructors: nothing to note
        }
        // The next Scope starts where this one did.
        { topstack::Scope sc; CHECK(topstack::heap_new<Account>(7, 7) == x); }
        // A nested Scope rewinds to its own start, not its parent's.
        {
            topstack::Scope outer;
            Account* a = topstack::heap_new<Account>(1, 1);
            Account* b;
            { topstack::Scope inner; b = topstack::heap_new<Account>(2, 2); topstack::heap_new<Account>(3, 3); }
            CHECK(topstack::heap_new<Account>(4, 4) == b);
            CHECK(a->balance == 1);
            // A parent's object deleted inside a nested Scope is the parent's
            // to reuse, not the nested Scope's: it must outlive that one.
            Account* top = topstack::heap_new<Account>(5, 5);
            {
                topstack::Scope inner;
                topstack::heap_delete(top);
                CHECK(topstack::heap_new<Account>(6, 6) != top);
                CHECK(top->balance == 5);
            }
            CHECK(topstack::heap_new<Account>(7, 7) == top);
        }
        // Outside every Scope, heap_new uses the ordinary pool.
        Account* r = topstack::heap_new<Account>(5, 5);
        CHECK(r != x);
        topstack::heap_delete(r);
    }
    // Escape: owned by the Scope outside instead.
    {
        Logged::log.clear();
        Logged* kept;
        {
            topstack::Scope outer;
            {
                topstack::Scope inner;
                topstack::heap_new<Logged>('t');
                topstack::Escape<Logged> k('k');
                kept = k;
                topstack::heap_new<Logged>('e');
            }
            CHECK(Logged::log == "et");
            CHECK(kept->c == 'k');
            CHECK(topstack::scope_owned() == 1);
        }
        CHECK(Logged::log == "etk");
        // With no Scope outside, an escaped object belongs to nobody.
        Logged::log.clear();
        Logged* free1;
        {
            topstack::Scope sc;
            free1 = topstack::Escape<Logged>('f');
        }
        CHECK(Logged::log.empty());
        topstack::heap_delete(free1);
        CHECK(Logged::log == "f");
    }
    // Escape<T> as a function's return value: the object outlives the
    // function's Scope and belongs to the caller's.
    {
        Logged::log.clear();
        {
            topstack::Scope caller;
            auto make = [] {
                topstack::Scope s;
                topstack::heap_new<Logged>('t');                 // dies with s
                topstack::Escape<Logged> out('o');
                return out;
            };
            topstack::Escape<Logged> got = make();
            CHECK(Logged::log == "t");
            CHECK(got->c == 'o' && (*got).c == 'o');
            topstack::Escape<Logged> copy = got;                 // a copy names the same object
            CHECK(copy.get() == got.get());
            CHECK(topstack::scope_owned() == 1);
        }
        CHECK(Logged::log == "to");
        // Escape<Square> converts to Escape<Shape>.
        topstack::Scope outer;
        Shape* s;
        {
            topstack::Scope inner;
            topstack::Escape<Shape> e = topstack::Escape<Square>();
            s = e;
        }
        CHECK(s->sides() == 4);
        static_assert(sizeof(topstack::Escape<Shape>) == sizeof(Shape*));
        static_assert(!std::is_convertible_v<Shape*, topstack::Escape<Shape>>);   // no turning a pointer into one
    }
    // A destructor that deletes objects its Scope also owns works in either order.
    {
        Tree::dead = 0;
        { topstack::Scope sc; Tree* parent = topstack::heap_new<Tree>(); parent->kid = topstack::heap_new<Tree>(); }
        CHECK(Tree::dead == 2);   // kid destroyed first; parent's delete of it is skipped
        Tree::dead = 0;
        { topstack::Scope sc; Tree* kid = topstack::heap_new<Tree>(); Tree* parent = topstack::heap_new<Tree>(); parent->kid = kid; }
        CHECK(Tree::dead == 2);   // parent first, and it deletes kid
        CHECK(topstack::scope_owned() == 0);
    }
    // Delete through a base pointer inside a Scope.
    {
        topstack::Scope sc;
        Shape* sq = topstack::heap_new<Square>();
        topstack::heap_delete(sq);
        CHECK(topstack::scope_owned() == 0);
    }
    // Deleting an owned object twice, or on another thread, stops the program.
    CHECK(dies([] { topstack::Scope sc; Account* x = topstack::heap_new<Account>(1, 1); topstack::heap_new<Account>(2, 2); topstack::heap_delete(x); topstack::heap_delete(x); }));
    CHECK(dies([] { topstack::Scope sc; Account* x = topstack::heap_new<Account>(1, 1); std::thread th([x] { topstack::heap_delete(x); }); th.join(); }));
    CHECK(dies([] { topstack::Scope sc; Account* x = topstack::heap_new<Account>(1, 1); topstack::heap_delete(x); topstack::heap_delete(x); }));
    CHECK(dies([] { topstack::Scope sc; Logged* x = topstack::heap_new<Logged>('d'); topstack::heap_new<Logged>('e'); topstack::heap_delete(x); topstack::heap_delete(x); }));
    // Deleting an object after its Scope has ended stops the program too
    // (while its slot isn't reused yet).
    CHECK(dies([] { Account* x; { topstack::Scope sc; x = topstack::heap_new<Account>(1, 1); } topstack::heap_delete(x); }));
    CHECK(dies([] { topstack::Scope outer; Account* x; { topstack::Scope sc; topstack::heap_new<Account>(1, 1); x = topstack::heap_new<Account>(1, 1); } topstack::heap_delete(x); }));
    // An outer Scope's object deleted twice from inside a nested Scope.
    CHECK(dies([] { topstack::Scope outer; Account* x = topstack::heap_new<Account>(1, 1); { topstack::Scope sc; topstack::heap_new<Account>(2, 2); topstack::heap_delete(x); topstack::heap_delete(x); } }));
    // Deleted under an inner Scope's objects, it is on top again once that Scope ends.
    CHECK(dies([] { topstack::Scope outer; topstack::heap_new<Account>(1, 1); Account* x = topstack::heap_new<Account>(1, 1); { topstack::Scope sc; topstack::heap_new<Account>(2, 2); topstack::heap_delete(x); } topstack::heap_delete(x); }));

    // Objects made on one thread and freed on another come back to the owner.
    {
        std::vector<Account*> made;
        for (int i = 0; i < 1000; ++i) made.push_back(topstack::heap_new<Account>(i, 0));
        std::thread th([&] { for (auto* p : made) topstack::heap_delete(p); });
        th.join();
        int reused = 0;
        std::vector<Account*> again;
        // Use up the local free list and block, then remote frees come back.
        for (int i = 0; i < 40000; ++i) {
            Account* p = topstack::heap_new<Account>(0, 0);
            for (auto* q : made) if (q == p) { ++reused; break; }
            again.push_back(p);
            if (reused) break;
        }
        CHECK(reused > 0);
        for (auto* p : again) topstack::heap_delete(p);
        // Threads each get their own pool.
        Account* mine = topstack::heap_new<Account>(0, 0);
        Account* theirs = nullptr;
        std::thread t2([&] { theirs = topstack::heap_new<Account>(0, 0); });
        t2.join();
        CHECK((reinterpret_cast<std::uintptr_t>(mine) >> 16) != (reinterpret_cast<std::uintptr_t>(theirs) >> 16));
        topstack::heap_delete(theirs);
        topstack::heap_delete(mine);
    }

    // Bad deletes stop the program.
    CHECK(dies([] { Account* p = topstack::heap_new<Account>(1, 1); topstack::heap_delete(reinterpret_cast<Message*>(p)); }));
    CHECK(dies([] { Account* p = topstack::heap_new<Account>(1, 1); topstack::heap_delete(reinterpret_cast<Account*>(reinterpret_cast<char*>(p) + 8)); }));
    CHECK(dies([] { Account x(1, 1); topstack::heap_delete(&x); }));
    CHECK(dies([] { Account* p = new Account(1, 1); topstack::heap_delete(p); }));
    // A Square's memory made to look like a Tri (overwritten vtable).
    CHECK(dies([] {
        Square* sq = topstack::heap_new<Square>();
        Tri* tr = topstack::heap_new<Tri>();
        std::memcpy(static_cast<void*>(sq), static_cast<void*>(tr), sizeof(void*));
        topstack::heap_delete(static_cast<Shape*>(sq));
    }));
    // Same objects, deleted honestly, are fine.
    CHECK(!dies([] { Square* sq = topstack::heap_new<Square>(); topstack::heap_delete(static_cast<Shape*>(sq)); }));


    // Trimming: free most of a big pool and its empty blocks go back on their own.
    {
        const std::size_t before = topstack::heap_resident_bytes();
        std::vector<Payload*> v2;
        for (int i = 0; i < 200000; ++i) v2.push_back(topstack::heap_new<Payload>());
        const std::size_t full = topstack::heap_resident_bytes();
        CHECK(full - before >= 200000 * sizeof(Payload));
        for (std::size_t i = 2000; i < v2.size(); ++i) topstack::heap_delete(v2[i]);  // keep the first 2000
        const std::size_t after = topstack::heap_resident_bytes();
        CHECK(after > before + (full - before) / 2);    // not yet: blocks must stay empty a while
        for (int round = 0; round < 4; ++round) {       // the program keeps working for a while
            usleep(60 * 1000);
            for (int i = 0; i < 500000; ++i) topstack::heap_delete(topstack::heap_new<Payload>());
        }
        CHECK(topstack::heap_resident_bytes() < before + (full - before) / 4);   // given back on its own
        // A released block's memory reads zero and is reused only by Payload.
        Payload* again = topstack::heap_new<Payload>();
        CHECK(topstack::detail::pool_of(again)->key == topstack::detail::type_key<Payload>());
        for (std::size_t i = 0; i < 2000; ++i) topstack::heap_delete(v2[i]);
        topstack::heap_delete(again);
        topstack::heap_trim();                                // and right away when asked
        CHECK(topstack::heap_resident_bytes() <= before + 64 * 1024 * 2);
    }


    // Memory: a Scope rewinds its Scope stacks and sweeps the pools that had
    // frees inside it. Runs left empty stay for quick reuse, and heap_trim (or
    // 50 ms unused) gives them back.
    {
        struct Item { long v[4]; };
        topstack::heap_trim();
        const std::size_t base = topstack::heap_resident_bytes();
        {
            topstack::Scope outer;
            std::vector<Item*> keep;
            {
                topstack::Scope sc;
                for (int i = 0; i < 100000; ++i) {
                    topstack::heap_new<Item>();
                    if (i < 100) keep.push_back(topstack::Escape<Item>());   // these 100 outlive sc
                }
                CHECK(topstack::heap_resident_bytes() >= base + 90000 * sizeof(Item));
            }
            CHECK(topstack::scope_owned() == 100);
            for (Item* k : keep) k->v[0] = 7;                  // survivors still usable
            topstack::heap_trim();
            // Left: the survivors' page and the bottom page of Item's Scope stack.
            CHECK(topstack::heap_resident_bytes() <= base + 2 * 4096);
        }
        CHECK(topstack::scope_owned() == 0);
        // Ordinary frees inside a Scope are reused at once.
        {
            topstack::Scope sc;
            topstack::Escape<Item> x;
            Item* raw = x;
            topstack::heap_delete(x);
            topstack::Escape<Item> y;
            CHECK(y.get() == raw);
            topstack::heap_delete(y);
        }
        topstack::heap_trim();
        CHECK(topstack::heap_resident_bytes() <= base + 64 * 1024);
    }

    std::printf("%s (%d failures)\n", failures ? "FAILED" : "all heap_pool tests passed", failures);
    return failures != 0;
}

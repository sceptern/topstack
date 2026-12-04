#include <topstack/escape.hpp>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/ref16.hpp>

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

using topstack::Escape;
using topstack::OptRef;
using topstack::OptRef16;
using topstack::Ref;
using topstack::Ref16;
using topstack::Scope;
using topstack::make;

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

static topstack::Stack& plain() { return topstack::plain_stack(); }

// Counts live objects, and how many were destroyed.
struct Tracker {
    static inline int alive = 0;
    static inline int destroyed = 0;
    int id = 0;
    std::string text;                            // long enough to live on the heap
    Tracker() { ++alive; }
    explicit Tracker(int i) : id(i), text(100, char('a' + i % 26)) { ++alive; }
    Tracker(Tracker&& o) noexcept : id(o.id), text(std::move(o.text)) { ++alive; }
    ~Tracker() { --alive; ++destroyed; }
};

struct Node { int v; OptRef<Node> next; };
struct Node16 { int v; OptRef16<Node> link; };
struct Self { int v; OptRef<int> me; };          // links to its own member
struct alignas(64) Wide { char c; };

static int* escape_int() {
    Scope scope;
    for (int i = 0; i < 100; i++) (void)make<int>(i);
    Escape<int> x = 42;
    return x.result();
}

static Tracker* escape_tracker(int id) {
    Scope scope;
    (void)make<Tracker>(-1);                     // a temporary with a destructor
    Escape<Tracker> t(id);
    (void)make<Tracker>(-2);
    return t.result();
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    // A plain value: the temporaries are freed, only the value is left.
    {
        Scope outer;
        std::size_t before = plain().used();
        int* p = escape_int();
        CHECK(*p == 42 && plain().used() - before == sizeof(int));
        CHECK(reinterpret_cast<std::uintptr_t>(p) % alignof(int) == 0);
    }

    // Several escapes, mixed sizes and alignments: placed in order, each aligned.
    {
        Scope outer;
        std::size_t before = plain().used();
        char* c; double* d; Wide* w; std::uint16_t* h;
        {
            Scope scope;
            (void)make<char>('t');
            Escape<char> ec = 'x';
            (void)plain().alloc(1000, 1);
            Escape<double> ed = 2.5;
            Escape<Wide> ew(Wide{'w'});
            (void)make<std::uint64_t>(9);
            Escape<std::uint16_t> eh = std::uint16_t(7);
            c = ec.result(); d = ed.result(); w = ew.result(); h = eh.result();
        }
        CHECK(*c == 'x' && *d == 2.5 && w->c == 'w' && *h == 7);
        CHECK(reinterpret_cast<std::uintptr_t>(d) % alignof(double) == 0 &&
              reinterpret_cast<std::uintptr_t>(w) % 64 == 0);
        CHECK(c < reinterpret_cast<char*>(d) && reinterpret_cast<char*>(d) < reinterpret_cast<char*>(w) &&
              reinterpret_cast<char*>(w) < reinterpret_cast<char*>(h));
        // the first escapee starts where the Scope began; the stack ends right after the last
        CHECK(plain().used() == before + static_cast<std::size_t>(reinterpret_cast<char*>(h + 1) - c));
    }

    // Values with destructors: temporaries destroyed at the Scope's end, the escapee
    // later, with the region around the Scope; each exactly once.
    {
        Tracker::alive = 0; Tracker::destroyed = 0;
        {
            Scope outer;
            Tracker* t = escape_tracker(5);
            CHECK(Tracker::alive == 1 && t->id == 5 && t->text == std::string(100, 'f'));
            CHECK(Tracker::destroyed == 3);       // the two temporaries, and the moved-from escapee
        }
        CHECK(Tracker::alive == 0);
    }

    // The escapee overlaps its own new place (first in the Scope, or right after a
    // small temporary): moved through a spare place.
    {
        Tracker::alive = 0;
        Scope outer;
        Tracker *a, *b;
        {
            Scope scope;
            Escape<Tracker> t(3);                 // already where it will end up
            a = t.result();
            CHECK(a == t.get());
        }
        {
            Scope scope;
            (void)make<std::uint64_t>(1);         // 8 bytes: the escapee moves 8 bytes down
            Escape<Tracker> t(4);
            b = t.result();
            CHECK(b != t.get() && reinterpret_cast<char*>(t.get()) - reinterpret_cast<char*>(b) <
                  static_cast<std::ptrdiff_t>(sizeof(Tracker)));
        }
        CHECK(a->id == 3 && a->text == std::string(100, 'd') && b->id == 4 && b->text == std::string(100, 'e'));
        CHECK(Tracker::alive == 2);
    }

    // Nested: an inner result lands inside the outer Scope and goes with it.
    {
        Tracker::alive = 0;
        std::size_t before = plain().used();
        {
            Scope outer;
            Tracker* t = escape_tracker(1);
            (void)make<int>(0);
            CHECK(t->id == 1 && Tracker::alive == 1);
        }
        CHECK(Tracker::alive == 0 && plain().used() == before);
    }

    // Links inside escaping values: to older data, to another escapee, to itself.
    {
        Scope outer;
        Node* older = make<Node>(0, nullptr);
        Node *a, *b;
        Self* self;
        {
            Scope scope;
            (void)plain().alloc(500, 1);
            Escape<Node> ea(1, older);
            (void)plain().alloc(300, 1);
            Escape<Node> eb(2, ea.get());
            Escape<Self> es(7, nullptr);          // fixed below, to point at its own v
            es->me = &es->v;
            a = ea.result(); b = eb.result(); self = es.result();
        }
        CHECK(a->v == 1 && a->next.get() == older && b->v == 2 && b->next.get() == a);
        CHECK(self->v == 7 && self->me.get() == &self->v);
    }

    // Lone links escaping.
    {
        Scope outer;
        Node* older = make<Node>(10, nullptr);
        Ref<Node>* r;
        OptRef<Node>* to_escapee;
        Node* n;
        {
            Scope scope;
            (void)plain().alloc(200, 1);
            Escape<Ref<Node>> er(older);
            Escape<Node> en(11, nullptr);
            Escape<OptRef<Node>> eo(en.get());
            r = er.result(); n = en.result(); to_escapee = eo.result();
        }
        CHECK(r->get() == older && to_escapee->get() == n && n->v == 11);
    }

    // Ref16, near and far (its relay tables): before and after the move.
    {
        Scope outer;
        Node* far_target = make<Node>(20, nullptr);
        (void)plain().alloc(100000, 1);           // more than 16 KB: Ref16 goes far
        Node* near_target = make<Node>(21, nullptr);
        Ref16<Node>* far_link;
        Node16* n16;
        {
            Scope scope;
            (void)plain().alloc(64, 1);
            Escape<Ref16<Node>> ef(far_target);
            Escape<Node16> en(5, near_target);
            far_link = ef.result(); n16 = en.result();
            CHECK(ef->get() == far_target);
        }
        CHECK(far_link->get() == far_target && n16->link.get() == near_target && n16->v == 5);
        (void)make<Node>(0, nullptr);             // the relay region stays sound after more work
        CHECK(far_link->get() == far_target);
    }

    // An Escape with no Scope around it is just make.
    {
        Tracker::alive = 0;
        auto m = plain().mark();
        {
            Escape<Tracker> t(9);
            CHECK(t.get() == t.result() && t->id == 9);
        }
        CHECK(Tracker::alive == 1);
        plain().rewind(m);
        CHECK(Tracker::alive == 0);
    }

    // A GrowBuf can escape: its handle moves, its data stays on its own stack.
    {
        Scope outer;
        topstack::GrowBuf<int>* buf;
        {
            Scope scope;
            Escape<topstack::GrowBuf<int>> eb;
            for (int i = 0; i < 1000; i++) (void)eb->push(i);
            buf = eb.result();
        }
        CHECK(buf->size() == 1000 && (*buf)[999] == 999 && buf->push(1000) != nullptr);
    }

    // A Scope on another stack in between: it leaves the outer Scope's escapes alone.
    {
        auto [other, err] = topstack::Stack::create();
        Scope outer;
        int* p;
        {
            Scope scope;                          // on the plain stack
            (void)make<int>(1);
            {
                Scope on_other(*other);           // innermost overall, but on another stack
                Escape<int> x = 77;               // goes with the plain stack's Scope
                p = x.result();
                (void)other->alloc(100, 1);
            }
            CHECK(topstack::detail::escape_count == 1);
        }
        CHECK(*p == 77 && topstack::detail::escape_count == 0);
    }

    // fail() through a Scope with an escape: everything is undone.
    {
        Tracker::alive = 0;
        std::size_t before = plain().used();
        auto r = topstack::catch_from<int>([] {
            Scope scope;
            Escape<Tracker> t(1);
            (void)make<Tracker>(2);
            topstack::fail(5);
        });
        CHECK(r.failed && r.error == 5 && Tracker::alive == 0 && plain().used() == before);
        CHECK(topstack::detail::escape_count == 0 && topstack::detail::innermost_scope == nullptr);
    }

#ifndef NDEBUG
    // Debug builds fill what a Scope frees, the escapee's old place too.
    {
        Scope outer;
        std::uint64_t* old_place;
        std::uint64_t* kept;
        {
            Scope scope;
            (void)make<std::uint64_t>(1);
            Escape<std::uint64_t> e = std::uint64_t(42);
            old_place = e.get(); kept = e.result();
        }
        std::uint64_t seen;
        std::memcpy(&seen, old_place, sizeof seen);
        CHECK(*kept == 42 && seen == 0xDDDDDDDDDDDDDDDDull);
    }
#endif

    // Rule violations: a link out of an escapee to something the Scope frees.
    CHECK(aborts([] {
        Scope scope;
        Node* tmp = make<Node>(1, nullptr);
        Escape<Node> e(2, tmp);
    }));
    CHECK(aborts([] {
        Scope scope;
        Node* tmp = make<Node>(1, nullptr);
        Escape<Ref<Node>> e(tmp);
    }));
    CHECK(aborts([] {
        Scope scope;
        Node* tmp = make<Node>(1, nullptr);
        Escape<Node16> e(2, tmp);
    }));
    CHECK(topstack::detail::relocating == nullptr);

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

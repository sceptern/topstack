#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/scratch.hpp>

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>

#ifndef _WIN32
#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

using topstack::OptRef;
using topstack::Scope;
using topstack::Scratch;
using topstack::Stack;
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

static Stack& plain() { return topstack::plain_stack(); }

// Counts live objects, and the order they were destroyed in.
struct Tracker {
    static inline int alive = 0;
    static inline int last_destroyed = 0;
    int id = 0;
    std::string text;                            // long enough to live on the heap
    explicit Tracker(int i) : id(i), text(100, char('a' + i % 26)) { ++alive; }
    ~Tracker() { --alive; last_destroyed = id; }
};

struct Node { int v; OptRef<Node> left, right; };
struct alignas(64) Wide { char c; };

// A helper that knows nothing about Scratch: its nodes are made with plain make.
static Node* leaf(int v) { return make<Node>(v, nullptr, nullptr); }

// Builds a tree of the given depth; the work list is temporary, the nodes are kept.
static Node* build(int depth) {
    Scratch tmp;
    Node** work = tmp.make_array<Node*>(std::size_t(1) << depth);
    int n = 1 << depth;
    for (int i = 0; i < n; i++) work[i] = leaf(i);
    while (n > 1) {
        for (int i = 0; i < n / 2; i++) work[i] = make<Node>(-1, work[2 * i], work[2 * i + 1]);
        n /= 2;
    }
    return work[0];
}

static int count(const Node* n) { return n ? 1 + count(n->left.get()) + count(n->right.get()) : 0; }

// Recursion with a Scratch at every level: returns the stacks seen, as a bit mask over two.
static Stack* first_seen = nullptr;
static Stack* second_seen = nullptr;
static bool only_two = true;
static int recurse(int levels) {
    Scratch tmp;
    Stack* s = &tmp.stack();
    if (!first_seen) first_seen = s;
    else if (!second_seen && s != first_seen) second_seen = s;
    else if (s != first_seen && s != second_seen) only_two = false;
    int* mine = tmp.make<int>(levels);
    int below = levels > 0 ? recurse(levels - 1) : 0;
    return *mine + below;                        // mine is intact after the inner levels
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    // Temporaries are freed; what plain make made is kept, where it was made.
    {
        Scope outer;
        std::size_t before = plain().used();
        int* kept;
        std::size_t scratch_start;
        {
            Scratch tmp;
            scratch_start = tmp.stack().used();
            for (int i = 0; i < 100; i++) (void)tmp.make<int>(i);
            kept = make<int>(42);
            (void)tmp.alloc(1000, 1);
            CHECK(tmp.stack().used() > scratch_start && &tmp.stack() != &plain());
        }
        CHECK(*kept == 42 && plain().used() - before == sizeof(int));
        Scratch again;                           // the same stack, back where it started
        CHECK(again.stack().used() == scratch_start);
    }

    // Destructors: tmp's run at its closing brace, in reverse order; kept ones later.
    {
        Tracker::alive = 0;
        {
            Scope outer;
            Tracker* kept;
            {
                Scratch tmp;
                (void)tmp.make<Tracker>(1);
                kept = make<Tracker>(2);
                (void)tmp.make<Tracker>(3);
                CHECK(Tracker::alive == 3);
            }
            CHECK(Tracker::alive == 1 && Tracker::last_destroyed == 1);
            CHECK(kept->id == 2 && kept->text == std::string(100, 'c'));
        }
        CHECK(Tracker::alive == 0);
    }

    // Alignment, arrays and the try_ calls.
    {
        Scratch tmp;
        (void)tmp.make<char>('x');
        Wide* w = tmp.make<Wide>(Wide{'w'});
        double* d = tmp.make_array<double>(10);
        void* a = tmp.alloc(3, 16);
        CHECK(reinterpret_cast<std::uintptr_t>(w) % 64 == 0 && w->c == 'w');
        d[9] = 1.5;
        CHECK(reinterpret_cast<std::uintptr_t>(d) % alignof(double) == 0 && d[9] == 1.5);
        CHECK(reinterpret_cast<std::uintptr_t>(a) % 16 == 0);
        auto m = tmp.try_make<int>(5);
        auto r = tmp.try_alloc(64, 8);
        auto ar = tmp.try_make_array<int>(4);
        CHECK(m.ptr && *m.ptr == 5 && r.ptr && ar.ptr);
        auto too_big = tmp.try_alloc(tmp.stack().reserved() + 1, 1);
        CHECK(too_big.ptr == nullptr && too_big.error != topstack::AllocError::Ok);
    }

    // A structure built by helpers that know nothing about Scratch: all of it is kept.
    {
        Scope outer;
        Node* root = build(10);
        (void)make<int>(0);                      // more work after: the tree is untouched
        CHECK(count(root) == 2047 && root->left->left->v == -1 && root->left->left->left->left->v == -1);
    }

    // Kept values never move: an address taken during the Scratch is valid after it.
    {
        Scope outer;
        Node* a;
        Node* b;
        {
            Scratch tmp;
            (void)tmp.make_array<char>(5000);
            a = make<Node>(1, nullptr, nullptr);
            b = make<Node>(2, a, nullptr);       // a 4-byte link between kept values
        }
        CHECK(a->v == 1 && b->left.get() == a);
    }

    // Nesting: the two stacks take turns; an inner Scratch leaves the outer one's data
    // alone, and can put its results on the outer one's stack.
    {
        Scratch t1;
        int* in1 = t1.make<int>(1);
        int* result;
        {
            Scratch t2;
            CHECK(&t2.stack() != &t1.stack() && &t2.stack() != &plain());
            (void)t2.make_array<int>(100);
            result = t1.make<int>(7);            // results on the outer Scratch: allowed
            {
                Scratch t3;
                CHECK(&t3.stack() == &t1.stack());
                (void)t3.make_array<int>(100);   // above t1's data, freed with t3
            }
            int* more = t1.make<int>(8);         // t3 is gone: t1 can be used again
            CHECK(*more == 8);
        }
        CHECK(*in1 == 1 && *result == 7);
    }

    // Recursion: a Scratch at every level, any depth, two stacks between them.
    {
        first_seen = second_seen = nullptr;
        only_two = true;
        int sum = recurse(5000);
        CHECK(sum == 5000 * 5001 / 2 && only_two && second_seen != nullptr);
    }

    // A GrowBuf: made on tmp (its data on a stack of its own, given back with tmp), or
    // growing on tmp's own stack.
    {
        int lent = topstack::default_set().lent();
        {
            Scratch tmp;
            auto* buf = tmp.make<topstack::GrowBuf<int>>();
            for (int i = 0; i < 1000; i++) (void)buf->push(i);
            CHECK(buf->size() == 1000 && topstack::default_set().lent() == lent + 1);
        }
        CHECK(topstack::default_set().lent() == lent);
        Scratch tmp;
        topstack::GrowBuf<int> buf(tmp.stack());
        for (int i = 0; i < 1000; i++) (void)buf.push(i);
        CHECK(buf.size() == 1000 && buf[999] == 999);
    }

    // fail() through Scratches: everything on them is undone, and the nesting is back
    // where it was, so the next Scratch gets the same stack as before.
    {
        Tracker::alive = 0;
        Stack* outside;
        { Scratch probe; outside = &probe.stack(); }
        std::size_t start = outside->used();
        auto r = topstack::catch_from<int>([] {
            Scratch t1;
            (void)t1.make<Tracker>(1);
            Scratch t2;
            (void)t2.make<Tracker>(2);
            topstack::fail(5);
        });
        CHECK(r.failed && r.error == 5 && Tracker::alive == 0);
        Scratch after;
        CHECK(&after.stack() == outside && after.stack().used() == start);
    }

    // Each thread has its own scratch stacks.
    {
        Stack* here;
        Stack* there = nullptr;
        {
            Scratch tmp;
            here = &tmp.stack();
            std::thread t([&] { Scratch other; there = &other.stack(); (void)other.make<int>(1); });
            t.join();
        }
        CHECK(there != nullptr && there != here);
    }

#ifndef NDEBUG
    // Debug builds fill what a Scratch frees.
    {
        std::uint64_t* p;
        {
            Scratch tmp;
            p = tmp.make<std::uint64_t>(1);
        }
        std::uint64_t seen;
        std::memcpy(&seen, p, sizeof seen);
        CHECK(seen == 0xDDDDDDDDDDDDDDDDull);
    }
#endif

#if !defined(_WIN32) && !defined(NDEBUG)
    // Rule violations (debug builds): using an outer Scratch while a newer one on the
    // same stack is open, and a 4-byte link from kept data into a Scratch.
    CHECK(aborts([] {
        Scratch t1;
        Scratch t2;
        Scratch t3;
        (void)t1.make<int>(1);
    }));
    CHECK(aborts([] {
        Scratch tmp;
        Node* temp = tmp.make<Node>(1, nullptr, nullptr);
        Node* kept = make<Node>(2, nullptr, nullptr);
        kept->left = temp;
    }));
#endif

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

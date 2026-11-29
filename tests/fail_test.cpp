#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/records.hpp>

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>

#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

using topstack::GrowBuf;
using topstack::Scope;
using topstack::Stack;
using topstack::catch_from;
using topstack::fail;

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

struct ParseError { int code; int at; };
enum class IoError { Missing, Denied };

// Counts live objects, to see destructors run.
struct Tracker {
    static inline int alive = 0;
    int v;
    explicit Tracker(int x) : v(x) { alive++; }
    Tracker(Tracker&& o) noexcept : v(o.v) { alive++; }
    ~Tracker() { alive--; }
};

// A chain of calls with plain signatures; the deepest one fails when asked to.
[[gnu::noinline]] static int deep(int depth, int fail_at) {
    if (depth == fail_at) fail(ParseError{7, depth});
    if (depth == 0) return 1;
    return deep(depth - 1, fail_at) + 1;
}

[[gnu::noinline]] static int deep_ten() { return deep(10, -1); }

// Like deep, but every level has a Scope and a GrowBuf of its own, and makes things.
[[gnu::noinline]] static int deep_with_buffers(int depth, int fail_at, Stack& other) {
    Scope scope;                                   // on the plain stack
    Scope other_scope(other);                      // on another stack
    GrowBuf<int> ints;                             // its own stack from the set
    GrowBuf<Tracker> trackers;                     // elements with destructors
    for (int i = 0; i < 100; i++) (void)ints.push(i);
    (void)trackers.push(depth);
    (void)topstack::make<Tracker>(depth);          // destroyed by a rewind
    (void)other.make<Tracker>(depth);
    if (depth == fail_at) fail(ParseError{1, depth});
    if (depth == 0) return ints[99];
    return deep_with_buffers(depth - 1, fail_at, other) + 1;
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    Stack& plain = topstack::plain_stack();

    // Success returns the value; failure returns the error, from any depth.
    {
        auto ok = catch_from<ParseError>([] { return deep(10, -1); });
        CHECK(!ok.failed && ok.value == 11);
        auto bad = catch_from<ParseError>([] { return deep(10, 3); });
        CHECK(bad.failed && bad.error.code == 7 && bad.error.at == 3 && bad.value == 0);
        auto top = catch_from<ParseError>([] { return deep(10, 10); });
        CHECK(top.failed && top.error.at == 10);
    }

    // Other ways to call: a function and its arguments, a plain function, a string error.
    {
        auto r = catch_from<ParseError>(deep, 10, 4);
        CHECK(r.failed && r.error.at == 4);
        auto ok = catch_from<ParseError>(deep, 5, -1);
        CHECK(!ok.failed && ok.value == 6);
        auto plain = catch_from<ParseError>(deep_ten);
        CHECK(!plain.failed && plain.value == 11);
        auto text = catch_from<const char*>([] { fail("bad age"); return 0; });
        CHECK(text.failed && std::strcmp(text.error, "bad age") == 0);
    }

    // A void function.
    {
        int ran = 0;
        auto r = catch_from<ParseError>([&] { ran++; });
        CHECK(!r.failed && ran == 1);
        auto f = catch_from<ParseError>([&] { ran++; fail(ParseError{2, 0}); ran++; });
        CHECK(f.failed && f.error.code == 2 && ran == 2);
    }

    // On failure, everything made on the plain stack since catch_from began is freed.
    {
        std::size_t before = plain.used();
        auto r = catch_from<ParseError>([] {
            for (int i = 0; i < 1000; i++) (void)topstack::make<int>(i);
            fail(ParseError{3, 0});
            return 0;
        });
        CHECK(r.failed && plain.used() == before);
        // On success, nothing is freed: what f made stays (here until the Scope below).
        Scope scope;
        std::size_t start = plain.used();
        auto ok = catch_from<ParseError>([] { return topstack::make<int>(42); });
        CHECK(!ok.failed && *ok.value == 42 && plain.used() > start);
    }

    // Scopes and GrowBufs in the functions fail jumps over are ended: stacks given back,
    // other stacks rewound, destructors run, for every level.
    {
        auto [other, err] = Stack::create();
        int lent_before = topstack::default_set().lent();
        std::size_t plain_before = plain.used(), other_before = other->used();
        Tracker::alive = 0;
        auto r = catch_from<ParseError>([&] { return deep_with_buffers(20, 5, *other); });
        CHECK(r.failed && r.error.at == 5);
        CHECK(topstack::default_set().lent() == lent_before);
        CHECK(plain.used() == plain_before && other->used() == other_before);
        CHECK(Tracker::alive == 0);
        CHECK(topstack::detail::unwind_top == nullptr && topstack::detail::catching == 0);

        // The same with no failure: everything ends normally.
        auto ok = catch_from<ParseError>([&] { return deep_with_buffers(20, -1, *other); });
        CHECK(!ok.failed && ok.value == 99 + 20);
        CHECK(topstack::default_set().lent() == lent_before && Tracker::alive == 0);

        // Many failures in a row don't use up the set's 63 stacks.
        int failed = 0;
        for (int i = 0; i < 500; i++) {
            failed += catch_from<ParseError>([&] { return deep_with_buffers(3, 1, *other); }).failed;
        }
        CHECK(failed == 500 && topstack::default_set().lent() == lent_before);
    }

    // A GrowBuf on a stack you chose, jumped over while growing: the stack is usable after.
    {
        auto [s, err] = Stack::create();
        auto r = catch_from<ParseError>([&] {
            GrowBuf<int> buf(*s);
            for (int i = 0; i < 10000; i++) (void)buf.push(i);
            fail(ParseError{4, 0});
            return 0;
        });
        CHECK(r.failed && s->used() == 0);
        CHECK(s->make<int>(5) != nullptr);
        GrowBuf<int> again(*s);
        CHECK(again.push(1) != nullptr);
    }

    // A RecordBuf (a GrowBuf inside) is ended too.
    {
        struct Say { int32_t id; topstack::Text<uint8_t> text; };
        int lent_before = topstack::default_set().lent();
        auto r = catch_from<ParseError>([] {
            topstack::RecordBuf<Say> log;
            log.push(Say{1, "half done"});
            fail(ParseError{5, 0});
            return 0;
        });
        CHECK(r.failed && topstack::default_set().lent() == lent_before);
    }

    // A buffer the function returns, failing while it is being built.
    {
        int lent_before = topstack::default_set().lent();
        auto r = catch_from<ParseError>([] {
            GrowBuf<int> out;
            (void)out.push(1);
            fail(ParseError{6, 0});
            return out;
        });
        CHECK(r.failed && topstack::default_set().lent() == lent_before + 1);   // r.value's own
        auto ok = catch_from<ParseError>([] {
            GrowBuf<int> out;
            (void)out.push(9);
            return out;
        });
        CHECK(!ok.failed && ok.value.size() == 1 && ok.value[0] == 9);
    }

    // Buffers made inside but kept outside the jumped-over frames are left alone.
    {
        std::unique_ptr<GrowBuf<int>> kept;
        auto r = catch_from<ParseError>([&] {
            kept = std::make_unique<GrowBuf<int>>();
            (void)kept->push(77);
            fail(ParseError{8, 0});
            return 0;
        });
        CHECK(r.failed && kept && kept->size() == 1 && (*kept)[0] == 77);
        (void)kept->push(78);
        CHECK(kept->size() == 2);
    }

    // Nested catch_from: the innermost of the error's type catches; others are skipped.
    {
        auto outer = catch_from<IoError>([] {
            auto inner = catch_from<ParseError>([] { fail(ParseError{9, 0}); return 0; });
            int got = inner.failed ? inner.error.code : -1;
            auto inner2 = catch_from<ParseError>([] { fail(IoError::Denied); return 0; });
            (void)inner2;
            return got;                                   // not reached
        });
        CHECK(outer.failed && outer.error == IoError::Denied);
        CHECK(topstack::detail::catch_top == nullptr && topstack::detail::catching == 0);

        auto both = catch_from<IoError>([] {
            auto inner = catch_from<ParseError>([] { fail(ParseError{10, 0}); return 0; });
            return inner.failed ? inner.error.code : -1;
        });
        CHECK(!both.failed && both.value == 10);
    }

    // An exception passing through catch_from leaves it in order.
    {
        bool caught = false;
        try {
            (void)catch_from<ParseError>([]() -> int { throw std::runtime_error("x"); });
        } catch (const std::runtime_error&) {
            caught = true;
        }
        CHECK(caught && topstack::detail::catch_top == nullptr && topstack::detail::catching == 0);
    }

    // fail with no catch_from of its type stops the program.
    CHECK(aborts([] { fail(ParseError{1, 1}); }));
    CHECK(aborts([] { (void)catch_from<IoError>([] { fail(ParseError{1, 1}); return 0; }); }));

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

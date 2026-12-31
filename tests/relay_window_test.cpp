// Stacks that share one 16 GB relay window: far links work within each stack, links
// between stacks (even in the same window, and plain Refs too when checks are on) and links held off any stack are refused,
// and the regions of a destroyed stack are reused with clean relay tables.
#include <topstack/ref16.hpp>
#include <topstack/link8.hpp>
#include <topstack/ref.hpp>
#include <topstack/grow_buf.hpp>
#include <thread>
#include <cstdio>
#include <csignal>
#include <memory>
#include <vector>
#include <algorithm>
#include <cstdint>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>
#include <sys/mman.h>
#include <cstdlib>
#include <new>
using topstack::OptRef16;
static int failures = 0;
#define CHECK(c) do { if (c) std::printf("PASS  %s\n", #c); else { std::printf("FAIL  %s (line %d)\n", #c, __LINE__); ++failures; } } while (0)
template <class F> static bool aborts(F f) {
    std::fflush(stdout); pid_t pid = fork();
    if (pid == 0) { int d = open("/dev/null", O_WRONLY); dup2(d, 2); f(); _exit(0); }
    int st = 0; waitpid(pid, &st, 0); return WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT;
}
struct Node { int v = 0; OptRef16<Node> l = nullptr; };
struct Plain { int v = 0; topstack::OptRef<Plain> l = nullptr; };   // 4-byte links
using StackPtr = std::unique_ptr<topstack::Stack>;

static StackPtr small_stack() {
    auto [s, err] = topstack::Stack::create(std::size_t(64) << 20);   // 64 MB
    (void)err;
    return std::move(s);
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    // Many small stacks fit in one window, and each has working far links.
    {
        std::vector<StackPtr> stacks;
        for (int i = 0; i < 40; ++i) stacks.push_back(small_stack());
        bool all = true;
        for (auto& s : stacks) all = all && s != nullptr;
        CHECK(all);
        CHECK(topstack::os::block_of(stacks[0]->make<Node>(0)) == topstack::os::block_of(stacks[1]->make<Node>(0)));
        bool ok = true;
        for (int i = 0; i < 40; ++i) {
            topstack::Stack& s = *stacks[i];
            Node* a = s.make<Node>(i);
            (void)s.alloc(200 << 10, 1);                 // far apart, in another region
            Node* b = s.make<Node>(i + 1000, a);
            a->l = b;
            ok = ok && b->l.get() == a && a->l.get() == b && a->l->v == i + 1000;
        }
        CHECK(ok);
    }

    // A link from one stack to another in the same window is refused, both ways.
    CHECK(aborts([] {
        StackPtr x = small_stack(), y = small_stack();
        Node* a = x->make<Node>(1);
        Node* b = y->make<Node>(2);
        b->l = a;
    }));
    CHECK(aborts([] {
        StackPtr x = small_stack(), y = small_stack();
        Node* a = x->make<Node>(1);
        (void)y->alloc(300 << 10, 1);
        Node* b = y->make<Node>(2);
        a->l = b;
    }));
    // A link held on the heap, to a stack's object, is refused.
    CHECK(aborts([] {
        StackPtr x = small_stack();
        Node* a = x->make<Node>(1);
        auto h = std::make_unique<Node>();
        h->l = a;
    }));
    // And a link between two objects in memory that isn't TopStack's, even where that
    // memory is in the first 2 GB of a 16 GB range, where today's design would have
    // written relay tables over whatever is mapped 4 GB further on.
    {
        const std::uintptr_t at = std::uintptr_t(0x500) << 34;
        int flags = MAP_PRIVATE | MAP_ANONYMOUS;
#ifdef MAP_FIXED_NOREPLACE
        flags |= MAP_FIXED_NOREPLACE;   // Linux; elsewhere the address is only a hint
#endif
        const std::size_t bytes = std::size_t(8) << 20;
        void* m = mmap(reinterpret_cast<void*>(at), bytes, PROT_READ | PROT_WRITE, flags, -1, 0);
        if (reinterpret_cast<std::uintptr_t>(m) == at) {
            CHECK(aborts([m] {
                StackPtr keep = small_stack();   // some window exists
                char* mem = static_cast<char*>(m);
                Node* a = new (mem) Node{1};
                Node* b = new (mem + (1 << 20)) Node{2};
                a->l = b;
            }));
        } else {
            std::printf("SKIP  link in foreign memory: the OS gave another address\n");
        }
        if (m != MAP_FAILED) munmap(m, bytes);
    }
    // So is a link on a stack to a heap object.
    CHECK(aborts([] {
        StackPtr x = small_stack();
        auto h = std::make_unique<Node>();
        Node* a = x->make<Node>(1);
        a->l = h.get();
    }));
    // Plain Refs hold no relay slot, and two stacks in a window can be less than 2 GB apart,
    // so with checks on they look at whose regions both ends are in.
    if (topstack::ref_checks) {
        CHECK(aborts([] {
            StackPtr x = small_stack(), y = small_stack();
            Plain* a = x->make<Plain>(1);
            Plain* b = y->make<Plain>(2);
            b->l = a;
        }));
        CHECK(aborts([] {
            StackPtr x = small_stack(), y = small_stack();
            Plain* a = x->make<Plain>(1);
            (void)x->alloc(300 << 10, 1);
            Plain* c = x->make<Plain>(3);
            c->l = a;                                    // fine
            c->l = y->make<Plain>(2);
        }));
        // Between two buffers, the usual way to get it wrong.
        CHECK(aborts([] {
            topstack::GrowBuf<Plain> p, q;
            (void)p.push(Plain{1});
            (void)q.push(Plain{2});
            p[0].l = &q[0];
        }));
        // Regions that belonged to one stack and are two stacks' now.
        CHECK(aborts([] {
            StackPtr x = small_stack();
            Plain* a = x->make<Plain>(1);
            (void)x->alloc(40u << 20, 1);
            a->l = x->make<Plain>(2);                    // fine: one stack
            StackPtr after = small_stack();
            x.reset();
            auto [y, e1] = topstack::Stack::create(std::size_t(30) << 20);
            auto [z, e2] = topstack::Stack::create(std::size_t(30) << 20);
            Plain* c = y->make<Plain>(1);
            c->l = z->make<Plain>(2);
        }));
        // A stack to the heap and back.
        CHECK(aborts([] {
            StackPtr x = small_stack();
            auto h = std::make_unique<Plain>();
            h->l = x->make<Plain>(1);
        }));
    }
    {
        // Within one stack they work, near and far, in many stacks at once and from several threads.
        std::vector<StackPtr> stacks;
        for (int i = 0; i < 8; ++i) stacks.push_back(small_stack());
        bool ok = true;
        for (int round = 0; round < 50; ++round) {
            for (auto& s : stacks) {
                Plain* a = s->make<Plain>(round);
                (void)s->alloc(200 << 10, 1);
                Plain* b = s->make<Plain>(round + 1);
                a->l = b;
                b->l = a;
                ok = ok && a->l.get() == b && b->l->v == round;
            }
        }
        CHECK(ok);
        Plain* many = stacks[0]->make_array<Plain>(4000);
        std::vector<std::thread> ts;
        for (int t = 0; t < 4; ++t) {
            ts.emplace_back([many, t] {
                for (int i = t; i < 4000; i += 4) many[i].l = &many[3999 - i];
            });
        }
        for (auto& t : ts) t.join();
        for (int i = 0; i < 4000; ++i) ok = ok && many[i].l.get() == &many[3999 - i];
        CHECK(ok);
    }
    // A stack's regions are reused once it is gone, with its old links forgotten:
    // filling a region's 32 dense slots and more works again on the new stack.
    {
        bool ok = true;
        for (int round = 0; round < 3; ++round) {
            StackPtr s = small_stack();
            Node* target = s->make<Node>(7);
            (void)s->alloc(200 << 10, 1);
            std::vector<Node*> from;
            for (int i = 0; i < 100; ++i) {
                Node* n = s->make<Node>(i);
                n->l = target;
                from.push_back(n);
            }
            for (Node* n : from) ok = ok && n->l.get() == target && n->l->v == 7;
        }
        CHECK(ok);
    }
    // Stacks of many sizes come and go, and each still links within itself.
    {
        bool ok = true;
        std::vector<StackPtr> live;
        for (int i = 0; i < 60; ++i) {
            std::size_t size = std::size_t(1 + (i * 7) % 13) << 20 << (i % 5);
            auto [s, err] = topstack::Stack::create(size);
            (void)err;
            if (!s) { ok = false; break; }
            Node* a = s->make<Node>(i);
            (void)s->alloc(100 << 10, 1);
            Node* b = s->make<Node>(i, a);
            ok = ok && b->l.get() == a;
            live.push_back(std::move(s));
            if (i % 3 == 2) live.erase(live.begin() + (i % live.size()));
        }
        CHECK(ok);
    }

    // Many stacks of mixed sizes made and freed in a random order never overlap, and
    // once all are gone their windows are whole again: one window, one free run.
    {
        bool ok = true;
        std::vector<std::pair<StackPtr, std::uintptr_t>> live;   // stack, its first byte
        std::uint64_t x = 88172645463325252ull;
        auto rnd = [&] { x ^= x << 13; x ^= x >> 7; x ^= x << 17; return x; };
        for (int i = 0; i < 3000 && ok; ++i) {
            if (live.empty() || rnd() % 3) {
                const std::size_t size = std::size_t(64 + rnd() % 4000) << 10 << (rnd() % 6);
                auto [s, err] = topstack::Stack::create(size);
                (void)err;
                if (!s) { ok = false; break; }
                const auto b = reinterpret_cast<std::uintptr_t>(s->make<char>('x'));
                // Some grow a long way, so their records get written that far.
                if (rnd() % 4 == 0) {
                    const std::size_t more = rnd() % std::min<std::size_t>(size - 64, std::size_t(8) << 20);
                    if (more) static_cast<char*>(s->alloc(more, 1))[more - 1] = 1;
                }
                live.push_back({std::move(s), b});
            } else {
                const std::size_t k = rnd() % live.size();
                live[k] = std::move(live.back());
                live.pop_back();
            }
            if (i % 100 == 0) {
                std::vector<std::pair<std::uintptr_t, std::uintptr_t>> spans;
                for (auto& [s, b] : live) spans.push_back({b, b + s->reserved()});
                std::sort(spans.begin(), spans.end());
                for (std::size_t j = 1; j < spans.size(); ++j) ok = ok && spans[j - 1].second <= spans[j].first;
            }
        }
        CHECK(ok);
        live.clear();
        namespace d = topstack::relay::detail;
        const d::Window* w = d::windows.list;
        CHECK(w && !w->next && w->used == 0 && w->head == d::none && w->top == 0);
        // Every record and owner is cleared.
        bool clean = true;
        for (std::uint32_t r = 0; w && r < topstack::relay::regions; ++r) {
            const auto& c = topstack::relay::recs(w->base)[r];
            clean = clean && !c.count && !c.tag && !c.first && !c.n && !c.owner;
        }
        CHECK(clean);
    }

    std::printf(failures ? "%d check(s) failed\n" : "all checks passed\n", failures);
    return failures ? 1 : 0;
}

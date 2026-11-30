// Stack coloring: each stack's data starts a different number of pages into its
// block, and Ref16 relays still work at the far end of a colored stack (in relay
// regions past max_data, which only exist because of the color).
#include <topstack/ref16.hpp>

#include <cstdint>
#include <cstdio>
#include <memory>
#include <vector>

using topstack::OptRef16;
using topstack::Stack;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

struct Node { int v = 0; OptRef16<Node> l = nullptr, r = nullptr; };

// How far into its block a stack's data starts.
static std::size_t color_of(Stack& s) {
    auto m = s.mark();
    std::uintptr_t p = reinterpret_cast<std::uintptr_t>(s.alloc(1, 1));
    s.rewind(m);
    return p - topstack::os::block_of(reinterpret_cast<void*>(p));
}

int main() {
    {
        // Page-aligned, under max_color, and different from one stack to the next.
        std::vector<std::unique_ptr<Stack>> stacks;
        for (int i = 0; i < 8; i++) stacks.push_back(Stack::create().stack);
        bool aligned = true, below = true, differ = true;
        for (std::size_t i = 0; i < stacks.size(); i++) {
            std::size_t c = color_of(*stacks[i]);
            aligned &= c % 4096 == 0;
            below &= c < topstack::relay::max_color;
            if (i > 0) differ &= c != color_of(*stacks[i - 1]);
        }
        CHECK(aligned && below && differ);
    }
    {
        // Far links in the last 200 KB of a 2 GB stack whose color is at least
        // 512 KB: their relay regions lie past max_data.
        std::unique_ptr<Stack> s;
        for (int i = 0; i < 64 && !s; i++) {
            auto t = Stack::create().stack;
            if (color_of(*t) >= (std::size_t(512) << 10)) s = std::move(t);
        }
        CHECK(s != nullptr);
        if (s) {
            std::size_t skip = (std::size_t(2) << 30) - (std::size_t(200) << 10);
            CHECK(s->alloc(skip, 16) != nullptr);          // committed, never touched
            Node* target = s->make<Node>(7);
            (void)s->alloc(100 << 10, 16);                   // out of near reach
            std::uintptr_t self = reinterpret_cast<std::uintptr_t>(s->alloc(0, 16));
            std::size_t region = (self - topstack::os::block_of(reinterpret_cast<void*>(self)))
                                 >> topstack::relay::region_bits;
            CHECK(region >= (topstack::relay::max_data >> topstack::relay::region_bits));
            bool ok = true;
            for (int round = 0; round < 2; round++) {       // the second after a rewind
                auto m = s->mark();
                for (int i = 0; i < 100; i++) {             // past the 32 dense slots
                    Node* n = s->make<Node>(i);
                    n->l = target;
                    ok &= n->l.get() == target && n->l->v == 7;
                }
                s->rewind(m);
            }
            CHECK(ok);
        }
    }
    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

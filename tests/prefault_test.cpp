// Stacks with TOPSTACK_PREFAULT: memory must read back exactly as written while a
// kernel worker populates the pages ahead, through rewinds, growing buffers, stacks
// destroyed right after growing, a stack that ends at its reserve, and threads that
// exit with requests in flight. Also builds (and passes) without the macro.
#include <topstack/grow_buf.hpp>

#include <cstdint>
#include <cstdio>
#include <thread>
#include <vector>

using topstack::AllocError;
using topstack::GrowBuf;
using topstack::Stack;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

// Fills `bytes` of s with 16-byte cells holding their own index (plus `salt`), and
// checks every one afterwards.
static bool fill_and_check(Stack& s, std::size_t bytes, std::uint64_t salt) {
    std::size_t n = bytes / 16;
    std::vector<std::uint64_t*> cells;
    cells.reserve(n);
    for (std::size_t i = 0; i < n; i++) {
        auto* p = static_cast<std::uint64_t*>(s.alloc(16, 16));
        if (!p) return false;
        p[0] = i ^ salt;
        p[1] = ~i;
        cells.push_back(p);
    }
    for (std::size_t i = 0; i < n; i++)
        if (cells[i][0] != (i ^ salt) || cells[i][1] != ~i) return false;
    return true;
}

int main() {
#ifdef TOPSTACK_PREFAULT
    std::printf("TOPSTACK_PREFAULT on (prefaulting %s)\n",
                topstack::os::small_pages() ? "where pages are 4 KB" : "off: huge pages in use");
#endif
    {
        // A big fill, then the same memory again after a rewind, then past it.
        auto [s, err] = Stack::create();
        auto m = s->mark();
        CHECK(fill_and_check(*s, std::size_t(300) << 20, 0));
        s->rewind(m);
        CHECK(fill_and_check(*s, std::size_t(200) << 20, 0x5555));
        CHECK(fill_and_check(*s, std::size_t(200) << 20, 0xaaaa));
    }
    {
        // A growing buffer.
        auto [s, err] = Stack::create();
        GrowBuf<std::uint64_t> b(*s);
        bool pushed = true;
        for (std::uint64_t i = 0; i < (std::uint64_t(40) << 20); i++) pushed &= b.push(i * 3) != nullptr;
        bool same = true;
        for (std::uint64_t i = 0; i < b.size(); i++) same &= b[i] == i * 3;
        CHECK(pushed && b.size() == (std::size_t(40) << 20) && same);
    }
    {
        // Stacks destroyed just after growing, with requests likely still running.
        bool ok = true;
        for (int k = 0; k < 20; k++) {
            auto [s, err] = Stack::create();
            ok &= fill_and_check(*s, std::size_t(40) << 20, k);
        }
        CHECK(ok);
    }
    {
        // A stack that ends at its reserve: the window must stop there, and the
        // whole reserve stays usable.
        auto [s, err] = Stack::create(std::size_t(6) << 20);
        std::size_t got = 0;
        AllocError last = AllocError::Ok;
        for (;;) {
            auto r = s->try_alloc(4096, 16);
            if (!r.ptr) { last = r.error; break; }
            static_cast<char*>(r.ptr)[0] = 1;
            static_cast<char*>(r.ptr)[4095] = 2;
            got += 4096;
        }
        CHECK(got == (std::size_t(6) << 20) && last == AllocError::OutOfReserve);
    }
    {
        // Threads using their plain stacks and their own stacks, exiting with
        // requests possibly in flight.
        std::vector<std::thread> ts;
        std::vector<int> ok(4, 0);
        for (int t = 0; t < 4; t++)
            ts.emplace_back([t, &ok] {
                bool good = fill_and_check(topstack::plain_stack(), std::size_t(30) << 20, t);
                auto [s, err] = Stack::create();
                good &= fill_and_check(*s, std::size_t(30) << 20, t + 100);
                ok[t] = good;
            });
        for (auto& t : ts) t.join();
        CHECK(ok[0] && ok[1] && ok[2] && ok[3]);
    }
    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

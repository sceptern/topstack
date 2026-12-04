#include <topstack/inspect.hpp>
#include <topstack/grow_buf.hpp>

#include <cstdio>
#include <cstring>
#include <string>
#include <thread>

using topstack::GrowBuf;
using topstack::Inspector;
using topstack::Snapshot;
using topstack::Stack;
using topstack::StackInfo;
using topstack::StackSet;
using Role = topstack::StackInfo::Role;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

static bool has(const std::string& text, const char* part) {
    return text.find(part) != std::string::npos;
}

static constexpr std::size_t MB = std::size_t(1) << 20;

// Whether this OS can say which pages are in RAM (see detail::resident_bytes).
static constexpr bool knows_ram =
#if defined(__linux__) || defined(__APPLE__) || defined(__FreeBSD__)
    true;
#else
    false;
#endif

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    // Sizes print with at most three significant figures.
    {
        using topstack::detail::format_bytes;
        using topstack::detail::format_count;
        CHECK(format_bytes(0) == "0");
        CHECK(format_bytes(512) == "512 B");
        CHECK(format_bytes(1536) == "1.5 KB");
        CHECK(format_bytes(64 << 10) == "64 KB");
        CHECK(format_bytes(std::size_t(1023) << 10) == "1023 KB");
        CHECK(format_bytes(MB) == "1.0 MB");
        CHECK(format_bytes(310 * MB) == "310 MB");
        CHECK(format_bytes(std::size_t(2) << 30) == "2.0 GB");
        CHECK(format_count(0) == "0");
        CHECK(format_count(999) == "999");
        CHECK(format_count(1204) == "1,204");
        CHECK(format_count(1234567) == "1,234,567");
    }

    // find() and is_lent() look at a set without making stacks.
    {
        StackSet set;
        CHECK(set.find(0) == nullptr && set.find(1) == nullptr);
        CHECK(set.find(-1) == nullptr && set.find(StackSet::max_stacks) == nullptr);
        CHECK(set.created() == 0);
        {
            GrowBuf<int> buf(set);
            CHECK(set.find(1) != nullptr && set.is_lent(1));
            CHECK(set.find(1)->growing());
        }
        CHECK(set.find(1) != nullptr && !set.is_lent(1));
        CHECK(!set.find(1)->growing());
        CHECK(!set.is_lent(0) && !set.is_lent(-1) && !set.is_lent(StackSet::max_stacks));
    }

    // A snapshot doesn't make stacks either: an empty set stays empty.
    {
        StackSet set;
        Inspector insp(set);
        Snapshot s = insp.snapshot();
        CHECK(s.groups.size() == 1 && s.groups[0].is_set);
        CHECK(s.groups[0].made == 0 && s.groups[0].stacks.empty());
        CHECK(set.created() == 0);
        CHECK(has(to_string(s), "StackSet: 0 of 64 stacks made, 0 lent"));
    }

    // The plain stack: used, committed and in RAM.
    {
        StackSet set;
        Inspector insp(set, "parser");
        char* p = static_cast<char*>(set.plain()->alloc(3 * MB));
        std::memset(p, 1, 3 * MB);  // touch it, so it's in RAM
        Snapshot s = insp.snapshot();
        CHECK(s.groups.size() == 1 && s.groups[0].stacks.size() == 1);
        const StackInfo& st = s.groups[0].stacks[0];
        CHECK(st.index == 0 && st.role == Role::Plain && !st.growing);
        CHECK(st.used >= 3 * MB && st.committed >= st.used);
        CHECK(st.reserved == (std::size_t(2) << 30));
        CHECK(st.base == set.find(0)->base());
        CHECK(st.in_ram_known == knows_ram);
        if (knows_ram) CHECK(st.in_ram >= 3 * MB && st.in_ram <= st.committed);
        CHECK(has(to_string(s), "parser: 1 of 64 stacks made, 0 lent"));
    }

    // Memory freed by a rewind stays in RAM, and the report says so.
    {
        StackSet set;
        Inspector insp(set);
        Stack& plain = *set.plain();
        Stack::Mark m = plain.mark();
        std::memset(plain.alloc(8 * MB), 1, 8 * MB);
        plain.rewind(m);
        Snapshot s = insp.snapshot();
        const StackInfo& st = s.groups[0].stacks[0];
        CHECK(st.used == 0);
        if (knows_ram) {
            CHECK(st.in_ram >= 8 * MB);
            std::string text = to_string(s);
            CHECK(has(text, "in RAM above what's in use"));
            CHECK(has(text, "Memory freed by a rewind stays in RAM"));
        }
    }

    // A growing GrowBuf, then the free stack it leaves behind.
    {
        StackSet set;
        Inspector insp(set);
        {
            GrowBuf<int> buf(set);
            for (int i = 0; i < 1 << 20; ++i) (void)buf.push(i);  // 4 MB
            Snapshot s = insp.snapshot();
            CHECK(s.groups[0].made == 1 && s.groups[0].lent == 1);
            const StackInfo& st = s.groups[0].stacks[0];
            CHECK(st.index == 1 && st.role == Role::GrowBuf && st.growing);
            CHECK(st.used >= 4 * MB);
            std::string text = to_string(s);
            CHECK(has(text, "GrowBuf"));
            CHECK(has(text, "growing"));
        }
        Snapshot s = insp.snapshot();
        CHECK(s.groups[0].made == 1 && s.groups[0].lent == 0);
        const StackInfo& st = s.groups[0].stacks[0];
        CHECK(st.role == Role::Free && !st.growing && st.used == 0);
        if (knows_ram) {
            CHECK(st.in_ram >= 4 * MB);
            CHECK(has(to_string(s), "free, but holds"));
        }
    }

    // A stack watched on its own, with a label, and its destructors.
    {
        auto [owned, err] = Stack::create();
        CHECK(err == topstack::CreateError::Ok);
        Inspector insp(*owned, "scratch");
        (void)owned->make<std::string>("not trivially destructible");
        (void)owned->make<int>(7);
        Snapshot s = insp.snapshot();
        CHECK(s.groups.size() == 1 && !s.groups[0].is_set);
        CHECK(s.groups[0].label == "scratch");
        const StackInfo& st = s.groups[0].stacks[0];
        CHECK(st.index == -1 && st.role == Role::Plain);
        CHECK(st.destructors == 1);
        std::string text = to_string(s);
        CHECK(has(text, "stacks watched on their own"));
        CHECK(has(text, "scratch"));
    }

    // Watching something twice keeps one entry and takes the new label.
    {
        StackSet set;
        Inspector insp(set, "first");
        insp.watch(set, "second");
        Snapshot s = insp.snapshot();
        CHECK(s.groups.size() == 1 && s.groups[0].label == "second");
    }

    // The default set, on a fresh thread: there before it's made, then with its stacks.
    // Watching it by name as well doesn't list it twice.
    std::thread([] {
        Inspector insp;
        Snapshot before = insp.snapshot();
        CHECK(before.groups.size() == 1 && before.groups[0].made == 0);
        CHECK(has(to_string(before), "this thread's default StackSet: 0 of 64 stacks made"));
        GrowBuf<int> buf;
        (void)buf.push(1);
        insp.watch(topstack::default_set());
        Snapshot after = insp.snapshot();
        CHECK(after.groups.size() == 1);
        CHECK(after.groups[0].label == "this thread's default StackSet");
        CHECK(after.groups[0].made == 1 && after.groups[0].lent == 1);
    }).join();

    // Several groups: a table each, then a line with the totals. Printed so the
    // layout can be checked by eye in build/inspect_test.log.
    {
        StackSet set;
        auto [owned, err] = Stack::create();
        Inspector insp(set, "server");
        insp.watch(*owned, "scratch");
        Stack::Mark m = set.plain()->mark();
        std::memset(set.plain()->alloc(6 * MB), 1, 6 * MB);
        set.plain()->rewind(m);
        (void)set.plain()->make<std::string>("x");
        GrowBuf<double> growing(set);
        for (int i = 0; i < 300000; ++i) (void)growing.push(i);
        { GrowBuf<char> done(set); for (int i = 0; i < 3 << 20; ++i) (void)done.push('a'); }
        (void)owned->make<int>(1);
        std::string text = to_string(insp.snapshot());
        std::printf("\n%s\n", text.c_str());
        CHECK(has(text, "server: 3 of 64 stacks made, 1 lent"));
        CHECK(has(text, "all watched stacks:"));
    }

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

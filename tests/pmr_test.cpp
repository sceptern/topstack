#include <topstack/pmr.hpp>

#include <cstdint>
#include <cstdio>
#include <map>
#include <memory_resource>
#include <new>
#include <string>
#include <unordered_map>
#include <vector>

using topstack::Scope;
using topstack::Stack;
using topstack::StackResource;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

// True if p lies between two other allocations made on the stack, below and above it.
static bool between(const void* below, const void* p, const void* above) {
    return static_cast<const char*>(below) < static_cast<const char*>(p) &&
           static_cast<const char*>(p) < static_cast<const char*>(above);
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    Stack& s = topstack::plain_stack();

    // The default resource uses the thread's plain stack; is_equal is identity.
    {
        StackResource a, b;
        CHECK(&a.stack() == &s);
        CHECK(a.is_equal(a) && !a.is_equal(b));
        CHECK(!a.is_equal(*std::pmr::new_delete_resource()));
    }

    // Allocations are bumps of the stack's top, with the alignment asked for.
    {
        Scope scope;
        StackResource res;
        std::size_t before = s.used();
        void* p = res.allocate(10, 1);
        void* q = res.allocate(8, 8);
        void* r = res.allocate(100, 64);
        CHECK(s.used() > before);
        CHECK(reinterpret_cast<std::uintptr_t>(q) % 8 == 0);
        CHECK(reinterpret_cast<std::uintptr_t>(r) % 64 == 0);
        CHECK(static_cast<char*>(q) >= static_cast<char*>(p) + 10);
        CHECK(static_cast<char*>(r) >= static_cast<char*>(q) + 8);
        res.deallocate(r, 100, 64);
        res.deallocate(q, 8, 8);
        res.deallocate(p, 10, 1);
    }

    // Freeing the newest allocation gives it back; freeing an older one doesn't, until
    // it becomes the newest: frees in reverse order give everything back.
    {
        Scope scope;
        StackResource res;
        std::size_t start = s.used();
        void* a = res.allocate(64, 8);
        std::size_t after_a = s.used();
        void* b = res.allocate(64, 8);
        res.deallocate(a, 64, 8);                   // not the newest: kept
        CHECK(s.used() == after_a + 64);
        res.deallocate(b, 64, 8);                   // the newest: given back
        CHECK(s.used() == after_a);
        void* c = res.allocate(64, 8);
        CHECK(c == b);                              // the space is used again
        res.deallocate(c, 64, 8);
        res.deallocate(a, 64, 8);                   // now the newest: given back too
        CHECK(s.used() == start);
    }

    // Stack::free_top directly: only an allocation that ends at the top is freed.
    {
        Scope scope;
        void* a = s.alloc(40, 8);
        void* b = s.alloc(24, 8);
        std::size_t used = s.used();
        CHECK(!s.free_top(a, 40) && s.used() == used);
        CHECK(!s.free_top(b, 16) && s.used() == used);       // wrong size: not the top
        CHECK(s.free_top(b, 24) && s.used() == used - 24);
        CHECK(s.free_top(a, 40));
        int local = 0;
        CHECK(!s.free_top(&local, sizeof local));             // not on the stack at all
    }

    // Something allocated after it (not through the resource) keeps it alive.
    {
        Scope scope;
        StackResource res;
        void* a = res.allocate(32, 8);
        void* other = s.alloc(16, 8);
        std::size_t used = s.used();
        res.deallocate(a, 32, 8);
        CHECK(s.used() == used);
        (void)other;
    }

    // So does a destructor note added after it (make of a non-trivial type).
    {
        Scope scope;
        StackResource res;
        void* a = res.allocate(32, 8);
        std::size_t notes = s.note_count();
        std::string* str = s.make<std::string>("not trivially destructible");
        CHECK(s.note_count() == notes + 1);
        std::size_t used = s.used();
        res.deallocate(a, 32, 8);
        CHECK(s.used() == used && s.note_count() == notes + 1);
        (void)str;
    }

    // A rewind since the allocation: deallocating it later changes nothing.
    {
        Scope outer;
        StackResource res;
        void* a = nullptr;
        std::size_t before;
        {
            Scope inner;
            before = s.used();
            a = res.allocate(32, 8);
        }
        CHECK(s.used() == before);
        void* b = s.alloc(8, 8);                    // the top moves, but not to a's end
        std::size_t used = s.used();
        res.deallocate(a, 32, 8);
        CHECK(s.used() == used);
        (void)b;
    }

    // The standard containers work on it, and their memory is on the stack.
    {
        Scope scope;
        StackResource res;
        std::size_t before = s.used();
        void* below = s.alloc(1, 1);
        std::pmr::vector<int> v(&res);
        for (int i = 0; i < 1000; i++) v.push_back(i);
        long long sum = 0;
        for (int x : v) sum += x;
        CHECK(sum == 999LL * 1000 / 2);
        CHECK(v.get_allocator().resource() == &res);

        std::pmr::unordered_map<std::pmr::string, int> counts(&res);
        const char* words[] = {"the", "quick", "brown", "fox", "jumps", "over", "the", "lazy",
                               "dog", "and", "the", "end, a word long enough to need the heap"};
        for (const char* w : words) counts[std::pmr::string(w, &res)]++;
        CHECK(counts.size() == 10 && counts["the"] == 3);
        CHECK(counts.begin()->first.get_allocator().resource() == &res);

        std::pmr::map<int, std::pmr::vector<std::pmr::string>> m(&res);
        m[1].emplace_back("one");
        m[2].emplace_back("a string long enough to be allocated, not stored inline");
        CHECK(m.size() == 2 && m[2].front().size() > 40);
        CHECK(s.used() > before);
        void* above = s.alloc(1, 1);
        CHECK(between(below, v.data(), above));
        CHECK(between(below, counts.begin()->first.data(), above));
        CHECK(between(below, m[2].front().data(), above));
    }

    // Many nodes in a node-based container: one bump each, all freed by the Scope.
    {
        std::size_t before = s.used();
        {
            Scope scope;
            StackResource res;
            std::pmr::map<int, int> m(&res);
            for (int i = 0; i < 100000; i++) m[i] = i;
            CHECK(m.size() == 100000 && m[77777] == 77777);
            CHECK(s.used() > before + 100000 * 32);
        }
        CHECK(s.used() == before);
    }

    // A temporary string that dies right away is given back each time.
    {
        Scope scope;
        StackResource res;
        std::size_t before = s.used();
        for (int i = 0; i < 1000; i++) {
            std::pmr::string t("a temporary string, long enough to be on the stack", &res);
            (void)t;
        }
        CHECK(s.used() == before);
    }

    // Running out of reserve throws std::bad_alloc, as memory_resource requires.
    {
        topstack::CreateResult made = Stack::create(std::size_t(1) << 20);
        CHECK(made.stack != nullptr);
        StackResource res(*made.stack);
        CHECK(&res.stack() == made.stack.get());
        bool threw = false;
        try {
            (void)res.allocate(std::size_t(2) << 20, 8);
        } catch (const std::bad_alloc&) {
            threw = true;
        }
        CHECK(threw);
        void* ok = res.allocate(1000, 8);           // still usable afterwards
        CHECK(ok != nullptr);
    }

    // As the upstream of a monotonic_buffer_resource: its chunks come from the stack.
    {
        Scope scope;
        StackResource res;
        std::size_t before = s.used();
        std::pmr::monotonic_buffer_resource mono(&res);
        std::pmr::vector<int> v(&mono);
        v.resize(5000, 7);
        CHECK(v[4999] == 7);
        CHECK(s.used() >= before + 5000 * sizeof(int));
    }

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}

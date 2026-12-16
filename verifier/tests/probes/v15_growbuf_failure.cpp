#include <topstack/grow_buf.hpp>

#include <cassert>
#include <cerrno>
#include <cstddef>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <sys/resource.h>
#include <sys/mman.h>

namespace {
bool refuse_commit = false;
int refused_commits = 0;
}

extern "C" int __real_mprotect(void*, std::size_t, int);
extern "C" int __wrap_mprotect(void* base, std::size_t size, int protection) {
    if (refuse_commit && protection == (PROT_READ | PROT_WRITE)) {
        ++refused_commits;
        errno = ENOMEM;
        return -1;
    }
    return __real_mprotect(base, size, protection);
}

int main(int argc, char** argv) {
    if (argc > 1 && std::strcmp(argv[1], "fail-reserve") == 0) {
        // Run without ASan, whose shadow memory needs its own large reservation.
        rlimit limit{512UL << 20, 512UL << 20};
        if (setrlimit(RLIMIT_AS, &limit) != 0) return EXIT_FAILURE;
        topstack::StackSet set;
        topstack::GrowBuf<int> buffer(set);
        assert(buffer.data() == nullptr);
        assert(buffer.push(1) == nullptr);
        assert(buffer.extend(1) == nullptr);
        assert(buffer.extend(0) == nullptr);
        assert(buffer.empty());
        buffer.clear();
        buffer.truncate(0);
        assert(set.lent() == 0);
        return EXIT_SUCCESS;
    }

    if (argc > 1 && std::strcmp(argv[1], "fail-commit") == 0) {
        topstack::StackSet set(1UL << 20, 1UL << 20);
        {
            topstack::GrowBuf<int> buffer(set);
            assert(buffer.data());
            refuse_commit = true;
            assert(buffer.push(3) == nullptr);
            assert(buffer.extend(3) == nullptr);
            assert(refused_commits == 2);
            assert(buffer.empty());
            refuse_commit = false;
            assert(buffer.push(4));
            const std::size_t first_commit = set.find(1)->committed();
            assert(first_commit > 0);
            refuse_commit = true;
            assert(buffer.extend(first_commit / sizeof(int)) == nullptr);
            assert(refused_commits == 3);
            assert(buffer.size() == 1 && buffer[0] == 4);
            refuse_commit = false;
            assert(buffer.extend(first_commit / sizeof(int)));
            assert(buffer.size() == first_commit / sizeof(int) + 1);
        }
        assert(set.lent() == 0);
        return EXIT_SUCCESS;
    }

    if (argc > 1 && std::strcmp(argv[1], "fail-alignment") == 0) {
        struct alignas(1UL << 20) Aligned { unsigned char value; };
        auto result = topstack::Stack::create(8UL << 20, 4096);
        assert(result.stack);
        auto& stack = *result.stack;
        assert(stack.try_alloc(1, 1).ptr);
        const auto base = reinterpret_cast<std::uintptr_t>(stack.base());
        auto aligned_top = [&] {
            constexpr auto mask = alignof(Aligned) - 1;
            return ((base + stack.used() + mask) & ~mask) - base;
        };
        while (aligned_top() <= stack.committed()) {
            assert(stack.try_alloc(stack.committed() - stack.used() + 1, 1).ptr);
        }
        assert(aligned_top() < stack.reserved());
        const auto before = stack.used();
        refuse_commit = true;
        {
            topstack::GrowBuf<Aligned> buffer(stack);
            assert(refused_commits == 1);
            // Upstream 1982683 keeps the unaligned top as data() (topstack-v15.patch used
            // nullptr); either way the buffer is empty and every push fails cleanly.
            assert(buffer.empty() && buffer.size() == 0);
            assert(buffer.push() == nullptr);
            assert(buffer.push() == nullptr);
            buffer.clear();
            buffer.truncate(0);
        }
        assert(stack.used() == before);
        refuse_commit = false;
        assert(stack.try_alloc(1, alignof(Aligned)).ptr);
        return EXIT_SUCCESS;
    }

    if (argc > 1 && std::strcmp(argv[1], "exhaust-set") == 0) {
        topstack::StackSet set(4096, 4096);
        for (int i = 1; i < topstack::StackSet::max_stacks; ++i) assert(set.take() == i);
        assert(set.lent() == 63);
        set.give_back(4);
        assert(set.take() == 4);
        assert(set.lent() == 63);
        topstack::GrowBuf<int> extra(set); // Runtime contract deliberately aborts here.
        return EXIT_FAILURE;
    }

    topstack::StackSet set(1UL << 20, 1UL << 20);
    topstack::GrowBuf<unsigned char> buffer(set);
    const std::size_t capacity = set.find(1)->reserved();
    assert(buffer.extend(capacity - 1) != nullptr);
    assert(buffer.extend(2) == nullptr);
    assert(buffer.size() == capacity - 1);
    assert(buffer.push(7) != nullptr);
    assert(buffer.push(8) == nullptr);
    assert(buffer.extend(1) == nullptr);
    assert(buffer.extend(static_cast<std::size_t>(-1)) == nullptr);
    assert(buffer.size() == capacity);
    assert(buffer[capacity - 1] == 7);
    buffer.truncate(capacity - 1);
    assert(buffer.push(9) != nullptr);
    assert(buffer[capacity - 1] == 9);
}

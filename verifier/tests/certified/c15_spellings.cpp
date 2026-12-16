#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Ordinary spellings that mean the same as the canonical ones: braceless bodies,
// compound assignment, ++, extra parentheses, this->, `if (p)`, `p == nullptr`,
// `auto`, `const`, brace initialization, `class` with access specifiers, and a
// trailing `return;`.
namespace {
class Counter {
public:
    int hits{0};
    topstack::GrowBuf<int> seen;
    bool hit(int v) {
        if (!this->seen.push(v)) return false;
        this->hits += 1;
        return true;
    }
};
}

void spellings(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i += 1)
        if (!b.push((i * 3))) return;
    const int last = n - 1;
    auto total = 0;
    int k{0};
    while (k < n) {
        if ((k) >= 0 && k < b.size()) total += b[(k)];
        ++k;
    }
    int* p = nullptr;
    if (last >= 0 && last < b.size()) {
        int* q = &b[last];
        p = q;
    }
    if (p) *p = total;
    if (p == nullptr) total -= 1;
    Counter c;
    if (!c.hit(total)) return;
    return;
}

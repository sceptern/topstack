#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
struct Acc {
    int total = 0;
    void add(int k) { total = total + k; }
    void add(int k, int times) {
        for (int i = 0; i < times; ++i) add(k);
    }
    void add(bool flag) { if (flag) total = total + 100; }
    int get() { return total; }
};
}

// V37: overloaded methods; each call goes to the overload clang picks.
void run(int n) {
    Acc a;
    a.add(n);
    a.add(2, n);
    a.add(n > 3);
    topstack::GrowBuf<int> b;
    int g = a.get();
    if (!b.push(g)) return;
    int out = 0;
    if (b.size() > 0) out = b[0];
    std::cout << out << "\n";
}

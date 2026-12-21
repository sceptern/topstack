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
    void add(long long k) { total = total + 1; }
    void add(bool flag) { if (flag) total = total + 100; }
    int get() { return total; }
};
}

// V37: overloads that differ only in an integer width; the call with an int goes to add(int).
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

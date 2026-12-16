#include <cstdio>
#include <topstack/grow_buf.hpp>

// V21: lambdas (by reference and by copy), a closure factory, function pointers.
static int twice(int x) { return x + x; }
static int thrice(int x) { return x * 3; }
static auto make_adder(int k) { return [k](int x) -> int { return x + k; }; }

void lambdas(int n, bool fast) {
    topstack::GrowBuf<int> out;
    int total = 0;
    int step = 2;
    auto bump = [&total](int by) { total = total + by; };
    auto scaled = [step](int x) -> int { return x * step; };
    auto put = [&](int v) -> bool {
        if (v < 0) return false;
        total = total + v;
        return true;
    };
    for (int i = 0; i < n; i++) {
        bump(i);
        int s = scaled(i);
        bool ok = put(s);
        if (ok) {
            if (!out.push(s)) return;
        }
    }
    auto add5 = make_adder(5);
    int (*op)(int) = fast ? &twice : &thrice;
    int acc = 0;
    for (int i = 0; i < n; i++) {
        int r = op(i);
        acc = acc + add5(r);
        if (i == 3) op = &thrice;
    }
    int sz = static_cast<int>(out.size());
    std::printf("%d %d %d\n", total, acc, sz);
}

// A slot with a struct in it; what is shared is a number, so nothing leads there.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
struct Data { int v = 0; int w = 0; };
struct Outer { Data mid; int n = 0; };
static void f(topstack::GrowBuf<Outer>& o, int r) {
    topstack::parallel_for(o, [&](std::size_t i, Outer& slot) { slot.mid.v = r + (int)i; });
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<Outer> os;
    for (int i = 0; i < 400; i++) { if (!os.push(Outer{Data{0, 0}, 0})) return; }
    if (os.size() <= 3) return;
    f(os, 7);
    int ones = 0; int more = 0;
    int n = static_cast<int>(os.size()); for (int k = 0; k < n; k++) { int v = os[k].mid.v; if (v == 1) { ones = ones + 1; } else { more = more + 1; } }
    std::printf("%d %d\n", ones, more);
}
int main() { topstack_main(); return 0; }

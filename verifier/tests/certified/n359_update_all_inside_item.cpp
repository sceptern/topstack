// As n347, in the second round of update_all.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
struct Data { int v = 0; int w = 0; };
struct Outer { Data mid; int n = 0; };
static void f(topstack::GrowBuf<Outer>& o, Data* r) {
    if (r == nullptr) return;
    topstack::update_all(o, 400, [&](std::size_t i, topstack::Changes<int>& change) { change(i, 1); },
        [&](Outer& x, int v) { if (r != nullptr) { x.mid.v = r->v + v; } });
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<Outer> os;
    for (int i = 0; i < 400; i++) { if (!os.push(Outer{Data{0, 0}, 0})) return; }
    if (os.size() <= 3) return;
    Data* r = &os[3].mid;
    f(os, r);
    int ones = 0; int more = 0;
    int n = static_cast<int>(os.size()); for (int k = 0; k < n; k++) { int v = os[k].mid.v; if (v == 1) { ones = ones + 1; } else { more = more + 1; } }
    std::printf("%d %d\n", ones, more);
}
int main() { topstack_main(); return 0; }

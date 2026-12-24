// V76: this abort() is the struct's own, and does not stop anything.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Reader {
    int seen = 0;
    void abort() { seen = seen + 1; }
    int get(topstack::GrowBuf<int>& b, int i) {
        if (i < 0 || i >= b.size()) abort();
        return b[i];
    }
};
}
void topstack_main(int k) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    Reader r;
    int x = r.get(b, k);
    std::printf("%d\n", x);
}
int main(int argc, char**) { topstack_main(argc + 5); }

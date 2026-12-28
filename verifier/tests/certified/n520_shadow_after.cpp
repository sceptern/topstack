// V98: the outer k is changed, then the inner block tests its own
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void topstack_main(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    int k = 0;
    k = 7; if (n > 0) { int k = 0; if (k < b.size()) { n = 1; } } int x = b[k]; std::printf("%d\n", x);
    std::printf("%d\n", k);
}
int main() { topstack_main(3); return 0; }

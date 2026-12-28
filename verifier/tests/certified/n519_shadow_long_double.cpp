// V98: the inner k is ordinary C++ and past the end
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void topstack_main(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    int k = 0;
    if (n > 0) { long double k = 100; int j = (int)k; int x = b[j]; std::printf("%d\n", x); }
    std::printf("%d\n", k);
}
int main() { topstack_main(3); return 0; }

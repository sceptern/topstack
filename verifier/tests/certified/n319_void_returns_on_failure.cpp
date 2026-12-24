// V76: after  in a void function its caller goes on: b may be empty.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static void grow(topstack::GrowBuf<int>& b) {
    if (!b.push(1)) return;
    int x = b[0];
    std::printf("%d\n", x);
}
void topstack_main() {
    topstack::GrowBuf<int> b;
    grow(b);
    int y = b[0];
    std::printf("%d\n", y);
}
int main() { topstack_main(); }

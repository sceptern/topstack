// V76: nothing is known of what ordinary code sets.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
void topstack_main() {
    topstack::GrowBuf<int> b;
    bool some = false;
    some = std::rand() % 2 == 0;
    if (some) { if (!b.push(1)) return; }
    some = std::rand() % 2 == 0;
    int x = 0;
    if (some) { x = b[0]; }
    std::printf("%d\n", x);
}
int main() { topstack_main(); }

// V76: a test that stops the program is as good as a return.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static int get(topstack::GrowBuf<int>& b, int i) {

    if (i < 0 || i >= b.size()) std::abort();
    return b[i];
}
void topstack_main(int k) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    int x = get(b, k);
    std::printf("%d\n", x);
}
int main(int argc, char**) { topstack_main(argc + 5); }

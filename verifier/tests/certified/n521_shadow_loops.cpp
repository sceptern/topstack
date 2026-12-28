// V98: the inner loop counter is not the outer one
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void topstack_main(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    int k = 0;
    for (int i = 0; i < 5; i++) { for (int i = 0; i < b.size(); i++) { k = k + 1; } int x = b[i]; k = k + x; }
    std::printf("%d\n", k);
}
int main() { topstack_main(3); return 0; }

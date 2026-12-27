// V96: the whole file is followed; one line is open. `half` needs its caller: it divides by what it is given.
// proved: half fill topstack_main
// open: pick
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
static int half(int a, int b) { return a / b; }
static void fill(topstack::GrowBuf<int>& b, int n) { for (int i = 0; i < n; i++) { if (!b.push(i)) std::abort(); } }
static int pick(topstack::GrowBuf<int>& b, int k) { return b[k]; }
void topstack_main(int k) {
    topstack::GrowBuf<int> b;
    fill(b, 10);
    int h = half(k, 2);
    int x = pick(b, k);
    std::printf("%d %d\n", h, x);
}
int main() { topstack_main(3); return 0; }

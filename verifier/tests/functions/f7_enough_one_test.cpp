// V98: one test where the value comes in, or before the line, is enough; more are taken out again.
// proved: first topstack_main
// open: at
// enough: 7:k>=0&&k<b.size()
#include <cstdio>
#include <topstack/grow_buf.hpp>
static int at(topstack::GrowBuf<int>& b, int k) { return b[k]; }
static int first(topstack::GrowBuf<int>& b) { if (b.size() == 0) return 0; return b[0]; }
void topstack_main(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(4)) return;
    int x = at(b, n); int y = first(b);
    std::printf("%d %d\n", x, y);
}
int main() { int n = 0; if (std::scanf("%d", &n) == 1) topstack_main(n); return 0; }

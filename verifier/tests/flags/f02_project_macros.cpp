// V106: macros of the project on the command line, which only its header uses.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include "f02_lib.hpp"
void topstack_main(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); }
}
int main() { topstack_main(3); return 0; }

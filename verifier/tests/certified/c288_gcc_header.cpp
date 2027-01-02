// V106: <emmintrin.h> of gcc is written in gcc's builtins; the parser reads clang's own in its place, as clang++ does.
#include <emmintrin.h>
#include <cstdio>
#include <topstack/grow_buf.hpp>
void topstack_main(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); }
}
int main() { topstack_main(3); return 0; }

// V105: a reserved name that the header does write, here in a comparison of its own
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include "n566_reserved.hpp"
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(n)) return; if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); } }
int main() { topstack_main(3); return 0; }

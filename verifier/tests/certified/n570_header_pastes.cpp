// V106: a reserved name pasted together: `_ ## _mine` is __mine
#include <cstdio>
#include "n570_lib.hpp"
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(n)) return; if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); } }
int main() { topstack_main(3); return 0; }

// V106: a macro that changes what TopStack's own header says
#include <cstdio>
#include "n569_lib.hpp"
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(n)) return; if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); } }
int main() { topstack_main(3); return 0; }

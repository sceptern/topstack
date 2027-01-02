// V106: the file calls a compiler builtin through a macro of its header
#include <cstdio>
#include "n573_lib.hpp"
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(n)) return; if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); } }
int main() { if (N573_CALL(popcount)(7) == 3) topstack_main(3); return 0; }

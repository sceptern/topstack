// V106: a header joins names with `##`; none of them is reserved
#include <cstdio>
#include "c289_lib.hpp"
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(n)) return; if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); } }
int main() { topstack_main(get_size() + 2); return 0; }

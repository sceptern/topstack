// V105: a header with a range for and a text comparison: the compiler's own `__begin1` and `__unspec` are not names of the project
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include "c285_ranges.hpp"
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(n)) return; if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); } }
int main() { topstack_main(3); return 0; }

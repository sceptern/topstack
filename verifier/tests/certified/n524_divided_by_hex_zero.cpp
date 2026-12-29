// V100: a literal can be 0 too
#include <cstdio>
#include <iostream>
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(4)) return; int a = 7; std::printf("%f %d\n", a / 2.0, a / (0x0)); }
int main() { int n = 0; if (std::scanf("%d", &n) == 1) topstack_main(n); return 0; }

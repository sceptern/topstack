// V100: the division comes from a macro
#include <cstdio>
#include <iostream>
#include <topstack/grow_buf.hpp>
#define HALF(x) ((x) / (n))
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(4)) return; int a = 7; std::printf("%d\n", HALF(a)); }
int main() { int n = 0; if (std::scanf("%d", &n) == 1) topstack_main(n); return 0; }

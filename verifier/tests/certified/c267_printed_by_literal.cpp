// V100: printed divisions by literals
#include <cstdio>
#include <iostream>
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(4)) return; int a = 7; std::printf("%d\n", a % 10 + a / 3); }
int main() { int n = 0; if (std::scanf("%d", &n) == 1) topstack_main(n); return 0; }

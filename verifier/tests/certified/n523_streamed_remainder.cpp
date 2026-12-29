// V100: the same with cout and %
#include <cstdio>
#include <iostream>
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(4)) return; int a = 7; std::cout << a % n << "\n"; }
int main() { int n = 0; if (std::scanf("%d", &n) == 1) topstack_main(n); return 0; }

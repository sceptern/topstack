// V100: in a statement on a type the checker has no form for
#include <cstdio>
#include <iostream>
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(4)) return; int a = 7; long double t = 1; t = t + a / n; std::cout << t << "\n"; }
int main() { int n = 0; if (std::scanf("%d", &n) == 1) topstack_main(n); return 0; }

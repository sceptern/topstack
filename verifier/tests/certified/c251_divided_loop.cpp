// V98: i <= n / i, with any n above 0
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void root(int n) {
    topstack::GrowBuf<int> a; if (!a.push(n)) return;
    if (n < 1) return;
    int i = 2; int c = 0;
    while (i <= n / i) { if (n % i == 0) { c++; } i++; }
    std::cout << c;
}
int main() { root(9); return 0; }

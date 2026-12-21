#include <iostream>
#include <topstack/stack.hpp>

// V38: re-pointing at a local declared after the pointer is refused.
void run(int n) {
    topstack::Scope s;
    int a = 1;
    int* p = &a;
    int b = 2;
    if (n > 3) p = &b;
    *p = *p + 1;
    int t = a + b;
    std::cout << t << "\n";
}

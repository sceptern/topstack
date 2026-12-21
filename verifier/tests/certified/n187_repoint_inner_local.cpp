#include <iostream>
#include <topstack/stack.hpp>

// V38: re-pointing at a local of an inner block is refused.
void run(int n) {
    topstack::Scope s;
    int a = 1;
    int* p = &a;
    if (n > 3) {
        int b = 2;
        p = &b;
    }
    *p = *p + 1;
    int t = a;
    std::cout << t << "\n";
}

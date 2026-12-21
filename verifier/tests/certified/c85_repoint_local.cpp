#include <iostream>
#include <topstack/stack.hpp>

// V38: a pointer to a local can be re-pointed at another local declared before it.
static int pick(int n) {
    int a = 1;
    int b = 2;
    int c = 3;
    int* p = &a;
    if (n > 3) p = &b;
    *p = *p + 10;
    if (n > 7) p = &c;
    *p = *p * 2;
    int t = *p;
    return a * 100 + b * 10 + c + t * 1000;
}

void run(int n) {
    topstack::Scope s;
    int r = pick(n);
    std::cout << r << "\n";
}

#include <iostream>
#include <topstack/stack.hpp>

static int get(int* q) { return *q; }

// V38: a re-pointed pointer can't be passed on.
void run(int n) {
    topstack::Scope s;
    int a = 1;
    int b = 2;
    int* p = &a;
    if (n > 3) p = &b;
    int t = get(p);
    std::cout << t << "\n";
}

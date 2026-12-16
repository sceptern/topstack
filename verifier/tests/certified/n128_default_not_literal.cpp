#include <topstack/grow_buf.hpp>
#include <iostream>
// A default argument must be a literal: this one names a variable.
static int base = 4;
static int add(int x, int y = base) { return x + y; }
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(add(n))) return;
    int s = static_cast<int>(b.size());
    std::cout << s << "\n";
}

#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V35: refused: half(double) is ordinary code, so a call of half in certified code could
// mean a function the verifier never checked.
static int half(int x) { return x / 2; }
double half(double x) { return x / 2; }

void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(half(n))) return;
    int k = n;
    std::cout << k << "\n";
}

int main() { std::cout << half(3.0) << "\n"; run(4); }

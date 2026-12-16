#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void ok(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
}
int main() {
    asm volatile("" ::: "memory");
    ok(1);
    return 0;
}

#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void fill(int n) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        if (!b.push(k)) return;
    }
    if (n > 2) {
        b.truncate(2);
    }
}
int twice(int a) { return a + a; }
int main() {
    fill(10);
    return 0;
}

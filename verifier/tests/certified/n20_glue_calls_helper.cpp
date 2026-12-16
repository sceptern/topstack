#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
static bool positive(int& v) {
    if (v < 0) {
        v = 0;
    }
    return true;
}
void ok(int n) {
    topstack::GrowBuf<int> b;
    int m = n;
    if (!positive(m)) return;
    if (!b.push(m)) return;
}
int main() {
    int x = 1;
    positive(x);
    return 0;
}

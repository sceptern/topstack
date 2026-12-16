#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
// Functions that call each other pass their buffers on in the same order: here `even`
// hands `odd` its buffers swapped.
bool odd(topstack::GrowBuf<int>& a, topstack::GrowBuf<int>& b, int n);
bool even(topstack::GrowBuf<int>& a, topstack::GrowBuf<int>& b, int n) {
    if (n <= 0) return true;
    if (!a.push(n)) return false;
    if (!odd(b, a, n - 1)) return false;
    return true;
}
bool odd(topstack::GrowBuf<int>& a, topstack::GrowBuf<int>& b, int n) {
    if (n <= 0) return true;
    if (!even(a, b, n - 1)) return false;
    return true;
}
void run(int n) {
    topstack::GrowBuf<int> x;
    topstack::GrowBuf<int> y;
    if (!even(x, y, n % 20)) return;
}

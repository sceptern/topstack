#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// The recursive call passes a different buffer than the one it was given.
bool copy_down(topstack::GrowBuf<int>& a, topstack::GrowBuf<int>& b, int n) {
    if (n > 0) {
        if (!a.push(n)) return false;
        if (!copy_down(b, a, n - 1)) return false;
    }
    return true;
}
void run(int n) {
    topstack::GrowBuf<int> x;
    topstack::GrowBuf<int> y;
    if (!copy_down(x, y, n % 10)) return;
}

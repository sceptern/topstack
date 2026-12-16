#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A recursive function that holds a pointer into its buffer across its own call.
void bump(topstack::GrowBuf<int>& b, int n) {
    if (n > 0 && n < b.size()) {
        int* p = &b[n];
        bump(b, n - 1);
        *p = *p + 1;
    }
}
void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 10; i++) {
        if (!b.push(i)) return;
    }
    bump(b, n % 10);
}

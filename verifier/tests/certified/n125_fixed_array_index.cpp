// V24: the guard admits n == 8, one past the end of a[8]. Goose rejects the access.
#include <topstack/grow_buf.hpp>

void off_by_one(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int a[8] = {};
    if (n >= 0 && n <= 8) {
        a[n] = 1;
    }
}

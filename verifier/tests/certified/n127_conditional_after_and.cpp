#include <topstack/grow_buf.hpp>
#include <iostream>
// A conditional on the right of && would run only sometimes: not rewritten, so rejected.
void run(int n, int i) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        if (!b.push(k)) return;
    }
    bool ok = n > 0 && (i < b.size() ? b[i] : 0) > 2;
    std::cout << ok << "\n";
}

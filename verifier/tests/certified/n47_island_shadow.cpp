#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// An ordinary declaration shadows a TopStack-side variable; the following statement
// means the ordinary one, so it is not the statement that was checked.
void shadow(int n) {
    topstack::GrowBuf<int> b;
    int total = 0;
    for (int i = 0; i < n; i++) {
        long double total = 5;
        total = total + 1;
        if (!b.push(i)) return;
    }
}

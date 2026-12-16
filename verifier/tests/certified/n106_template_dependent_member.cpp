#include <topstack/grow_buf.hpp>

// A template calling a member of a buffer of its type parameter (V24: parsed, as in struct
// templates). Rejected for another reason: a void function cannot push (it could not
// report a failed allocation).
template <class T> static void fill(topstack::GrowBuf<T>& b, T v) {
    if (!b.push(v)) return;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    fill(b, n);
}

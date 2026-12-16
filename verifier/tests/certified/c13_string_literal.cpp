#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A string literal as a local constant char array: indexed under a bounds check and
// measured with sizeof (which counts the terminating zero).
void greet(int times) {
    const char hello[] = "hello, world";
    topstack::GrowBuf<char> out;
    int n = sizeof(hello);
    for (int t = 0; t < times; ++t) {
        for (int i = 0; i < n; ++i) {
            if (i < sizeof(hello)) {
                char c = hello[i];
                if (c != 'o') {
                    if (!out.push(c)) return;
                }
            }
        }
    }
    int k = times - 1;
    if (k < sizeof(hello)) {
        char last = hello[k];
    }
}

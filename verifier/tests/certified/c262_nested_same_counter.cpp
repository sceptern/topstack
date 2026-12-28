// V98: refused before; two variables of one name are told apart now (everyday.py)
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// The same loop counter in nested loops: the inner one would shadow the outer one.
void nested_same(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) {
        for (int i = 0; i < n; ++i) {
            if (!b.push(i)) return;
        }
    }
}

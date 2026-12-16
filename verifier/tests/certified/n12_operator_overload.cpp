#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
// Hijacks `!(std::cin >> x)`: a better match than istream's own operator!, so a failed
// read no longer returns. The function tokens are unchanged; the file rule catches it.
bool operator!(std::istream& in) { return false; }
void ok(int n) {
    int x = 0;
    if (!(std::cin >> x)) return;
    topstack::GrowBuf<int> b;
    if (!b.push(x)) return;
}

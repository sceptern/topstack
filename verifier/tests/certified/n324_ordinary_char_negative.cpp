// V76: a char that ordinary code sets may be negative (Goose sees a u8, so it may not be the one to decide).
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void topstack_main() {
    topstack::GrowBuf<int> t;
    int i = 0;
    while (i < 256) { if (!t.push(i)) return; i = i + 1; }
    char c = 'a';
    c = static_cast<char>(std::cin.get());
    int k = c;
    int x = 0;
    if (k < 256) { x = t[k]; }
    std::cout << x << "\n";
}
int main() { topstack_main(); }

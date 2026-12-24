#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// V76 (was n46): ordinary code may set a char where the direct proof decides (Goose sees a u8).
void upper(int n) {
    topstack::GrowBuf<char> t;
    char c = 'a';
    c = std::cin.get();
    if (!t.push(c)) return;
}

#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Ordinary code may assign TopStack-side ints only, not chars (Goose sees u8).
void upper(int n) {
    topstack::GrowBuf<char> t;
    char c = 'a';
    c = std::cin.get();
    if (!t.push(c)) return;
}

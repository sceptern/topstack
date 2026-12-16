#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// sizeof is unsigned: `sizeof(s) > i` would compare a negative i as a huge number.
void lit_compare(int i) {
    const char s[] = "abc";
    topstack::GrowBuf<char> out;
    if (sizeof(s) > i) {
        if (!out.push(s[0])) return;
    }
}
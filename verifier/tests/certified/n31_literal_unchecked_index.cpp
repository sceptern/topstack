#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Indexing a string literal without a bounds check.
void lit_index(int i) {
    const char s[] = "abc";
    topstack::GrowBuf<char> out;
    char c = s[i];
    if (!out.push(c)) return;
}
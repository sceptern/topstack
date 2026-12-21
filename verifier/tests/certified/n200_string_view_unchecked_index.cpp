#include <string_view>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Index from a caller's number with no check: the caller may pass anything.
static int at(std::string_view s, int i) {
    char c = s[i];
    return c;
}

void run(int k) {
    std::string_view word = "abc";
    topstack::GrowBuf<int> out;
    int x = at(word, k);
    if (!out.push(x)) return;
}

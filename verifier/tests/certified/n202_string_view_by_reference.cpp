#include <string_view>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A view taken by reference.
static int len(const std::string_view& s) { return static_cast<int>(s.size()); }

void run(int k) {
    std::string_view word = "abc";
    topstack::GrowBuf<int> out;
    int n = len(word);
    if (!out.push(n + k)) return;
}

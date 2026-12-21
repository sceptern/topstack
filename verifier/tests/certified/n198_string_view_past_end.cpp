#include <string_view>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Reads one past the end of the view.
void run(int k) {
    std::string_view word = "abc";
    topstack::GrowBuf<int> out;
    char c = word[3];
    if (!out.push(c + k)) return;
}

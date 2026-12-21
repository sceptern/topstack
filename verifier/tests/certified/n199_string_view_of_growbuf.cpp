#include <string_view>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A view of a GrowBuf's memory: a later push could move the buffer and leave the view dangling.
void run(int k) {
    topstack::GrowBuf<char> buf;
    if (!buf.push('a')) return;
    std::string_view v(buf.data(), 1);
    if (!buf.push('b')) return;
    char c = v[0];
}

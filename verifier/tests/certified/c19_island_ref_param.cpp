#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <cstdlib>
#include <string>

// An island in a bool helper assigns an int the caller passed by reference: the model
// treats that as an arbitrary value for the caller's variable, which is what happens.
static bool parse_count(int& out, int fallback) {
    std::string text = "12";
    out = std::atoi(text.c_str());
    if (out < 0 || out > 100) {
        out = fallback;
    }
    return true;
}

void use_count(int fallback) {
    int n = 0;
    if (!parse_count(n, fallback)) return;
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i++) {
        if (!b.push(i)) return;
    }
}

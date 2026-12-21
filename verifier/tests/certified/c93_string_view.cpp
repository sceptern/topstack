#include <string_view>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Counting one character in a string_view of a literal, passed to a helper by name and as a literal.
static int count(std::string_view s, char c) {
    int n = 0;
    int len = static_cast<int>(s.size());
    for (int i = 0; i < len; ++i) {
        if (i < s.size()) {
            if (s[i] == c) n = n + 1;
        }
    }
    return n;
}

void run(int k) {
    std::string_view text = "banana";
    topstack::GrowBuf<int> out;
    int a = count(text, 'a');
    int b = count("hello", 'l');
    if (!out.push(a + b + k)) return;
    int m = static_cast<int>(text.size());
    int c = count(text, 'n');
    if (!out.push(c + m)) return;
}

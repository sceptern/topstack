#include <string_view>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A loop over a view, with its index tested against s.size().
// Recursion passes the same view down, and a lambda captures a view by copy.
static int vowels(std::string_view s) {
    int n = 0;
    int len = static_cast<int>(s.size());
    for (int i = 0; i < len; ++i) {
        if (i < s.size()) {
            char ch = s[i];
            if (ch == 'a' || ch == 'e' || ch == 'i' || ch == 'o' || ch == 'u') n = n + 1;
        }
    }
    return n;
}

static int count_from(std::string_view s, int at, char c) {
    if (at < 0) return 0;
    if (at >= s.size()) return 0;
    int here = 0;
    if (s[at] == c) here = 1;
    int rest = count_from(s, at + 1, c);
    return here + rest;
}

void run(int k) {
    std::string_view word = "education";
    topstack::GrowBuf<int> out;
    int v = vowels(word);
    int r = count_from(word, 0, 'a');
    auto first = [word]() -> int { return word.size() > 0 ? 1 : 0; };
    int f = first();
    if (!out.push(v + r + f + k)) return;
}

#include <string_view>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A lambda that keeps a reference to a view.
void run(int k) {
    std::string_view word = "abc";
    topstack::GrowBuf<int> out;
    auto f = [&word]() -> int { return static_cast<int>(word.size()); };
    int n = f();
    if (!out.push(n + k)) return;
}

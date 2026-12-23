// V69 (topstack::Str): A counting loop up to the size.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    for (int k = 0; k < static_cast<int>(s.size()); k++) { char c = s[k]; std::putchar(c); }
}
int main() { top(1); }

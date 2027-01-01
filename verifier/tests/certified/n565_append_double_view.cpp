// V104: an index that was safe before the text grew is not trusted after it is made short again
#include <cstdlib>
#include <cstdio>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void topstack_main() {
    topstack::Scope scope;
    topstack::Str s;
    s.append_double(0.5, 1);
    char c = s[7];
    std::printf("%d\n", c == '0' ? 1 : 0);
}
int main() { topstack_main(); return 0; }

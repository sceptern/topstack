// V76:  in a lambda only ends the lambda.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
void topstack_main() {
    topstack::GrowBuf<int> b;
    auto add = [&](int x) { if (!b.push(x)) return; };
    add(3);
    int y = b[0];
    std::printf("%d\n", y);
}
int main() { topstack_main(); }

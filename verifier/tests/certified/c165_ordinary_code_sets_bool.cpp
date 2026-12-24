// V76: ordinary C++ code may set a bool, a char or a short, in any function.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static bool listed(int n) {
    bool found = false;
    char first = 'a';
    short count = 0;
    std::puts("looking");
    found = std::strchr("2357", '0' + n % 10) != nullptr;
    first = "xyz"[n % 3];
    count = static_cast<short>(std::strlen("abc"));
    if (first == 'q') { return false; }
    if (count > 100) { return false; }
    return found;
}
void topstack_main() {
    topstack::GrowBuf<int> b;
    int i = 0;
    while (i < 10) { bool f = listed(i); if (f) { if (!b.push(i)) return; } i = i + 1; }
    for (int x : b) { std::printf("%d ", x); }
}
int main() { topstack_main(); }

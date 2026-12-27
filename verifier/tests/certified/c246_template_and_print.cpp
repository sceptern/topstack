// V95: a function template of the file's own, beside prints of texts and numbers
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
template <typename U> static U twice(U x) { return x + x; }
static void show(topstack::GrowBuf<int>& v) {
    int m = static_cast<int>(v.size());
    for (int i = 0; i < m; i++) { int x = v[i]; std::cout << x; std::cout << ", "; std::cout << 'c'; }
}
void root(int n) {
    topstack::GrowBuf<int> v;
    if (!v.push(twice<int>(n))) return;
    std::cout << "a text\n";
    show(v);
}
int main() { root(2); return 0; }

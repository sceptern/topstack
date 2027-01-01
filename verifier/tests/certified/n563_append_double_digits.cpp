// V104: the number of digits is read past the end
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/str.hpp>
static void show(topstack::GrowBuf<int>& v, int k) {
    topstack::Str s;
    s.append_double(1.5, v[k]);
    s.write(stdout);
}
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<int> v;
    if (!v.push(3)) std::abort();
    show(v, 5);
}
int main() { topstack_main(); return 0; }

// V104: the number that is added is read past the end
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/str.hpp>
static void show(topstack::GrowBuf<double>& v, int k) {
    topstack::Str s;
    s.append_double(v[k], 2);
    s.write(stdout);
}
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<double> v;
    if (!v.push(3.5)) std::abort();
    show(v, 5);
}
int main() { topstack_main(); return 0; }

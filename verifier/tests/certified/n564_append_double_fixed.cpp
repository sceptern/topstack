// V104: a division by zero decides how it is printed
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/str.hpp>
static void show(topstack::GrowBuf<double>& v, int k) {
    topstack::Str s;
    s.append_double(1.5, 2, 10 / k == 2);
    s.write(stdout);
}
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<double> v;
    if (!v.push(3.5)) std::abort();
    show(v, 0);
}
int main() { topstack_main(); return 0; }

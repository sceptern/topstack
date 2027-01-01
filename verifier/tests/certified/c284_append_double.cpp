// V104: numbers with a point put into a text
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/str.hpp>
static topstack::Str price(topstack::GrowBuf<double>& v, int i) {
    topstack::Str s = "at ";
    if (i >= 0 && i < static_cast<int>(v.size())) { s.append_double(v[i], 2); }
    return s;
}
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<double> v;
    if (!v.push(2.5)) std::abort();
    if (!v.push(1.0 / 3.0)) std::abort();
    topstack::Str a = price(v, 1); a.write(stdout);
    topstack::Str b; b.append_double(0.5); b += " "; int digits = 3; b.append_double(-10000000000.0, digits, false); b.write(stdout);
    int n = static_cast<int>(b.size()); std::printf("%d\n", n);
}
int main() { topstack_main(); return 0; }

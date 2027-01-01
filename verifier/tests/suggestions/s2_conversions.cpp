// V105: a double that becomes an integer: the value in a variable, and the conversion where it is known to fit
#include <iostream>
#include <cstdlib>
#include <cmath>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static int at(double d, topstack::GrowBuf<int>& b) { int k = static_cast<int>(d * 2.5); if (k >= 0 && k < b.size()) return b[k]; return -1; }
static unsigned long root(double d) { if (static_cast<unsigned long>(std::sqrt(d) - 1) > 5) return 1; return static_cast<unsigned long>(d); }
static long halves(int n) { long s = 0; for (int i = 0; i < n; i++) s = s + static_cast<long>(i * 0.5); return s; }
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<int> b;
    if (!b.push(1)) std::abort();
    std::cout << at(0.1, b) << root(7.5) << halves(4) << "\n";
}
int main() { topstack_main(); return 0; }

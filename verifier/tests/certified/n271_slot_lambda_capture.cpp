// V68: a lambda does not capture a SlotArray.
#include <topstack/slot_array.hpp>
#include <topstack/grow_buf.hpp>
#include <cstdio>
void run(int n) {
    topstack::SlotArray<int> s;
    if (!s.resize(4))
        return;
    auto f = [&](int i) { return s.get(i); };
    const int k = f(n);
    if (k > 3)
        return;
}
int main() { run(0); }

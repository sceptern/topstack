// V68: marks() hands out a raw pointer.
#include <topstack/slot_array.hpp>
#include <topstack/grow_buf.hpp>
#include <cstdio>
void run(int n) {
    topstack::SlotArray<int> s;
    if (!s.resize(4))
        return;
    s.emplace(1, n);
    const unsigned char *m = s.marks();
    if (m[1] == 0)
        return;
}
int main() { run(0); }

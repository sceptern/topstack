// V68: a value read from a SlotArray is no proven index of another buffer.
#include <topstack/slot_array.hpp>
#include <topstack/grow_buf.hpp>
#include <cstdio>
void run(int n) {
    topstack::SlotArray<int> s;
    topstack::GrowBuf<int> b;
    if (!s.resize(4))
        return;
    if (!b.push(n))
        return;
    s.emplace(1, n);
    const int k = s.get(1);
    b[k] = 3;
}
int main() { run(0); }

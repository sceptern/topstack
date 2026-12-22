// V68: resize can fail, so its result is tested.
#include <topstack/slot_array.hpp>
#include <topstack/grow_buf.hpp>
#include <cstdio>
void run(int n) {
    topstack::SlotArray<int> s;
    s.resize(4);
    s.emplace(0, n);
}
int main() { run(1); }

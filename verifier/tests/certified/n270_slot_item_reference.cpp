// V68: a reference to an item is not in the subset.
#include <topstack/slot_array.hpp>
#include <topstack/grow_buf.hpp>
#include <cstdio>
void run(int n) {
    topstack::SlotArray<int> s;
    if (!s.resize(4))
        return;
    s.emplace(1, n);
    int &r = s.get(1);
    r = 5;
}
int main() { run(0); }

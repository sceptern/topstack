// V68: for_each takes a lambda the verifier does not read.
#include <topstack/slot_array.hpp>
#include <topstack/grow_buf.hpp>
#include <cstdio>
void run(int n) {
    topstack::SlotArray<int> s;
    if (!s.resize(4))
        return;
    s.emplace(1, n);
    int t = 0;
    s.for_each([&](std::size_t, int &v) { t = t + v; });
}
int main() { run(1); }

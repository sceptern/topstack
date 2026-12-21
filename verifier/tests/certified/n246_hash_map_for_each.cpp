// V65: iterating a HashMap is outside the subset (its order is the table's, which the
// checked model does not have)
#include <topstack/hash_map.hpp>
void run(int n) {
    topstack::HashMap<int, int> m;
    if (!m.put(n, 2)) return;
    int s = 0;
    m.for_each([&](int k, int& v) { s = s + k + v; });
}
int main() { run(1); }

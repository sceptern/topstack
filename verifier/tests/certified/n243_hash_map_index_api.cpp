// V65: the index API (find, value) is outside the subset: an index can name another entry
// after the map changes
#include <topstack/hash_map.hpp>
void run(int n) {
    topstack::HashMap<int, int> m;
    if (!m.put(n, 2)) return;
    int i = m.find(n);
    int x = 0;
    if (m.found(i)) { x = m.value(i); }
}
int main() { run(1); }

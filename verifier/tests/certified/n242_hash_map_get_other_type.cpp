// V65: get_or's result goes into a variable of the map's value type (long long here is not int)
#include <topstack/hash_map.hpp>
void run(int n) {
    topstack::HashMap<int, int> m;
    if (!m.put(n, 2)) return;
    long long x = m.get_or(n, 0);
}
int main() { run(1); }

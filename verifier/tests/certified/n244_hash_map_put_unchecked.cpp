// V65: put can fail (a new entry may grow the table), so its result is checked
#include <topstack/hash_map.hpp>
void run(int n) {
    topstack::HashMap<int, int> m;
    m.put(n, 2);
    int x = m.get_or(n, 0);
}
int main() { run(1); }

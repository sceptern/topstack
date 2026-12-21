// V65: a HashMap's keys and values are scalars (a struct key is outside the subset)
#include <topstack/hash_map.hpp>
#include <cstdint>
struct Key { std::int32_t a = 0; std::int32_t b = 0; bool operator==(const Key&) const = default; };
void run(int n) {
    topstack::HashMap<Key, int> m;
    if (!m.put(Key{n, 1}, 2)) return;
    int x = m.get_or(Key{n, 1}, 0);
}
int main() { run(1); }

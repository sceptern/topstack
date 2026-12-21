// V65: a string_view key is outside the subset (the map would hold views whose characters
// must outlive it)
#include <topstack/hash_map.hpp>
#include <string_view>
void run(int n) {
    topstack::HashMap<std::string_view, int> m;
    if (!m.put("a", n)) return;
    int x = m.get_or("a", 0);
}
int main() { run(1); }

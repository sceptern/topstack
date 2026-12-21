// V65: a topstack::HashMap of scalars (put, get_or, contains, remove, size, clear),
// local and passed by reference: checked as a GrowBuf of key-value pairs
#include <topstack/hash_map.hpp>
#include <cstdio>
namespace {
bool count_into(topstack::HashMap<int, int>& counts, int key) {
    int c = counts.get_or(key, 0);
    if (!counts.put(key, c + 1)) return false;
    return true;
}
}  // namespace
void tally(int n) {
    topstack::HashMap<int, int> counts;
    for (int i = 0; i < n; ++i) {
        if (!count_into(counts, i % 7)) return;
    }
    bool has3 = counts.contains(3);
    counts.remove(3);
    bool still = counts.contains(3);
    int c5 = counts.get_or(5, -1);
    int c3 = counts.get_or(3, -1);
    int k = static_cast<int>(counts.size());
    std::printf("has3=%d still=%d c5=%d c3=%d size=%d\n", has3 ? 1 : 0, still ? 1 : 0, c5, c3, k);
    counts.clear();
    int after = static_cast<int>(counts.size());
    std::printf("after=%d\n", after);
}
void squares(int n) {
    topstack::HashMap<unsigned, long long> sq;
    for (int i = 0; i < n; ++i) {
        unsigned u = static_cast<unsigned>(i);
        if (!sq.put(u, static_cast<long long>(i) * i)) return;
    }
    long long s = sq.get_or(4u, 0);
    std::printf("%lld\n", s);
}
void mapdemo(int n) {
    topstack::HashMap<int, int> m;
    for (int i = 0; i < n; ++i) {
        int c = m.get_or(i % 5, 0);
        if (!m.put(i % 5, c + i)) return;
    }
    m.remove(2);
    int a = m.get_or(0, -1);
    int b = m.get_or(2, -1);
    int d = m.get_or(4, -1);
    bool h = m.contains(1);
    int hv = 0;
    if (h) { hv = 1; }
    int sz = static_cast<int>(m.size());
}
int main() {
    tally(20);
    squares(10);
    mapdemo(12);
}

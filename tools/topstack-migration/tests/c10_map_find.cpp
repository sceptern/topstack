// V66: `find(k) != end()` keeps its meaning (C++20 compiles it as `!(find(k) == end())`).
#include <cstdio>
#include <map>
#include <unordered_map>

int main() {
    std::map<int, int> m;
    std::unordered_map<int, int> h;
    m[3] = 1;
    h[5] = 2;
    if (m.find(3) != m.end()) printf("m has 3\n");
    if (m.find(4) == m.end()) printf("m has no 4\n");
    if (h.find(5) != h.end()) printf("h has 5\n");
    if (h.find(6) != h.end()) printf("h has 6\n");
    return 0;
}

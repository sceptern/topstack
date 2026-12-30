// V102: std::bitset, copies of a map, a set from an array, a matrix from a size and a row
#include <iostream>
#include <bitset>
#include <map>
#include <set>
#include <string>
#include <vector>
int main() {
    std::cout << std::bitset<8>(37) << " " << std::bitset<16>(-3).to_string() << "\n";
    std::bitset<100> b; b.set(); b.reset(0); b.reset(1); for (int i = 2; i * i < 100; i++) if (b.test(i)) for (int j = i * i; j < 100; j += i) b.reset(j);
    for (int i = 0; i < 100; i++) if (b[i]) std::cout << i << " "; std::cout << b.count() << "\n";
    std::map<std::string, int> m{}; m["x"] = 1; m["y"] = 2; std::map<std::string, int> k = m; k["x"] = 5; std::map<std::string, int> q(k); q["z"] = 1; for (const auto& e : q) std::cout << e.first << e.second << " "; std::cout << m["x"] << "\n";
    int a[] = {3, 1, 3, 2}; std::set<int> s(a, a + 4); for (int x : s) std::cout << x << " "; std::cout << "\n";
    std::vector<std::vector<int>> g; g = { 3, std::vector<int>(2, 7) }; g[1][1] = 4; for (auto& r : g) for (int x : r) std::cout << x; std::cout << "\n";
}

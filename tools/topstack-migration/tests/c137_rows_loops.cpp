// V104: rows of any length that are only made and read
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
std::vector<int> common(const std::vector<std::vector<int>>& all) { std::vector<int> r; for (const auto& l : all) for (int x : l) if (std::find(r.begin(), r.end(), x) == r.end()) r.push_back(x); std::sort(r.begin(), r.end()); return r; }
void show(const std::vector<std::vector<int>>& t) { for (std::size_t i = 0; i < t.size(); ++i) { for (std::size_t j = 0; j < t[i].size(); ++j) std::cout << t[i][j] << ' '; std::cout << '\n'; } }
int part1() { std::vector<int> a{5, 1, 3}, b{3, 5, 9, 8}, c{4}; std::vector<std::vector<int>> n = {a, b, c}; for (int x : common(n)) std::cout << x << ' '; std::cout << '\n'; show(n); show({{1, 2}, {3}}); std::vector<std::vector<int>> e; e.push_back({7, 8}); e.push_back(a); e[0].push_back(1); show(e);
    return 0;
}
int main() { part1(); return 0; }

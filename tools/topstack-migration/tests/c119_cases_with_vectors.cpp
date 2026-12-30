// V102: a table of cases with a vector each
#include <iostream>
#include <vector>
#include <string>
struct Case { std::vector<int> in; int want; };
int sum(const std::vector<int>& v) { int s = 0; for (int x : v) s += x; return s; }
void show(const std::vector<std::vector<int>>& m) { std::cout << "["; for (size_t i = 0; i + 1 < m.size(); i++) std::cout << sum(m[i]) << ", "; std::cout << sum(m.back()) << "]\n"; }
int main() {
    const std::vector<std::vector<std::vector<int>>> tests = { { {1, 2}, {3, 4} }, { {5, 6, 7}, {8, 9, 1} }, { {1}, {2}, {3} } };
    int n = 0;
    for (const std::vector<std::vector<int>>& t : tests) { if (t.size() == 9) continue; show(t); n += t.size(); }
    std::vector<Case> cases = { { {1, 2, 3}, 6 }, { {4, 5}, 9 }, { {}, 0 } };
    for (auto& c : cases) { std::cout << (sum(c.in) == c.want ? "ok" : "bad") << " "; }
    std::cout << n << "\n";
}

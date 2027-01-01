// V104: rows of any length: grown, swapped, sorted, erased, copied, named
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
struct G { std::vector<std::vector<int>> adj; G(int n) : adj(n) {} void edge(int a, int b) { adj[a].push_back(b); adj[b].push_back(a); } int degree(int v) const { return adj[v].size(); } };
int sum(const std::vector<int>& v) { int s = 0; for (int x : v) s += x; return s; }
void bump(std::vector<int>& v) { for (int& x : v) x += 1; v.push_back(0); }
void fill(std::vector<std::vector<int>>& t, int n) { for (int i = 0; i < n; ++i) { t.push_back(std::vector<int>()); for (int j = 0; j <= i; ++j) t[i].push_back(i * j); } }
int part1() {
    G g(4); g.edge(0, 1); g.edge(3, 1); g.edge(1, 2); std::sort(g.adj[1].begin(), g.adj[1].end()); for (int v = 0; v < 4; ++v) { std::cout << g.degree(v) << ':'; for (int w : g.adj[v]) std::cout << w << ' '; } std::cout << '\n';
    std::vector<std::vector<int>> t; fill(t, 5); std::swap(t[0], t[4]); t[2] = {9, 8}; t[1] = t[4]; bump(t[3]);
    for (const auto& r : t) { std::cout << sum(r) << '/' << r.size() << ' '; } std::cout << '\n';
    for (auto& r : t) { if (r.empty()) continue; r[0] = 100; r.pop_back(); } for (std::size_t i = 0; i < t.size(); i++) { for (std::size_t j = 0; j < t[i].size(); j++) std::cout << t[i][j] << ','; std::cout << ' '; } std::cout << '\n';
    std::vector<std::vector<int>> b(3), c = t; b[2].push_back(4); t.erase(t.begin() + 1); t.pop_back(); std::vector<int> r = t[0]; const std::vector<int>& q = t.back(); std::cout << r.size() << q.size() << b.size() << c.size() << t.size() << ' ' << *std::max_element(c[2].begin(), c[2].end()) << '\n';
    std::vector<std::vector<int>> bucket(4); for (int i = 0; i < 20; ++i) bucket[(i * 7) % 4].push_back(i); for (auto r2 : bucket) { std::reverse(r2.begin(), r2.end()); for (int x : r2) std::cout << x << ' '; } std::cout << std::endl;
    std::vector<std::vector<std::string>> s; s.push_back({"a", "bc"}); s.push_back({}); s[1].push_back("zz"); s[0][1] += "!"; for (const auto& l : s) for (const auto& w : l) std::cout << w << '.'; std::cout << s[0].size() << '\n';
    return 0;
}
int main() { part1(); return 0; }

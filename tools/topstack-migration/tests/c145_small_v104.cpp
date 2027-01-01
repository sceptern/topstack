// V104: std::tie, nested gcd, a set made on the way
#include <algorithm>
#include <iostream>
#include <numeric>
#include <set>
#include <string>
#include <tuple>
#include <vector>
struct P { int x; double y; std::string n; };
bool less(const P& a, const P& b) { return std::tie(a.x, a.y) < std::tie(b.x, b.y); }
int f(const P& p) { return p.x + 1; }
int part1() {
    std::vector<P> v; v.push_back({2, 1.5, "a"}); v.push_back({1, 2.5, "b"}); v.push_back({2, 0.5, "c"});
    std::sort(v.begin(), v.end(), less);
    for (const auto& p : v) std::cout << p.n << ' ';
    std::cout << std::gcd(12, std::gcd(18, 30)) << ' ' << (std::make_tuple(f(v[0]), 2) >= std::make_tuple(f(v[1]), 1)) << '\n';
    std::string w = "hello"; if (std::set<char>(w.begin(), w.end()).size() >= 4) std::cout << "four\n";
    return 0;
}
int main() { part1(); return 0; }

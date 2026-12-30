// V102: whole texts, bits, tables with first values, classes derived from a container
#include <algorithm>
#include <bitset>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>
struct Row : std::vector<int> { using std::vector<int>::vector; };
class Bag : public std::vector<int> { public: Bag() {} Bag(int n, int v) : std::vector<int>(n, v) {} int total() const { int t = 0; for (int x : *this) t += x; return t; } int first() const { return (*this)[0]; } void twice() { size_t n = size(); for (size_t i = 0; i < n; i++) push_back(at(i)); } bool same(const Bag& o) const { return size() == o.size(); } };
static int len(const std::vector<int>& v) { return (int)v.size(); }
int main() {
    std::string e, w = "abba", s = "hello"; std::cout << std::equal(w.begin(), w.end(), w.rbegin()) << std::equal(s.begin(), s.begin() + s.size() / 2, s.rbegin()) << std::equal(e.begin(), e.end(), e.rbegin()) << std::count(s.begin(), s.end(), 'l') << std::count(e.begin(), e.end(), 'l') << std::is_sorted(w.begin(), w.end()) << std::is_sorted(e.begin(), e.end()) << *std::min_element(s.begin(), s.end()) << "\n";
    std::string p = "aab"; int n = 0; do { std::cout << p << " "; n++; } while (std::next_permutation(p.begin(), p.end())); std::cout << p << n << std::next_permutation(e.begin(), e.end()) << "\n"; std::sort ( p.begin( ) , p.end( ) ) ; std :: cout << p << (std::find(p.begin(), p.end(), 'b') == p.end()) << (std::find(p.begin(), p.end(), 'q') != p.end()) << "\n";
    std::bitset<10> b; b.set(3); b.set(4, true); b.flip(3); b.flip(9); b[0] = 1; std::cout << b.test(3) << b[4] << b.count() << b.any() << b.none() << b.size() << std::bitset<6>(-1) << std::bitset<70>(5).to_string() << "\n"; b.flip(); std::cout << b.count() << "\n"; b.reset(); std::cout << b.all() << "\n";
    std::map<int, int> m{}; m[2] = 3; std::map<int, int> k = m, z(m); k[2]++; z[1] = 1; int a[] = {5, 1, 5}; std::set<int> t(a, a + 3); std::set<int> t2 = t; t2.insert(9); for (auto& x : k) std::cout << x.first << x.second; for (auto& x : z) std::cout << x.first << x.second; for (int x : t) std::cout << x; for (int x : t2) std::cout << x; std::cout << m[2] << "\n";
    Bag g; g.push_back(4); g.push_back(6); g.twice(); std::cout << g.total() << g.first() << g.size() << len(g) << "\n"; Bag h(3, 2); std::cout << h.total() << h.same(g) << h[1] << "\n"; Bag c = g; c.pop_back(); c[0] = 1; std::cout << c.total() << g.total() << "\n"; for (int x : c) std::cout << x; std::cout << "\n";
}

// V104: enums in vectors, emplace_back of a copy
#include <iostream>
#include <map>
#include <string>
#include <vector>
enum class Colour { green, yellow, grey };
enum Dir { N, E, S, W };
class Q { public: Q(const int& a, const int& b) { n = a; d = b; } Q add(const Q& o) const { return Q(n * o.d + o.n * d, d * o.d); } double value() const { return static_cast<double>(n) / d; } private: int n, d; };
std::vector<Colour> mark(const std::string& a, const std::string& g) { std::vector<Colour> r(g.size(), Colour::grey); for (std::size_t i = 0; i < g.size(); ++i) if (a[i] == g[i]) r[i] = Colour::green; return r; }
std::string name(Colour c) { switch (c) { case Colour::green: return "green"; case Colour::yellow: return "yellow"; default: return "grey"; } }
int part1() {
    for (Colour c : mark("hello", "hallo")) std::cout << name(c) << ' '; std::cout << '\n';
    std::vector<Dir> p; p.push_back(N); p.push_back(W); int x = 0; for (Dir d : p) { if (d == W) --x; x += static_cast<int>(d); } std::cout << x << p.size() << '\n';
    std::vector<Q> v; v.emplace_back(1, 2); Q h(1, 3); v.emplace_back(h); v.push_back(v[0].add(v[1])); for (const Q& q : v) std::cout << q.value() << ' '; std::cout << '\n';
    return 0;
}
int main() { part1(); return 0; }

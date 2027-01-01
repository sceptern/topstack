// V104: lists with push_front, erase in a loop, pairs compared
#include <iostream>
#include <list>
#include <string>
#include <utility>
#include <vector>
struct Edge { unsigned u, v; double w; };
void g() {
    std::list<int> m; for (int i = 0; i < 6; ++i) m.push_back(i); for (auto it = m.begin(); it != m.end();) { if (*it > 2) it = m.erase(it); else ++it; } std::cout << m.size() << '\n';
}
int part1() {
    std::vector<int> v{1, 2, 3, 4, 5, 6};
    for (std::vector<int>::iterator it = v.begin(); it != v.end();) { if (*it % 2 == 0) it = v.erase(it); else ++it; }
    for (int x : v) std::cout << x << ' ';
    std::list<int> l; l.push_front(3); l.push_front(2); l.push_back(9); for (int x : l) std::cout << x << ' ';
    g();
    std::pair<int, int> p(1, 2), q(1, 3); std::cout << (p == q) << (p != q) << (p < q) << '\n';
    std::vector<Edge> e(2, Edge(-1, -1, -1.0)); unsigned a = 4; e[1] = Edge(a, 2, 1.5); std::cout << e[0].u << ' ' << e[1].u << '\n';
    std::list<std::string> n{"b", "a"}; n.sort(); n.push_front("z"); for (const auto& s : n) std::cout << s << ' '; std::cout << '\n';
    return 0;
}
int main() { part1(); return 0; }

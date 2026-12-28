// V97: a map of vectors and a set of structs stay, the other map and set change
#include <iostream>
#include <list>
#include <map>
#include <set>
#include <vector>
struct P { int x, y; bool operator<(const P& o) const { return x < o.x || (x == o.x && y < o.y); } };
static int total(const std::map<int, int>& m) { int s = 0; for (const auto& e : m) s += e.first * e.second; return s; }
int main() {
    std::map<int, int> count;
    int a[] = {3, 1, 3, 2, 1, 3};
    for (int x : a) count[x]++;
    std::cout << total(count) << "\n";
    std::map<int, std::vector<int>> where;   // stays: the other map changes all the same
    for (int i = 0; i < 6; i++) where[a[i]].push_back(i);
    for (const auto& e : where) std::cout << e.first << ":" << e.second.size() << "\n";
    std::set<int> seen; for (int x : a) seen.insert(x);
    std::set<P> ps; ps.insert(P{1, 2}); ps.insert(P{0, 5}); ps.insert(P{1, 2});
    std::cout << seen.size() << " " << ps.size() << "\n";
    return 0;
}

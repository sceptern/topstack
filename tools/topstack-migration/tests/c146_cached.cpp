// V104: maps of uint32_t, a double constant for an int
#include <cstdint>
#include <iostream>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>
struct Edge { int u, v; double w; };
struct Test { std::string a, b; int n; };
std::unordered_map<uint32_t, uint64_t> cache;
uint64_t fact(uint32_t n) { if (n < 2) return 1; if (cache.find(n) != cache.end()) return cache[n]; const uint64_t r = n * fact(n - 1); cache[n] = r; return r; }
void show(int n) { std::cout << n << '\n'; }
int part1() {
    std::vector<Edge> c(3, Edge(-1, -1, -1.0)); c[1] = Edge(1, 2, 3.5); for (const Edge& e : c) std::cout << e.u << e.w << ' ';
    const std::vector<Test> tests = { Test("x", "abc", 1), Test("yy", "cio", 2) };
    for (Test t : tests) std::cout << t.a << t.b << t.n << '\n';
    show(1e9 + 1); std::cout << fact(10) << '\n';
    return 0;
}
int main() { part1(); return 0; }

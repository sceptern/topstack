// V102: references, null pointers, tie of a tuple of itself, names used twice
#include <iostream>
#include <map>
#include <string>
#include <tuple>
#include <vector>
struct Date { int y = 0, m = 0; }; struct Emp { Date hired; int k = 1; };
static void bump(Date& d) { d.y++; }
static int calls = 0;
static int next() { calls++; return calls % 4; }
static int* find(std::vector<int>& v, int x) { for (int& y : v) if (y == x) return &y; return nullptr; }
static void maybe(std::vector<int>* v) { if (v == nullptr) { std::cout << "none\n"; return; } v->push_back(1); }
static void other(std::vector<int>* v, std::vector<int>* w) { v->push_back(3); if (v->size() > 2) v = w; v->push_back(4); }
static void all(std::vector<int>* v, int n) { if (n == 0) return; (*v).push_back(n); std::vector<int>& r = *v; r[0]--; all(v, n - 1); }
static const char* sign(int x) { if (x < 0) return "neg"; return x ? "pos" : "zero"; }
static const char* maybe_name(int x) { if (x) return "some"; return nullptr; }
int main() {
    std::vector<Emp> v(2); bump(v[0].hired); Date& r = v[1].hired; r.y = 12; const Date& q = v[0].hired; v[0].hired.y = 40; std::cout << q.y << v[1].hired.y << "\n";
    int a = 1, b = 2, c = 3; std::tie(a, b) = std::make_tuple(b, a); std::cout << a << b << "\n"; std::tie(a, b, c) = std::make_tuple(b + c, a + c, a + b); std::cout << a << b << c << "\n";
    int x = 5; if (int x = next()) std::cout << "in " << x << "\n"; else std::cout << "zero " << x << "\n"; std::cout << x << "\n";
    if (int k = next(); k > 5) std::cout << k; else if (int j = next(); j > k) std::cout << j << k << "\n"; else std::cout << "no" << j << "\n";
    while (int t = next()) { if (t == 2) continue; std::cout << "t" << t << "\n"; if (calls > 9) break; } switch (int w = next(); w) { case 1: std::cout << "one\n"; break; default: std::cout << "w" << w << "\n"; }
    std::vector<int> p{1, 2, 3}, z; if (int* f = find(p, 2)) *f = 20; for (int y : p) std::cout << y << " "; maybe(&p); maybe(nullptr); other(&p, &z); other(&z, &p); all(&z, 3); for (int y : p) std::cout << y << " "; for (int y : z) std::cout << y << " "; std::cout << "\n";
    std::cout << sign(-2) << sign(0) << sign(3) << "\n"; const char* s = sign(1); std::cout << s << (maybe_name(0) == nullptr) << maybe_name(1) << "\n";
    std::vector<std::tuple<int, std::string>> l; l.emplace_back(1, "a"); l.push_back({2, "b"}); for (auto& [n, w] : l) { n += 10; w += "!"; } for (const auto& [n, w] : l) std::cout << n << w << " "; std::cout << std::get<1>(l[0]) << "\n";
    unsigned u = 3; int cnt = 0; for (unsigned i = 0; i < std::min(u, 2u) || cnt < 3; i++) cnt++; int lo = -2; while (lo < std::max(-5, 1)) lo++; std::cout << cnt << lo << "\n";
}

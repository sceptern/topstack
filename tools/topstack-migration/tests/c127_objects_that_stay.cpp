// V102: objects with a vector: x = x, a += a, choices, by value, recursion, constructors that print
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
static int made = 0;
class Poly {
    std::vector<int> c; std::string name; int tag = 7;
public:
    Poly() {}
    Poly(std::initializer_list<int> l) : c(l) {}
    explicit Poly(int n, int v = 1) { for (int i = 0; i < n; i++) c.push_back(v); }
    Poly& operator+=(const Poly& o) { while (c.size() < o.c.size()) c.push_back(0); for (size_t i = 0; i < o.c.size(); i++) c[i] += o.c[i]; return *this; }
    Poly operator+(const Poly& o) const { Poly r = *this; r += o; return r; }
    Poly operator*(int k) const { Poly r(*this); for (int& x : r.c) x *= k; return r; }
    Poly operator-() const { return *this * -1; }
    bool operator==(const Poly& o) const { return c == o.c; }
    int& operator[](int i) { return c[i]; }
    int operator[](int i) const { return c[i]; }
    int sum() const { int s = 0; for (int x : c) s += x; return s; }
    Poly& label(const std::string& s) { name = s; return *this; }
    Poly& grow(int x) { c.push_back(x); return *this; }
    Poly pick(bool b, const Poly& o) const { if (b) return *this; Poly t(o); t.name += "!"; return t; }
    void show() const { std::cout << name << "(" << tag << "):"; for (int x : c) std::cout << " " << x; std::cout << "\n"; }
};
class Loud { public: std::vector<int> v; Loud() { made++; std::cout << "made " << made << "\n"; } };
static Loud loud(int n) { Loud l; l.v.push_back(n); return l; }
struct Pair { Poly a; Poly b; int k = 0; };
static Pair twist(const Pair& p) { Pair q; q.a = p.b; q.b = p.a; q.k = p.k + 1; return q; }
static Poly best(const Poly& a, const Poly& b) { return a.sum() > b.sum() ? a : b; }
static Poly twice(Poly p) { p[0] = 50; p += p; return p; }
static Poly rec(int n) { if (n == 0) return Poly(2); Poly p = rec(n - 1); p.grow(n); return p; }
int main() {
    Poly a(3, 2), b(2); a.label("a").grow(9); b.label("b"); a.show(); b.show();
    a = a; a.show(); a += a; a.show(); a = a + a + b * 3; a.show(); Poly c = -a; c.show(); a = twice(a); a.show();
    a = a.pick(true, b); a.show(); a = a.pick(false, b); a.show(); b = best(a, c); b.show(); best(c, b).show();
    if ((a + b).sum() > 3) std::cout << "big " << (a + b).sum() << "\n"; while ((a * 2).sum() < 90) a = a * 2 + b; a.show();
    Pair p; p.a = a; p.b = c; p = twist(p); p.a.show(); p = twist(twist(p)); p.b.show(); Pair q = p; q.a[0] = 1000; p.a.show(); q.a.show(); std::cout << p.k << (p.a == q.a) << "\n";
    Loud l = loud(4); l = loud(5); Loud m = l; m.v[0] = 6; std::cout << l.v[0] << m.v[0] << "\n"; Poly r = rec(3); r.show(); for (int i = 0; i < 3; i++) { Poly t(i + 1); if (i == 1) continue; r = r + t; } r.show();
    std::vector<int> w{3, 1, 2}; std::sort(w.begin(), w.end()); std::cout << w[0] << "\n";
}

// V102: a class with a vector is added, assigned and returned like a number
#include <iostream>
#include <vector>
class Poly {
    std::vector<int> c;
public:
    Poly() {}
    explicit Poly(const std::vector<int>& v) : c(v) {}
    int degree() const { return (int)c.size() - 1; }
    Poly operator+(const Poly& b) const { Poly r; for (size_t i = 0; i < c.size() || i < b.c.size(); i++) { int s = 0; if (i < c.size()) s += c[i]; if (i < b.c.size()) s += b.c[i]; r.c.push_back(s); } return r; }
    Poly derive() const { Poly r; for (size_t i = 1; i < c.size(); i++) r.c.push_back((int)i * c[i]); return r; }
    void show() const { for (int x : c) std::cout << x << " "; std::cout << "\n"; }
};
int main() { std::vector<int> v{1, 2, 3}; Poly a(v), b(std::vector<int>{4, 5}); Poly s = a + b; s.show(); s = s + a; s.show(); Poly d = s.derive(); d.show(); (a + d).show(); d = a; d.show(); std::cout << d.degree() << "\n"; }

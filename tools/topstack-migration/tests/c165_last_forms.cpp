// V105: small forms the verifier has no reading for, written the way it reads them (last_forms.py).
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>
#include <vector>
struct Range { double lower, upper; };
class Series {
    void grow(int add) { for (int i = 0; i < add; i++) items.push_back(i * modulus); }
    std::vector<int> items;
    int modulus;
public:
    Series(const std::vector<int>& items, const int modulus) : modulus(modulus) { this->items = items; grow(2); }      // parameters with the fields' names, behind a method
    int sum() const { int s = 0; for (int x : items) s += x; return s; }
    unsigned most = std::numeric_limits<unsigned>::max();
};
struct Case { uint64_t n; uint64_t m; };
static void fill(const uint64_t& n, const uint64_t& m, std::vector<uint64_t>& out) { for (uint64_t i = 0; i < m; i++) out.push_back(i * n); }
static double narrow(bool even) { Range a{-90.0, 90.0}; Range b{-180.0, 180.0}; double t = 0; for (int i = 0; i < 4; i++) { Range r = even ? a : b; r.lower = 1; t += r.upper; if (even) { a.upper = a.upper / 2; } else { b.upper = b.upper / 2; } even = !even; } return t; }
static double least(const std::vector<double>& v) { double m = std::numeric_limits<double>::infinity(); for (double x : v) if (x < m) m = x; return m; }
int main() {
    Series s({1, 2, 3}, 5); std::cout << s.sum() << " " << s.most << "\n";
    Case c{3, 4}; std::vector<uint64_t> out; fill(c.n, c.m, out); for (uint64_t x : out) std::cout << x << " ";
    std::cout << narrow(true) << " " << least({2.5, 1.5}) << " " << least({}) << "\n";
}

#include <array>
#include <cmath>
#include <iostream>
#include <limits>
#include <string>
#include <vector>
#include <functional>
const double pi = 3.141592653589793;
const std::array<std::array<int, 3>, 2> table = {{ {1, 2, 3}, {4, 5, 6} }};
template <int N> struct Acc { std::vector<double> m; Acc() : m(N + 1, 0.0) {} void operator()(double v) { double k = 1.0; for (auto& x : m) { x += k; k *= v; } } };
class UF { std::vector<unsigned> p; public: UF(unsigned n) : p(n) { for (unsigned i = 0; i < n; ++i) p[i] = i; } unsigned find(const unsigned& v) { if (p[v] != v) p[v] = find(p[v]); return p[v]; } void join(const unsigned& a, const unsigned& b) { p[find(a)] = find(b); } };
struct F { unsigned n, d; };
void funnel(const std::vector<double>& v, const std::function<double(double, double)>& f, std::vector<double>& r) { double a = 0; for (double x : v) { r.push_back(a + x); a = f(a, x); } }
void run(const std::string& l, const std::vector<double>& v, const std::function<double(double, double)>& f) { std::vector<double> r; funnel(v, f, r); std::cout << l; for (double x : r) std::cout << ' ' << x; std::cout << '\n'; }
int main() {
    struct T { std::string d; double v; }; std::vector<T> t = {{"a", 0.5}, {"b", 1.5}}; for (const T& x : t) std::cout << x.d << x.v << ' ';
    int s = 0; for (char c : std::to_string(4021)) s += c - '0'; std::cout << s << table[1][2] << std::cos(pi) << '\n';
    Acc<2> acc; acc(2.0); acc(3.0); std::cout << acc.m[1] << acc.m[2] << '\n';
    UF u(5); u.join(0, 1); u.join(1, 3); std::cout << (u.find(0) == u.find(3)) << (u.find(2) == u.find(3)) << '\n';
    F a{0, 1}, b{1, 0}; for (unsigned c : {3u, 7u, 15u}) { F o = a; a = b; b = F{o.n + c * b.n, o.d + c * b.d}; } std::cout << b.n << '/' << b.d << (0.5 < std::numeric_limits<double>::min()) << '\n';
    std::vector<double> v{1, 2, -1}; run("zero", v, [](double, double) { return 0.0; }); run("neg", v, [](double, double z) { return -z; }); std::string w = "xO"; char l = w[0] == 'O' ? '.' : 'O'; std::cout << l << '\n';
}

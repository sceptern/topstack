// V104: lambdas handed to the program's own functions, or that call themselves
#include <algorithm>
#include <functional>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <map>
#include <numeric>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
int part1() { std::vector<int> memo(40, 0); std::function<int(int)> fib = [&](int n) -> int { if (n < 2) return n; if (memo[n]) return memo[n]; return memo[n] = fib(n - 1) + fib(n - 2); }; std::cout << fib(20) << '\n'; return 0; }
double integrate(std::function<double(double)> f, double a, double b, int n) { double h = (b - a) / n, s = 0; for (int i = 0; i < n; ++i) s += f(a + i * h) * h; return s; }
template <typename F> int twice(F f, int x) { return f(f(x)); }
int part2() { double c = 2; std::cout << integrate([](double x) { return x * x; }, 0, 1, 100) << ' ' << integrate([c](double x) { return c * x; }, 0, 1, 100) << ' ' << twice([](int x) { return x + 7; }, 1) << '\n'; return 0; }
int apply(const std::function<int(int)>& f, int x) { return f(x); }
int part3() { int k = 3; auto add = [k](int x) { return x + k; }; std::vector<int> v(5); std::iota(v.begin(), v.end(), 1); std::transform(v.begin(), v.end(), v.begin(), add); int e = std::count_if(v.begin(), v.end(), [](int x) { return x % 2 == 0; }); for (int x : v) std::cout << x << ' '; std::cout << e << ' ' << apply(add, 4) << '\n'; return 0; }
int main() { part1(); part2(); part3(); return 0; }

// V102: a template that calls itself, used with two types, through a pointer to a vector
#include <iostream>
#include <vector>
namespace lib {
template <typename T> int put(std::vector<T> *v, T x, int n) { if (n == 0) return 0; v->push_back(x); return 1 + put(v, x, n - 1); }
}
int main() { std::vector<int> a; std::vector<double> b; int k = lib::put(&a, 3, 4) + lib::put(&b, 1.5, 2); for (int x : a) std::cout << x << " "; for (double x : b) std::cout << x << " "; std::cout << k << "\n"; }

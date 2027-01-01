// V105: static functions of a class that call each other.
#include <iostream>
#include <vector>
class Hof { public: static int F(int n); static int M(int n); };
int Hof::F(int n) { if (n == 0) return 1; return n - M(F(n-1)); }
int Hof::M(int n) { if (n == 0) return 0; return n - F(M(n-1)); }
struct Util { static int twice(int x) { return 2 * x; } static void fill(std::vector<int>& v, int n) { for (int i = 0; i < n; i++) v.push_back(twice(i)); } };
int main() { std::vector<int> v; Util::fill(v, 4); v.push_back(Hof::F(6)); v.push_back(Util::twice(v[1])); for (int x : v) std::cout << x << " "; std::cout << "\n"; }

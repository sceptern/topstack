// V104: elements at worked out places, std::tie, gcd in gcd, struct lists with texts
#include <iostream>
#include <vector>
struct Q { long n, d; };
Q mul(const Q& a, const Q& b) { return Q{a.n * b.n, a.d * b.d}; }
int part1() { std::vector<Q> v; for (int i = 0; i < 6; ++i) v.push_back(Q{i, 1}); int at = 2; for (int j = 0; j < 2; ++j) { v[at + j] = mul(v[at + j], v[1]); Q t = v[at + j + 1]; v[(at + j) * 1] = t; } for (const Q& q : v) std::cout << q.n << '/' << q.d << ' '; std::cout << '\n';
    return 0;
}
int main() { part1(); return 0; }

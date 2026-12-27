// V95: std::unique, assign and insert of ranges, padded texts, vectors compared, T v({..}), Point(1, 2)
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>
struct P { int a; double b; };
static void fill(std::vector<int>& r) { std::vector<int> w = {1, 1, 2, 3, 3, 3, 1}; r.assign(w.begin(), w.end()); r.insert(r.end(), w.begin(), w.end()); }
int main() {
    std::vector<int> v; fill(v); v.erase(std::unique(v.begin(), v.end()), v.end());
    for (int x : v) std::cout << x << " "; std::cout << "\n";
    std::string s = "aabbcca"; auto i = std::unique(s.begin(), s.end()); s.erase(i, s.end());
    std::cout << std::setw(10) << s << "|" << std::setw(8) << "ab" << "|" << std::setw(4) << 7 << "\n";
    std::vector<int> a({1, 2}); std::vector<int> b({1, 3, 0});
    std::cout << (a < b) << (a > b) << "\n";
    if (any_of(v.begin(), v.end(), [](int x) { return x > 2; })) std::cout << "some\n";
    P p(3, 4); std::cout << p.a << p.b << "\n";
    b = std::vector<int>{7, 8}; std::cout << b[1] << "\n";
    return 0;
}

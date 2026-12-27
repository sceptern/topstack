// V95: functions given to functions, permutations, text search and compare, counting down, math turned into whole numbers
#include <algorithm>
#include <cmath>
#include <functional>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
static int square(int x) { return x * x; }
inline int twice(int x) { return 2 * x; }
static int sum(int n, const std::function<int(int)>& f) { int s = 0; for (int i = 0; i < n; i++) s += f(i); return s; }
static int fold(int (*f)(int), int n) { return n == 0 ? 0 : f(n) + fold(f, n - 1); }
static void drop(std::vector<int> v) { while (!v.empty()) { std::cout << v.back(); v.pop_back(); } std::cout << "\n"; }
static void bump(char& c, int n) { c = static_cast<char>(c + n); }
static std::string back(const std::string& s) { return {s.rbegin(), s.rend()}; }
int main() {
    std::cout << sum(4, square) << " " << sum(4, twice) << " " << fold(square, 3) << "\n";
    std::vector<int> p = {1, 2, 3};
    do { for (int x : p) std::cout << x; std::cout << " "; } while (std::next_permutation(p.begin(), p.end()));
    std::cout << "\n"; drop(p); std::cout << p.size() << "\n";
    for (auto it = p.rbegin(); it != p.rend(); ++it) std::cout << *it << " ";
    std::cout << "\n" << back("stressed") << "\n";
    std::string s = "a needle in", t = "needle";
    std::size_t at = s.find(t); if (at != std::string::npos) std::cout << at << "\n";
    if (t.compare(s) > 0) std::cout << "after\n";
    for (int i = 0; i < 3; i++) bump(t[i], 1);
    std::cout << t << "\n";
    const int k = static_cast<int>(std::sqrt(50.0)); std::cout << k << " " << std::min({7, k, 9}) << "\n";
    if (std::all_of(p.begin() + 1, p.end(), [](int x) { return x > 1; })) std::cout << "all\n";
    std::ostringstream o(""); for (int x : {3, 40}) o << std::setw(4) << x; std::cout << o.str() << "\n";
    std::map<int, double> m; m.insert(std::pair<int, double>(2, 0.5)); double z = 1; z += m.at(2); std::cout << z << "\n";
    return 0;
}

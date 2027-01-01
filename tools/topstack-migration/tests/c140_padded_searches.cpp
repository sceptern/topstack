// V104: setw with any side and fill, find_first_not_of, assign of a range, a set's first letters
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <set>
#include <string>
#include <unordered_set>
#include <vector>
constexpr double LN2 = std::log(2.0);
struct P { std::string n; int w; };
std::string trim(const std::string& s) { std::size_t a = s.find_first_not_of(" \t"); if (a == std::string::npos) return ""; std::size_t b = s.find_last_not_of(" \t"); return s.substr(a, b - a + 1); }
std::string up(const std::string& s) { return "<" + s + ">"; }
int part1() {
    const std::unordered_set<char> hex{'a', 'b', 'c'}; std::string w = "cab"; int n = 0; for (char c : w) if (hex.count(c)) n++; std::cout << n << LN2 << '\n';
    std::vector<P> v{{"one", 1}, {"twenty", 20}}; for (const auto& p : v) std::cout << std::left << std::setw(10) << p.n << std::right << std::setw(5) << p.w << std::setw(9) << up(p.n) << "|\n";
    std::cout << std::setfill('*') << std::setw(8) << up("x") << std::setfill(' ') << '\n' << '[' << trim("  hi there ") << "] " << w.find_first_of("xb") << w.find_last_of('c') << '\n';
    std::vector<int> a{4, 5, 6, 7}, b; b.assign(a.begin() + 1, a.end()); std::vector<int> c(b); c.push_back(1); std::cout << b.size() << c.size() << '\n';
    std::vector<std::string> t{"b", "zz", "a"}; std::cout << *std::max_element(t.begin(), t.end()) << '\n';
    return 0;
}
int main() { part1(); return 0; }

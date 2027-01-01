#include <algorithm>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include <numeric>
std::string key(const std::string& input, int k) {
    std::ostringstream oss; std::map<char, int> f; for (char c : input) f[c] = std::count(input.begin(), input.end(), c);
    std::vector<std::pair<char, int>> l(f.begin(), f.end());
    std::sort(l.begin(), l.end(), [input](std::pair<char, int> a, std::pair<char, int> b) { char x = std::get<0>(a), y = std::get<0>(b); int o = std::get<1>(a), p = std::get<1>(b); if (o != p) { return o > p; } else { return input.find_first_of(x) < input.find_first_of(y); } });
    for (int i = 0; i < l.size(); i++) { oss << std::get<0>(l[i]); oss << std::get<1>(l[i]); }
    std::string out(oss.str().substr(0, 2 * k)); if (l.size() >= k) return out; else return out.append("NULL0");
}
int main() {
    std::cout << key("research", 2) << ' ' << key("aaa", 2) << '\n';
    std::vector<int> v{31, 12, 50, 7, 22}; std::sort(v.begin(), v.end(), [](int a, int b) { int x = a % 10; int y = b % 10; if (x == y) return a < b; return x < y; }); for (int x : v) std::cout << x << ' ';
    std::vector<std::string> w{"pear", "fig", "apple", "kiwi"}; std::sort(w.begin(), w.end(), [](const std::string& a, const std::string& b) { if (a.size() != b.size()) return a.size() < b.size(); return a < b; }); for (const auto& s : w) std::cout << s << ' ';
    std::cout << std::accumulate(w.begin(), w.end(), std::string{}) << std::accumulate(w.begin(), w.end(), std::string("")) << '\n';
}

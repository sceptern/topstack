// V102: common uses of vectors, maps and texts
#include <iostream>
#include <vector>
#include <string>
#include <map>
#include <set>
#include <sstream>
#include <algorithm>
std::vector<std::string> split(const std::string& s, char d) { std::vector<std::string> out; std::stringstream ss(s); std::string item; while (std::getline(ss, item, d)) out.push_back(item); return out; }
std::string upper(std::string s) { std::transform(s.begin(), s.end(), s.begin(), ::toupper); return s; }
int main() {
    std::string text = "the quick brown fox jumps over the lazy dog the end";
    std::map<std::string, int> count; for (const auto& w : split(text, ' ')) count[w]++;
    for (const auto& [w, n] : count) std::cout << w << ": " << n << "\n";
    std::vector<std::pair<std::string, int>> v(count.begin(), count.end());
    std::sort(v.begin(), v.end(), [](const auto& a, const auto& b) { return a.second > b.second || (a.second == b.second && a.first < b.first); });
    for (size_t i = 0; i < 3 && i < v.size(); ++i) std::cout << v[i].first << "=" << v[i].second << " "; std::cout << "\n";
    std::set<char> letters(text.begin(), text.end()); letters.erase(' '); std::cout << letters.size() << " " << upper("hello") << "\n";
    std::ostringstream os; for (int i = 0; i < 5; ++i) { if (i) os << ", "; os << i * i; } std::cout << os.str() << std::endl;
}

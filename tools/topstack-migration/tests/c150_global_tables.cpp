#include <algorithm>
#include <cctype>
#include <iostream>
#include <iterator>
#include <map>
#include <numeric>
#include <set>
#include <stack>
#include <string>
#include <unordered_map>
#include <vector>
typedef std::vector<std::vector<int>> vv;
std::unordered_map<std::string, std::string> border{{"beam", "="}, {"post", "|"}};
const std::map<char, int> value = {{'I', 1}, {'V', 5}, {'X', 10}};
const std::vector<std::string> DIGITS = {"zero", "one", "two"};
std::set<int> primes = {2, 3, 5, 7};
vv upper(int n) { vv m(n); for (int i = 0; i < n; ++i) for (int j = 0; j < n; ++j) { if (i > j) m[i].push_back(0); else if (i == j || i == 0) m[i].push_back(1); else m[i].push_back(m[i - 1][j - 1] + m[i][j - 1]); } return m; }
void show(vv m) { for (std::vector<int> v : m) { for (int i : v) std::cout << ' ' << i; std::cout << '\n'; } }
int total(std::vector<int> v) { int s = 0; for (int x : v) s += x; return s; }
int roman(const std::string& s) { int r = 0; for (size_t i = 0; i < s.size(); i++) { int v = value.at(s[i]); if (i + 1 < s.size() && v < value.at(s[i + 1])) r -= v; else r += v; } return r; }
int main() {
    show(upper(4)); std::cout << total({1, 2, 3}) << roman("XIV") << border["beam"] << border["post"] << DIGITS[2] << primes.count(5) << primes.count(6) << '\n';
    std::stack<char> st; st.push('a'); st.push('b'); std::vector<std::string> items; items.push_back(std::string(1, st.top()) + " "); st.pop(); items.emplace_back(std::string(1, st.top()) + "!");
    for (const auto& s : items) std::cout << s; std::cout << '\n';
    std::vector<std::string> w{"a", "bc", "def"}; std::reverse_copy(w.begin(), w.end(), std::ostream_iterator<std::string>(std::cout, " ")); std::copy(w.begin(), w.end(), std::ostream_iterator<std::string>(std::cout, ",")); std::cout << '\n';
    std::vector<int> n{4, 5, 6}; std::copy(n.begin(), n.end(), std::ostream_iterator<int>(std::cout, " ")); std::cout << '\n';
    const int weights[] = {1, 3, 1, 7}; std::string c = "B0Y3"; auto sum = std::inner_product(c.begin(), c.end(), weights, 0, [](int a, int p) { return a + p; }, [](char x, int y) { return (std::isalpha(x) ? x - 'A' + 10 : x - '0') * y; }); std::cout << sum << '\n';
    for (auto x : w) std::cout << std::string(x.rbegin(), x.rend()) << ' '; std::cout << '\n';
    std::map<std::string, int> age = {{"bob", 5}, {"al", 7}}; for (const auto& [k, v] : age) std::cout << k << v << ' '; std::cout << '\n';
}

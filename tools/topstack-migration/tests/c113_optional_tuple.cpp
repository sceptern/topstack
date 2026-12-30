// V102: std::optional with value_or, a recursive function that gives a tuple back, names of enum values
#include <iostream>
#include <vector>
#include <string>
#include <optional>
#include <tuple>
#include <array>
#include <numeric>
#include <set>
std::optional<int> find(const std::vector<int>& v, int x) { for (int i = 0; i < (int)v.size(); i++) if (v[i] == x) return i; return std::nullopt; }
std::tuple<int, int, int> egcd(int a, int b) { if (b == 0) return {a, 1, 0}; auto [g, x, y] = egcd(b, a % b); return {g, y, x - a / b * y}; }
enum class Color { Red, Green, Blue }; const char* name(Color c) { switch (c) { case Color::Red: return "red"; case Color::Green: return "green"; default: return "blue"; } }
int main() {
    std::vector<int> v(5); std::iota(v.begin(), v.end(), 10); if (auto i = find(v, 12)) std::cout << "at " << *i << "\n"; if (!find(v, 3)) std::cout << "none\n"; std::cout << find(v, 11).value_or(-1) << "\n";
    auto [g, x, y] = egcd(240, 46); std::cout << g << " " << x << " " << y << "\n";
    std::array<Color, 3> cs{Color::Blue, Color::Red, Color::Green}; for (Color c : cs) std::cout << name(c) << "\n";
    std::set<std::string> s{"b", "a", "c"}; s.insert("b"); s.erase("a"); for (auto it = s.begin(); it != s.end(); ++it) std::cout << *it << " "; std::cout << s.size() << "\n";
}

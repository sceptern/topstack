// V102: std::tuple, std::tie, std::get and a vector of tuples
#include <iostream>
#include <string>
#include <tuple>
#include <vector>
std::tuple<int, int, int> egcd(int a, int b) { if (b == 0) return {a, 1, 0}; auto [g, x, y] = egcd(b, a % b); return {g, y, x - a / b * y}; }
std::tuple<double, std::string> grade(int m) { if (m > 90) return std::make_tuple(4.0, "A"); return std::make_tuple(3.0, "B"); }
int main() {
    int g, x, y; std::tie(g, x, y) = egcd(240, 46); std::cout << g << " " << x << " " << y << "\n";
    auto t = grade(95); std::cout << std::get<0>(t) << std::get<1>(t) << "\n"; double d; std::tie(d, std::ignore) = grade(2); std::cout << d << "\n";
    std::vector<std::tuple<int, std::string>> v; v.push_back(std::make_tuple(1, "one")); v.emplace_back(2, "two"); for (const auto& e : v) std::cout << std::get<0>(e) << std::get<1>(e) << " "; for (auto& [n, s] : v) std::cout << n << s; std::cout << "\n";
}

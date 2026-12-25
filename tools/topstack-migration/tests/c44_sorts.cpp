// V78: std::sort in several forms: ties come out in the same order
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
struct Emp { std::string name; double pay; bool operator<(const Emp& o) const { return pay < o.pay; } };
bool longer(const std::string& a, const std::string& b) { return a.size() > b.size(); }
int main() { std::vector<Emp> v = {{"Ann", 30.5}, {"Bob", 25}, {"Cy", 35}, {"Di", 25}}; std::sort(v.begin(), v.end()); for (const auto& p : v) std::cout << p.name << " "; std::vector<std::string> w = {"pear", "fig", "apple", "kiwi"}; std::sort(w.begin(), w.end()); for (const auto& s : w) std::cout << s << " "; std::sort(w.begin(), w.end(), longer); for (const auto& s : w) std::cout << s << " "; std::vector<int> n = {5, 1, 4, 11, 2}; std::sort(n.begin(), n.end(), [](int a, int b) { return a % 3 < b % 3; }); for (int x : n) std::cout << x << " "; std::cout << std::endl; }

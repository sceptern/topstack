// V105: std::unique with a test of its own.
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
std::string squeeze(std::string str, char ch) { auto i = std::unique(str.begin(), str.end(), [ch](char a, char b) { return a == ch && b == ch; }); str.erase(i, str.end()); return str; }
int near(std::vector<int>& v) { auto e = std::unique(v.begin(), v.end(), [](int a, int b) { return b - a < 3; }); int n = int(e - v.begin()); v.erase(e, v.end()); return n; }
int main() {
    std::cout << squeeze("aaabbaacaa", 'a') << squeeze("", 'x') << squeeze("xx", 'x') << squeeze("abc", 'c') << "\n";
    std::vector<int> v = {1, 2, 3, 4, 7, 8, 20}, w, z = {5, 5, 6, 6, 6}; std::cout << near(v) << near(w) << v.size() << v.back() << "\n"; z.erase(std::unique(z.begin(), z.end()), z.end()); std::cout << z.size() << "\n";
}

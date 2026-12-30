// V102: std::cin into numbers of every kind, fields, elements and globals
#include <iostream>
#include <string>
#include <vector>
#include <cstdint>
static uint32_t nodes;
static int twice(int x) { return 2 * x; }
struct Box { int w; double h; };
int main() {
    int n = 0, k = 0; std::cout << "Enter: "; std::cin >> n >> k; std::cout << twice(n) + k << "\n";
    uint64_t m = 0; std::cin >> m; std::cout << m % 7 << "\n";
    std::cin >> nodes; std::cout << nodes << "\n";
    double d = 0; char c = 0; std::cin >> d >> c; std::cout << d << c << "\n";
    std::vector<int> v(3); for (int i = 0; i < 3; i++) std::cin >> v[i]; for (int x : v) std::cout << x << " ";
    std::string s, t; std::cin >> s >> t; std::cout << s << t << s.size() << "\n";
    Box b{0, 0}; std::cin >> b.w >> b.h; std::cout << b.w * b.h << "\n";
    int x, sum = 0; while (std::cin >> x) sum += x; std::cout << sum << "\n";
    std::string line; while (std::getline(std::cin, line)) std::cout << line << "\n";
}

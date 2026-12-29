// V100: std::gcd and std::lcm, and a vector made from a range in braces
#include <iostream>
#include <numeric>
#include <vector>
int main() {
    std::vector<int> v = {12, -18, 30, 7, 0};
    int g = v[0]; for (int x : v) { g = std::gcd(g, x); std::cout << g << " "; }
    long m = 1; for (int i = 1; i < 12; i++) { m = std::lcm(m, i); }
    unsigned a = 84, b = 36; std::cout << m << " " << std::gcd(a, b) << " " << std::gcd(0, 5) << std::lcm(0, 5) << std::lcm(-4, 6) << "\n";
    std::vector<int> head = { v.begin(), v.begin() + 3 }; for (int x : head) { std::cout << x << " "; }
    std::cout << "\n";
    return 0;
}

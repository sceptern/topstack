#include <cmath>
#include <iostream>
#include <vector>
bool prime1(int n) { if (n < 2) return false; for (int i = 2; i * i <= n; i++) if (n % i == 0) return false; return true; }
bool prime2(int n) { if (n < 2) return false; for (int i = 2; i <= sqrt(n); ++i) if (n % i == 0) return false; return true; }
bool prime3(int n) {
    if (n < 2) return false;
    if (n % 2 == 0) return n == 2;
    int root = (int)std::sqrt((double)n);
    for (int i = 3; i <= root; i += 2) if (n % i == 0) return false;
    return true;
}
bool prime4(int n) { double s = std::sqrt(n); for (int i = 2; i <= s; i++) if (n % i == 0) return false; return n > 1; }
std::vector<int> factors(int n) {
    std::vector<int> f;
    for (int i = 2; i * i <= n; i++) while (n % i == 0) { f.push_back(i); n /= i; }
    if (n > 1) f.push_back(n);
    return f;
}
int divisors(int n) { int c = 0; for (int i = 1; i <= std::sqrt(n); i++) { if (n % i == 0) { c++; if (i != n / i) c++; } } return c; }
int main() {
    int a = 0, b = 0, c = 0, d = 0;
    for (int i = -3; i < 2000; i++) { a += prime1(i); b += prime2(i); c += prime3(i); d += prime4(i); }
    std::cout << a << " " << b << " " << c << " " << d << "\n";
    for (int x : factors(5040)) std::cout << x << " ";
    std::cout << divisors(5040) << " " << divisors(49) << " " << prime1(2147483629) << prime2(2147483629) << "\n";
}

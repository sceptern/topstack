// V98: sizes written as floating numbers, a printed global constant, and a loop that starts past 0
#include <iostream>
#include <vector>
const int N = 1e3 + 5;
int main() {
    int limit = (int)(1e2);
    double half = 1e2, small = 1e-3, five = 5., part = .25;
    std::vector<int> a(N), t(20);
    for (int i = 0; i < limit; i++) a[i] = i;
    int k = 0;
    for (int i = 45; i < 65; i++) { t[k] = a[i]; k++; }
    double sum = half + small + five + part;
    std::cout << N << " " << a[limit - 1] << " " << t[19] << " " << sum << "\n";
    return 0;
}

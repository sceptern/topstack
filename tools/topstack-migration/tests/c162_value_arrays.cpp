// V105: std::array given by value, returned, copied, with a name of its own; the place of the smallest and largest element in a variable.
#include <algorithm>
#include <array>
#include <cstdio>
#include <vector>
typedef std::array<short, 4> Row;
Row last;
template <std::size_t N> std::array<int, N> sorted(std::array<int, N> a) {
    auto lo = std::min_element(a.begin(), a.end()); auto hi = std::max_element(a.begin(), a.end());
    std::vector<int> count(*hi - *lo + 1, 0); int least = *lo, k = 0;
    for (int x : a) count[x - least]++;
    for (size_t i = 0; i < count.size(); i++) while (count[i]-- > 0) a[k++] = (int)i + least;
    return a;
}
std::array<double, 3> unit(int n) { std::array<double, 3> u{}; u[n] = 1.5; return u; }
std::array<int, 4> few() { return {1, 2}; }
int span(std::vector<int> v) { auto lo = std::min_element(v.begin(), v.end()); auto hi = std::max_element(v.begin(), v.end()); int r = *hi - *lo + 1; v[0] = 100; return r + *lo + int(hi - v.begin()); }
int main() {
    std::array<int, 5> a = {4, 1, 3}; auto b = a; b[0] = 9; auto c = sorted(a); for (int x : a) printf("%d ", x); for (int x : c) printf("%d ", x); for (int x : sorted(b)) printf("%d ", x);
    std::array<int, 3> f; f.fill(6); printf("%d %d\n", f[2], sorted(f) == f); last[1] = 5; Row r = last; r[1]++; printf("%d %d %d\n", last[1], r[1], (int)r.size());
    printf("%.1f %d %d\n", unit(1)[1], few()[1], few()[3]);
    printf("%d\n", span({3, 1, 4, 1, 5, 9, 2, 6})); std::vector<int> w = {2, 2, 7, 7}; auto m = std::max_element(w.begin(), w.end()); printf("%d %d\n", *m, (int)std::distance(w.begin(), m)); *m = 0; printf("%d\n", w[2]);
}

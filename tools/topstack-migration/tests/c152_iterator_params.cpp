#include <algorithm>
#include <iostream>
#include <iterator>
#include <numeric>
#include <unordered_map>
#include <map>
#include <vector>
#include <deque>
#include <string>
template <class It, class Out> void eq(It a, It b, Out out) { typedef typename std::iterator_traits<It>::value_type T; T l = 0, r = std::accumulate(a, b, T(0)); size_t i = 0; while (a != b) { r -= *a; if (l == r) *out++ = i; l += *a; ++a; ++i; } }
template <typename T> void show(T* a, T* b) { for (; a != b; ++a) std::cout << *a << ' '; }
template <class It> auto big(It a, It b) { return *std::max_element(a, b); }
int main() {
    int d[] = {-7, 1, 5, 2, -4, 3, 0}; std::vector<size_t> at; eq(d, d + sizeof(d) / sizeof(d[0]), std::back_inserter(at)); for (size_t x : at) std::cout << x << ' '; std::cout << big(d, d + 7) << big(std::begin(d), std::end(d)) << '\n';
    std::unordered_map<int, int> n; for (size_t i = 0; i < at.size(); i++) n[i] += at[i]; for (size_t i = 0; i < 3; i++) std::cout << n[i] << (n.count(i) ? 'y' : 'n') << (n.find(i) != n.end()) << ' '; std::cout << '\n';
    std::deque<std::string> h; std::string s = "one"; h.push_front(s); s = "two"; h.push_front(s); for (const auto& x : h) std::cout << x << ','; std::cout << h.front() << h.size() << '\n';
    std::vector<int> v{3, 1, 2, 7, 5}; int p = 2; p = *++std::find(v.begin(), v.end(), p); std::cout << p << '\n';
}

// V75: iterators, pairs of them as parameters, std::copy, std::for_each, a constant vector, text from ?:.
#include <algorithm>
#include <iostream>
#include <iterator>
#include <numeric>
#include <vector>

const std::vector<int> primes = {2, 3, 5, 7, 11, 13};

struct Pt { int x; int y; };

template <typename It>
bool any_subset(int n, It begin, It end) {
    if (begin == end) return false;
    int total = 0;
    for (It i = begin; i != end; ++i) total += *i;
    if (total == n) return true;
    if (n > total) return false;
    --end;
    int d = n - *end;
    return (d > 0 && any_subset(d, begin, end)) || any_subset(n, begin, end);
}

std::vector<int> evens(const std::vector<int>& v) {
    std::vector<int> out;
    for (std::vector<int>::const_iterator it = v.begin(); it != v.end(); it++)
        if (*it % 2 == 0) out.push_back(*it);
    return out;
}

int pairs(const std::vector<int>& v) {
    int s = 0;
    auto it = v.cbegin();
    auto last = v.cend();
    while (it != last) {
        int a = *it++;
        if (it != last) { int b = *it++; s += a * b; }
        else s += a;
    }
    return s;
}

int main() {
    std::vector<int> v;
    for (int i = 0; i < 9; i++) v.push_back(i * i - 3);
    std::copy(v.begin(), v.end(), std::ostream_iterator<int>(std::cout, " "));
    std::cout << "\n";
    std::vector<int> e = evens(v);
    std::for_each(e.begin(), e.end(), [](int x) { std::cout << x << ","; });
    std::cout << "\n" << pairs(v) << " " << pairs(primes) << "\n";
    for (int n = 1; n < 8; n++) std::cout << n << (any_subset(n, primes.begin(), primes.end()) ? " yes" : " no") << "\n";
    std::vector<Pt> ps;
    ps.push_back({1, 2});
    ps.push_back({3, 4});
    int t = 0;
    for (auto p = ps.begin(); p != ps.end(); ++p) t += p->x * p->y;
    std::cout << t << " " << (v.end() - v.begin()) << (t > 3 ? " big" : " small") << std::endl;
    return 0;
}

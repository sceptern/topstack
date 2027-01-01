// V104: algorithms over a part of a vector, backwards, with functions and lambdas
#include <algorithm>
#include <functional>
#include <iostream>
#include <iterator>
#include <numeric>
#include <string>
#include <vector>
int twice(int x) { return 2 * x; }
int part1() {
    std::vector<int> v{5, 3, 9, 1, 7, 3}, w, z(6);
    std::copy(v.crbegin(), v.crend(), std::back_inserter(w));
    for (int x : w) std::cout << x << ' ';
    std::cout << '\n';
    std::cout << std::inner_product(v.begin(), v.end(), w.begin(), 0) << ' ' << std::accumulate(v.begin() + 1, v.end() - 1, 1, std::multiplies<int>()) << '\n';
    std::sort(w.begin(), w.end());
    auto it = std::upper_bound(w.begin(), w.end(), 3); auto lo = std::lower_bound(w.begin(), w.end(), 3);
    std::cout << (it - lo) << ' ' << (it - w.begin()) << ' ' << *it << '\n';
    if (std::find_if(v.begin(), v.end(), [](int x) { return x > 8; }) != v.end()) std::cout << "big\n";
    auto m = std::max_element(v.begin(), v.end(), [](int a, int b) { return a % 5 < b % 5; }); std::cout << *m << '\n';
    std::transform(v.begin(), v.end(), w.begin(), z.begin(), std::minus<int>());
    std::partial_sum(z.begin(), z.end(), z.begin());
    std::copy(z.begin(), z.begin() + 3, std::ostream_iterator<int>(std::cout, ",")); std::cout << '\n';
    std::rotate(v.begin(), v.begin() + 2, v.end()); std::reverse(v.begin() + 1, v.end()); std::replace(v.begin(), v.end(), 3, 33);
    std::transform(v.begin(), v.end(), v.begin(), twice);
    for (int x : v) std::cout << +x << ' '; char c = 'a'; std::cout << +c << '\n';
    std::cout << std::boolalpha << std::equal(v.begin(), v.end(), w.begin()) << std::is_sorted(w.begin() + 1, w.end()) << '\n';
    int arr[] = {4, 2, 8}; std::cout << *std::min_element(arr, arr + 3) << ' ' << std::accumulate(std::begin(arr), std::end(arr), 0) << '\n';
    return 0;
}
int main() { part1(); return 0; }

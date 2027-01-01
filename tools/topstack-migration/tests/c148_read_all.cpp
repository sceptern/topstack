// V104: istream_iterator, reduce, generic lambdas
#include <algorithm>
#include <iostream>
#include <iterator>
#include <numeric>
#include <sstream>
#include <string>
#include <vector>
int part1() {
    std::istringstream in("the big  brown fox"); std::vector<std::string> w; std::copy(std::istream_iterator<std::string>(in), std::istream_iterator<std::string>(), std::back_inserter(w));
    std::istringstream num("3 4 5"); std::vector<int> v{std::istream_iterator<int>(num), std::istream_iterator<int>()};
    std::reverse(w.begin(), w.end()); for (const auto& x : w) std::cout << x << ' '; std::cout << std::reduce(v.begin(), v.end(), 1, [](int a, int b) { return a * b; }) << ' ' << std::reduce(v.begin(), v.end()) << '\n';
    int weights[] = {1, 3, 1}; std::cout << std::inner_product(v.begin(), v.end(), weights, 0) << ' ' << std::count_if(v.begin() + 1, v.end(), [](auto x) { return x > 4; }) << '\n';
    auto it = std::find_if(v.begin(), v.end(), [](auto x) { return x == 4; }); if (it != v.end()) std::cout << *it << '\n';
    return 0;
}
int main() { part1(); return 0; }

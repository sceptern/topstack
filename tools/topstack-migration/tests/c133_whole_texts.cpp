// V102: pointers to vectors and texts as parameters, permutations of a text
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
static void add(std::vector<int>* v, int n) { if (n == 0) return; v->push_back(n); (*v)[0] += 1; add(v, n - 1); }
template <typename T> void bubble(std::vector<T> *nums, unsigned n) { if (n == 1) return; for (unsigned i = 0; i + 1 < n; i++) if ((*nums)[i] > (*nums)[i + 1]) std::swap((*nums)[i], (*nums)[i + 1]); bubble(nums, n - 1); }
static void grow(std::string* s) { *s += "x"; s->push_back('y'); }
int main() {
    std::vector<int> a; add(&a, 4); for (int x : a) std::cout << x << " "; bubble(&a, a.size()); for (int x : a) std::cout << x << " "; std::cout << "\n";
    std::string s = "abc"; grow(&s); std :: cout << s << "\n"; std::sort ( s.begin( ) , s.end( ) ); std::cout << s.substr( 0, 2 ) << "\n";
    std::string p = "acb"; do { std::cout << p << " "; } while (std::next_permutation(p.begin(), p.end())); std::cout << p << "\n";
    std::string w = "level"; std::cout << std::equal(w.begin(), w.begin() + w.size() / 2, w.rbegin()) << std::equal(s.begin(), s.end(), s.rbegin()) << *std::max_element(w.begin(), w.end()) << std::is_sorted(s.begin(), s.end()) << "\n";
    if (std::count(w.begin(), w.end(), 'l') == 2 && w.length() == 5) std::cout << "two\n"; std::string r(w.rbegin(), w.rend()); std::cout << (r == w) << "\n";
}

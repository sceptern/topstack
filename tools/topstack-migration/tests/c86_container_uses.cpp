// V100: everyday uses of vectors and strings (container_forms.py)
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
struct Poly { std::vector<int> axes; std::string to_string() const { return "P" + std::to_string(axes.size()); } };
static int total(std::vector<int> a) { a.push_back(100); std::sort(a.begin(), a.end()); int s = 0; for (int x : a) { s = s * 2 + x; } return s % 9973; }
static void show(const std::vector<int>& v) { for (int x : v) { std::cout << x << " "; } std::cout << "\n"; }
static void shout(int x) { std::cout << x << "!"; }
int main() {
    int raw[5] = {5, 3, 8, 1, 9};
    std::vector<int> v(raw, raw + 5);
    show(v);
    std::cout << total(v) << "\n"; show(v);
    v.insert(v.begin(), 42); v.insert(v.begin() + 2, v[1]); show(v);
    v.erase(v.begin() + 1); v.erase(v.end() - 1); show(v);
    std::vector<int> w; w = {4, 2, 6}; v.insert(v.end(), w.begin(), w.end()); show(v);
    std::vector<int> sq(v.size()); std::transform(v.begin(), v.end(), sq.begin(), [](int x) { return x * x; }); show(sq);
    int least = 1000; std::transform(v.begin(), v.end(), sq.begin(), [&least](int x) { least = std::min(least, x); return least; }); show(sq);
    std::vector<int> c; std::copy(v.begin(), v.end(), std::back_inserter(c)); std::sort(c.begin(), c.end());
    std::cout << std::binary_search(c.begin(), c.end(), 8) << std::binary_search(c.begin(), c.end(), 7) << "\n";
    std::vector<int> head; head = std::vector<int>(c.begin(), c.begin() + 3); show(head);
    head = std::vector<int>(head.begin(), head.begin() + 2); show(head); head = {}; show(head);
    std::erase_if(c, [](int x) { return x % 2 == 0; }); show(c);
    std::for_each(c.begin(), c.end(), shout); std::cout << "\n";
    auto z = std::vector<int>({7, 7, 1}); show(z);
    Poly p; p.axes = z; std::vector<int> all = p.axes; all.push_back(3); show(all); std::cout << p.to_string() << "\n";
    std::string s = "ab"; s.append(3, 'x'); s.append("yz"); std::string bar = std::string(4, '-'); std::cout << s << bar << "\n";
    int e = 0; for (const char& ch : s) { if (ch == 'x') { e++; } } std::cout << e << " " << s.find_first_of('x') << "\n";
    return 0;
}

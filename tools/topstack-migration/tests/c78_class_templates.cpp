// V95: a class template with its methods outside, used with two types; templates that share a name or print
#include <cstdlib>
#include <iostream>
#include <stack>
#include <string>
#include <vector>
template <typename T> class Line {
    std::stack<T> in, out;
public:
    Line() = default;
    void put(T x);
    const T& next() const;
    T take();
    bool empty() const;
};
template <typename U> static U twice(U x) { return x + x; }
template <typename T> void Line<T>::put(T x) {
    while (!out.empty()) { in.push(out.top()); out.pop(); }
    out.push(x);
    while (!in.empty()) { out.push(in.top()); in.pop(); }
}
template <typename T> const T& Line<T>::next() const { if (out.empty()) std::abort(); return out.top(); }
template <typename T> T Line<T>::take() { const T& x = Line::next(); out.pop(); return x; }
template <typename T> bool Line<T>::empty() const { return out.empty(); }
template <typename T> std::ostream& operator<<(std::ostream& o, const std::vector<T>& v) { for (std::size_t i = 0; i < v.size(); ++i) { o << v[i]; if (i + 1 < v.size()) o << ", "; } return o; }
int main() {
    Line<int> a; a.put(2); a.put(5); a.put(0);
    while (!a.empty()) std::cout << a.take() << " "; std::cout << "\n";
    Line<double> b; b.put(twice(1.25)); if (!b.empty()) std::cout << b.take() << "\n";
    std::vector<int> v = {1, 2, 3}; std::vector<double> w = {0.5, 1.5};
    std::cout << v << "\n" << w << "\n";
    return 0;
}

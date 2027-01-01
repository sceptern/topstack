// V104: references that are only read, methods that are const, enums in a vector
#include <iostream>
#include <string>
#include <vector>
struct V { double x, y; double dot(const V& o) { return x * o.x + y * o.y; } void scale(double k) { x *= k; y *= k; } double len() { return dot(*this); } };
double both(V& a, V& b) { return a.dot(b); }
void grow(std::vector<int>& v) { v.push_back(1); }
int total(std::vector<int>& v) { int s = 0; for (int& x : v) s += x; return s; }
int count(std::string& s, char& c) { int n = 0; for (std::size_t i = 0; i < s.size(); i++) if (s[i] == c) n++; return n; }
void twice(V& a) { a.scale(2); }
int part1() { V a{1, 2}, b{3, 4}; twice(a); std::vector<V> t{a, b}; std::cout << both(a, b) << ' ' << both(t[0], t[1]) << a.len() << '\n'; std::vector<int> v; grow(v); grow(v); std::string s = "banana"; char c = 'a'; std::cout << total(v) << count(s, c) << '\n';
    return 0;
}
int main() { part1(); return 0; }

// V102: functions whose stream is always std::cout
#include <iostream>
#include <vector>
struct T { int a, b, c; };
void one(std::ostream& out, const T& t) { out << '(' << t.a << ',' << t.b << ',' << t.c << ')'; }
void all(std::ostream& out, const std::vector<T>& v) { if (v.empty()) return; auto i = v.begin(); one(out, *i++); for (; i != v.end(); ++i) { out << ' '; one(out, *i); } out << "\n"; }
void line(int n, std::ostream& o) { for (int i = 0; i < n; i++) o << '-'; o << std::endl; }
int main() { std::vector<T> v{{1, 2, 3}, {4, 5, 6}}; all(std::cout, v); line(5, std::cout); one(std::cout, v[0]); std::cout << "\n"; }

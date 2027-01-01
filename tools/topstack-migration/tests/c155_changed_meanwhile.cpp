#include <algorithm>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>
struct P { int x; int y; };
struct Box { std::vector<int> d; std::string n; int sum(std::vector<int> v) { d.push_back(9); int s = 0; for (int x : v) s += x; return s; } int own() { return sum(d); } void name(const std::string& s) { n += "!"; std::cout << s << ' '; } void self() { name(n); } };
std::vector<int> shared = {1, 2, 3}; std::string last = "one"; std::map<std::string, int> price = {{"a", 1}, {"b", 2}}; std::vector<std::string> names = {"x", "y"}; P p{1, 2}; std::set<int> odd = {1, 3};
void grow() { shared.push_back(7); last += "+"; price["c"] = 5; names[0] = "z"; p.x = 50; odd.insert(5); }
int total(std::vector<int> v) { grow(); int s = 0; for (int x : v) s = s * 3 + x; return s; }
int both(std::vector<int> a, std::vector<int>& b) { b[0] = 8; return a[0]; }
void byval(std::string s) { grow(); std::cout << s << ' '; }
void byref(const std::string& s) { grow(); std::cout << s << ' '; }
void refvec(const std::vector<int>& v) { grow(); std::cout << v.size() << ' '; }
void mapval(std::map<std::string, int> m) { grow(); std::cout << m.size() << ' '; }
void mapref(const std::map<std::string, int>& m) { grow(); std::cout << m.size() << ' '; }
void setval(std::set<int> m) { grow(); std::cout << m.size() << ' '; }
void namesval(std::vector<std::string> v) { grow(); std::cout << v[0] << ' '; }
void structval(P q) { grow(); std::cout << q.x << ' '; }
void structref(const P& q) { p.x = 60; std::cout << q.x << ' '; }
void elem(int e) { shared[0] = 11; std::cout << e << ' '; }
void elemref(const int& e) { shared[0] = 12; std::cout << e << ' '; }
int main() {
    std::cout << total(shared) << ' '; std::vector<int> l{4, 5}; std::cout << both(l, l) << ' '; byval(last); byref(last); refvec(shared); namesval(names); names[0] = "x"; namesval(names); mapval(price); price.erase("c"); mapval(price); price.erase("c"); mapref(price); setval(odd); odd.erase(5); setval(odd);
    p.x = 1; structval(p); p.x = 1; structref(p); elem(shared[0]); elemref(shared[0]); std::cout << '\n';
    Box b; b.d = {1, 2}; b.n = "box"; std::cout << b.own() << ' ' << b.own() << ' '; b.self(); b.self(); std::cout << b.n << '\n';
    std::vector<int> c = shared; shared.push_back(1); std::cout << c.size() << shared.size() << '\n'; std::string t = last; last += "?"; std::cout << t << last << '\n';
}

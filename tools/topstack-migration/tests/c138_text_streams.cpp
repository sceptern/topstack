// V104: a text read through a std::istringstream: lines, words, numbers, its states
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
std::vector<std::string> split(const std::string& s, char d) { std::vector<std::string> r; std::stringstream ss(s); std::string item; while (std::getline(ss, item, d)) { r.push_back(item); } return r; }
struct P { std::string name; int age; double h; };
P parse(const std::string& l) { std::istringstream in(l); P p; in >> p.name >> p.age >> p.h; if (in.fail()) p.age = -1; return p; }
int part1() {
    for (const auto& x : split("a,,b c,d", ',')) std::cout << '[' << x << ']'; std::cout << split("", ',').size() << split("x,", ',').size() << '\n';
    P p = parse("ann 41 1.75"), q = parse("bob x"); std::cout << p.name << p.age << ' ' << p.h << ' ' << q.name << q.age << '\n';
    std::istringstream n("3 -4 99999999999 5"); int x = 7; while (n >> x) std::cout << x << ' '; std::cout << x << n.eof() << n.fail() << '\n'; n.clear(); if (n >> x) std::cout << x << n.eof() << '\n';
    std::string text = "l1\nl2 z\n\nl4"; std::istringstream t(text); std::string line; int k = 0; while (getline(t, line)) { k++; std::istringstream w(line); std::string a, b; if (w >> a >> b) std::cout << a << '+' << b << '\n'; else std::cout << k << line.size() << t.eof() << '\n'; }
    std::istringstream c("a 1 b2"); char ch; int v; while (c >> ch >> v) std::cout << ch << v << ';'; std::cout << '\n';
    std::istringstream e("1.5 abc"); double d; e >> d; std::cout << d; e >> d; std::cout << d << !e << '\n';
    return 0;
}
int main() { part1(); return 0; }

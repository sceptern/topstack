// V102: structs inside structs: element to element, sorted, in a map
#include <algorithm>
#include <iostream>
#include <map>
#include <string>
#include <vector>
struct Date { int y = 0, m = 0; std::string who; };
struct Emp { std::string name; Date hired; int k = 1; Date left{}; };
struct Pt { double x, y; double len() const { return x * x + y * y; } void move(double d) { x += d; } };
struct Seg { Pt a, b; };
struct Item { std::string n; int q = 0; };
static int age(const Date& d) { return 2030 - d.y; }
static void bump(Date& d) { d.y++; }
static bool older(const Emp& a, const Emp& b) { return a.hired.y != b.hired.y ? a.hired.y < b.hired.y : a.name < b.name; }
int main() {
    std::vector<Emp> v; v.push_back({"ann", {2020, 1, "x"}, 3}); Emp e; e.name = "bob"; e.hired.y = 2019; e.hired.who = "me"; v.push_back(e); v.push_back({"cy", {2020}}); Date d = v[0].hired; d.y = 2001; v.push_back({"di", d, 4, v[0].hired});
    std::sort(v.begin(), v.end(), older); for (const auto& x : v) std::cout << x.name << x.hired.y << x.hired.m << x.hired.who << x.k << x.left.y << x.left.who << age(x.hired) << "\n";
    v[0].hired = v[1].hired; v[1].hired = {7, 8, v[1].name}; v[2].hired = v[2].hired; std::swap(v[0], v[3]); v[1].left = Date{}; for (auto x : v) std::cout << x.name << x.hired.y << x.hired.m << x.hired.who << x.left.y << "\n";
    std::vector<Seg> s(2); s[0].a = {1, 2}; s[0].b = Pt{3, 4}; s[1] = s[0]; s[1].a.x = 9; for (auto& t : s) std::cout << t.a.len() + t.b.len() << " " << t.a.x << "\n";
    std::map<std::string, Item> m; m["p"].q = 4; m["o"] = Item{"oo", 2}; m["p"].n = "pp"; Item z = m["zz"]; z.q = 8; m["a"] = z; m.erase("zz"); for (const auto& [k, i] : m) std::cout << k << i.n << i.q << " "; if (m.count("o") && m["o"].q == 2) std::cout << "two\n";
    auto it = m.find("p"); if (it != m.end()) { it->second.q *= 5; std::cout << it->second.q << it->first << "\n"; }
}

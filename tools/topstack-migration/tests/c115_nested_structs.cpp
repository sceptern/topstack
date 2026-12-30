// V102: structs inside the structs a vector holds; chained choices
#include <iostream>
#include <string>
#include <vector>
struct Point { double x; double y; };
struct Line { Point a; Point b; int id; };
struct Date { int y, m, d; };
struct Emp { std::string name; Date hired; double pay; };
static double len2(const Line& l) { double dx = l.a.x - l.b.x, dy = l.a.y - l.b.y; return dx * dx + dy * dy; }
static bool before(const Date& a, const Date& b) { return a.y != b.y ? a.y < b.y : a.m != b.m ? a.m < b.m : a.d < b.d; }
int main() {
    std::vector<Line> v; v.push_back({{0, 0}, {3, 4}, 1}); Point p{1, 1}; Line l; l.a = p; l.b = {2, 5}; l.id = 2; v.push_back(l);
    for (const auto& x : v) std::cout << x.id << " " << len2(x) << " " << x.a.x << "\n";
    std::vector<Emp> es = {{"ann", {2020, 1, 2}, 10.5}, {"bob", {2019, 5, 6}, 20}}; Emp first = es[0]; for (const Emp& e : es) if (before(e.hired, first.hired)) first = e; std::cout << first.name << " " << first.hired.y << "\n";
    Date d = es[0].hired; d.y++; es[1].hired = d; std::cout << es[1].hired.y << es[0].hired.y << "\n";
}

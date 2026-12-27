// V95: constant tables of structs
#include <iostream>
#include <string>
struct Unit { std::string name; double size; };
struct Date { int y, m; };
static const Unit units[] = {{"point", 28.35}, {"line", 0.5}, {"pica", 6}};
const Date days[] = {{1, 2}, {3, 4}};
static int year(const Date& d) { return d.y * 10 + d.m; }
double total() { double t = 0; for (const Unit& u : units) t += u.size; return t; }
int main() { for (const Date& d : days) std::cout << year(d) << "\n"; std::cout << units[1].name << " " << total() << "\n"; Date a[2] = {{5, 6}, {7, 8}}; int s = 0; for (int i = 0; i < 2; i++) s += year(a[i]); std::cout << s << "\n"; return 0; }

#include "geo.h"
#include <cstdio>
#include <iostream>
struct Mine { int n = 3; };
int other();
int main() {
    geo::Canvas c(3, 4); int w = 0; std::string t = "title"; c.Draw(t, &w);
    std::vector<std::string> out; int k = geo::Words("a bc def", &out); int n = 6; bool e = geo::Even(n);
    geo::Log* l = geo::MakeLog(7); int lines = l->lines; geo::FreeLog(l); geo::Log* m = new geo::Log; geo::FreeLog(m);
    std::cout << w << " " << k << out[2] << n << e << lines << c.Total() << c.Names({0})[0] << geo::history.size() << other() << std::endl;
}

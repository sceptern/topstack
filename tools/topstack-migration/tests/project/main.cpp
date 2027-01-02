#include "geo.h"
#include <cstdio>
#include <iostream>
struct Mine { int n = 3; };
int other();
namespace late { extern bool take(const std::string& from, std::string& to, std::vector<int>& seen); extern int calls; }      // V106: declared here only
static int used(const std::string& s) { std::string t; std::vector<int> v; bool b = late::take(s, t, v); return static_cast<int>(t.size() + v.size()) + b; }
int main() {
    geo::Canvas c(3, 4); int w = 0; std::string t = "title"; c.Draw(t, &w);
    std::vector<std::string> out; int k = geo::Words("a bc def", &out); int n = 6; bool e = geo::Even(n);
    geo::Log* l = geo::MakeLog(7); int lines = l->lines; geo::FreeLog(l); geo::Log* m = new geo::Log; geo::FreeLog(m);
    std::cout << w << " " << k << out[2] << n << e << lines << c.Total() << c.Names({0})[0] << geo::history.size() << other() << used("abc") << late::calls << std::endl;
}

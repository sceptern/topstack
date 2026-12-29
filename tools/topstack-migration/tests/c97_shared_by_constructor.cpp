// V100: a constructor and a method store copies of texts
#include <algorithm>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <string>
#include <vector>

namespace u4 {
struct P{ std::string name; std::vector<std::string> tags; P(const std::string& n): name(n) {} void tag(const std::string& t){ tags.push_back(t); } }; static P make(int i){ P p("p"); p.name += std::to_string(i); p.tag(p.name); p.name += "x"; return p; } static void run(){ P a=make(1), b=a; b.name += "b"; b.tags[0] += "B"; b.tag("c"); std::cout << a.name << a.tags[0] << a.tags.size() << b.name << b.tags[0] << b.tags[1] << "\n"; a = b; a.name[0]=65; std::cout << a.name << b.name << "\n"; }
}
int main() {
    u4::run();
}

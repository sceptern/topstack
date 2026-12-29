// V100: the text of a struct, printed with a width
#include <algorithm>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <string>
#include <vector>

namespace s8 {
struct C{ std::string color, shape; int n; }; static std::string show(const C& c){ std::string s = c.color + " " + c.shape; if (c.n>1) s += "s"; return s; } static void run(){ std::vector<C> v={{"red","oval",1},{"green","box",2}}; for(int i=0;i<3;i++) for (auto& c: v) { std::cout << std::left << std::setw(12) << show(c) << std::right << std::setw(3) << c.n << "\n"; c.n++; } }
}
int main() {
    s8::run();
}

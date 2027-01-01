// V105: a control letter named by its number, and a library's double given to what a constructor became.
#include <cmath>
#include <iostream>
#include <string>
#include <vector>
class Ratio { public: Ratio(long a, unsigned long b) : top(a), low(b) {} long top; unsigned long low; };
static Ratio near(double x) { if (x < 0) { return Ratio(0, 1); } return Ratio(std::round(x), 1); }
int main() {
    std::vector<std::string> v;
    v.push_back("\u001B[0mred\\u001B");
    v.push_back("caf\u00e9s \U0001F600");
    Ratio r = near(2.6);
    std::cout << v[0] << v[1] << r.top << r.low << "\n";
}

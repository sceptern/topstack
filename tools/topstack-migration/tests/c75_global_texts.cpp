// V95: global and static texts, one of them changed
#include <iostream>
#include <string>
const std::string letters = "abc";
static const std::string names[] = {"zero", "one", "two"};
std::string title = "T";
const std::string& name(int i) { static const std::string none = "none"; if (i < 0 || i > 2) return none; return names[i]; }
int main() { for (int i = -1; i < 4; i++) std::cout << name(i) << letters << "\n"; for (const std::string& n : names) std::cout << n << title << "\n"; title += "x"; std::cout << title << "\n"; return 0; }

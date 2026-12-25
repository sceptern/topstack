// V78: what std::cin's state is after a read that fails
#include <iostream>
#include <string>
#include <vector>
int main() {
    std::vector<int> a; std::string w, line; int n = 0; char c = '?';
    while (!std::cin.eof()) { std::cin >> w; if (std::cin.fail()) { std::cout << "fail\n"; break; } std::cout << "[" << w << "]\n"; n++; if (n > 3) break; }
    if (!std::cin) { std::cin.clear(); std::cout << "cleared\n"; }
    std::cin >> c; std::getline(std::cin, line);
    std::cout << n << c << line << (std::cin.eof() ? " eof" : " more") << (std::cin.good() ? " good" : " bad") << "\n";
    for (int i = 0; i < n; i++) a.push_back(i);
    std::cout << a.size() << "\n";
}

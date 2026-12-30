// V101: a map never moves its entries, so a reference or an iterator into it stays good while it grows
#include <algorithm>
#include <cstdio>
#include <iostream>
#include <map>
#include <set>
#include <string>

namespace t_ref {
static void run() {
std::map<int,int> m; for (int i = 0; i < 9; i++) { m[100 - i * 7] = i + 1; } int& r = m[50]; m[1] = 5; r = 77; m[0] = 3; r += 2; for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_refs {
static void run() {
std::map<std::string,std::string> m; m["k"] = "a long text that is not kept inside the string"; std::string& r = m["k"]; m["a"] = "b"; r += "!"; for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_it {
static void run() {
std::map<int,int> m; for (int i = 0; i < 9; i++) { m[100 - i * 7] = i + 1; } auto it = m.find(51); m[2] = 9; it->second = 1000; auto j = m.begin(); m[-5] = 1; std::cout << j->first << '\n'; for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_loopadd {
static void run() {
std::map<int,int> m; for (int i = 0; i < 9; i++) { m[100 - i * 7] = i + 1; } for (auto& p : m) { if (p.first < 120) m[p.first + 40] = p.second; } for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

int main() {
    t_ref::run();
    t_refs::run();
    t_it::run();
    t_loopadd::run();
}

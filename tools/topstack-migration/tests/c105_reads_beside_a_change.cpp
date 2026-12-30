// V101: `m[a] + m[b]` may add two entries, and the table that takes a map's place moves what it holds: each is read as a copy
#include <algorithm>
#include <cstdio>
#include <iostream>
#include <map>
#include <set>
#include <string>

namespace t_sum {
static void run() {
std::map<int,int> m; for (int i = 0; i < 9; i++) { m[100 - i * 7] = i + 1; } for (int i = 0; i < 40; i++) { int s = m[60 - i] + m[i * 3 - 50]; std::cout << s << ' '; } for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_min {
static void run() {
std::map<int,int> m; for (int i = 0; i < 9; i++) { m[100 - i * 7] = i + 1; } for (int i = 0; i < 40; i++) { std::cout << std::max(m[60 - i], m[i * 3 - 50]) << ' '; } for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_stale {
static void run() {
std::map<std::string,std::string> m; m["z"] = "last"; std::string t = m["z"] + m["a"]; std::string v = m["b"] + m["z"] + m["0"]; std::cout << t << v << '\n'; for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_emp {
static void run() {
std::map<std::string,std::string> m; m["k"] = "a long text that is not kept inside the string"; for (int i = 0; i < 9; i++) { m.emplace(std::string(1, (char)('j' - i)), m["k"]); } for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_strs {
static void run() {
std::map<std::string,std::string> m; m["k"] = "a long text that is not kept inside the string"; for (int i = 0; i < 9; i++) { m[std::string(1, (char)('j' - i))] = m["k"]; } for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_key2 {
static void run() {
std::map<std::string,std::string> m; m["k"] = "a long text that is not kept inside the string"; m[m["k"]] = "x"; m["b"] = m[m["k"]]; for (auto& p : m) std::cout << p.first << "=" << p.second << " "; std::cout << "\n";
}
}

namespace t_setk {
static void run() {
std::set<std::string> m; m.insert("a long text that is not kept inside the string"); for (int i = 0; i < 6; i++) { m.insert(*m.begin()); m.insert(*m.begin() + "a"); } for (auto& x : m) std::cout << x << '\n';
}
}

int main() {
    t_sum::run();
    t_min::run();
    t_stale::run();
    t_emp::run();
    t_strs::run();
    t_key2::run();
    t_setk::run();
}

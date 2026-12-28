// V97: one string goes to a file: the others still change
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
struct Person { std::string name; int age = 0; };
static std::string greet(const std::string& who) { return "hello " + who; }
static int count(const std::string& s, char c) { int n = 0; for (std::size_t i = 0; i < s.size(); i++) { if (s[i] == c) n++; } return n; }
static bool load(const std::string& file, std::string& out) { std::ifstream in(file); if (!in) return false; std::string line; while (std::getline(in, line)) { out += line; } return true; }
int main() {
    Person p; p.name = "ann"; p.age = 3;
    std::string g = greet(p.name);
    std::cout << g << " " << count(g, 'l') << "\n";
    std::string text;
    if (!load("no_such_file", text)) std::cout << "no file\n";
    std::vector<std::string> all;
    all.push_back("x"); all.push_back(greet("bob"));
    for (std::size_t i = 0; i < all.size(); i++) std::cout << all[i] << "\n";
    std::cout << text.size() << "\n";
    return 0;
}

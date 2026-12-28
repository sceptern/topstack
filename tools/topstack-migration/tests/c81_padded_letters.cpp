// V97: std::setw pads a text, not its letters one by one; loops whose letter is only read
#include <iomanip>
#include <iostream>
#include <string>
static int vowels(std::string w) { int n = 0; for (auto& c : w) { if (c == 'a' || c == 'e') n++; } return n; }
static std::string twice(const std::string& w) { std::string r; for (auto&& c : w) { r += c; r += c; } return r; }
int main() {
    std::string s; s.push_back('a'); s.push_back('b');
    std::cout << std::setw(5) << s << "|" << std::left << std::setw(6) << s << "|\n";
    std::cout << vowels(s) << " " << twice(s) << "\n";
    return 0;
}

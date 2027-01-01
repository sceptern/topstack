#include <iostream>
#include <map>
#include <string>
#include <vector>
#include <algorithm>
std::map<std::string, int> stock; std::vector<std::string> log_lines; const std::string SEP = ", "; const std::vector<std::string> UNITS = {"zero", "one", "two", "three"}; static std::string last; int calls = 0;
const std::string alphabet = "abcdefghijklmnopqrstuvwxyz";
void note(const std::string& s) { log_lines.push_back(s); last = s; }
void add(const std::string& k, int n) { calls++; stock[k] += n; note(k + SEP + UNITS[n]); }
int total() { int s = 0; for (const auto& [k, v] : stock) s += v; return s; }
int depth(int n) { if (n == 0) return static_cast<int>(log_lines.size()); note(UNITS[n % 4]); return depth(n - 1); }
char shift(char c, int k) { size_t p = alphabet.find(c); return p == std::string::npos ? c : alphabet[(p + k) % 26]; }
std::string caesar(const std::string& s) { std::string r; for (char c : s) r += shift(c, 3); return r; }
char pick(int i);
void row() { std::vector<char> v(4, 46); for (int i = 0; i < 4; i++) v[i] = i > 1 ? pick(i) : 45; for (char c : v) std::cout << c; std::cout << pick(3); std::string t; for (int i = 0; i < 5; i++) t += i == 2 ? 120 : 111; for (int i = 0; i < 4; i++) t += (i == 2 ? pick(1) : pick(2)); std::cout << t << std::endl; }
int main() { row(); add("bolt", 2); add("nut", 3); add("bolt", 1); std::cout << total() << ' ' << depth(3) << ' ' << last << ' ' << calls << '\n'; for (const auto& s : log_lines) std::cout << s << '\n'; std::cout << caesar("xyz abc") << '\n'; }
char pick(int i) { return i % 2 ? 'a' : 'b'; }

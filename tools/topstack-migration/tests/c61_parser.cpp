#include <algorithm>
#include <cstdio>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <queue>
#include <set>
#include <sstream>
#include <stack>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>
using namespace std;
class Parser { string s; size_t p = 0; int num() { int v = 0; while (p < s.size() && isdigit(s[p])) v = v * 10 + (s[p++] - '0'); return v; } int factor() { if (p < s.size() && s[p] == '(') { p++; int v = expr(); p++; return v; } return num(); } int term() { int v = factor(); while (p < s.size() && s[p] == '*') { p++; v *= factor(); } return v; } int expr() { int v = term(); while (p < s.size() && s[p] == '+') { p++; v += term(); } return v; } public: Parser(const string& t) : s(t) {} int parse() { return expr(); } };
int main() { cout << Parser("2+3*(4+1)").parse() << endl; }

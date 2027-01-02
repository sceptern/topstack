#include "geo.h"
int other() { struct Impl { std::string s = "other"; int a = 1; int get() { return a + (int)s.size(); } }; Impl* i = new Impl(); int r = i->get(); delete i; return r; }
namespace late { int calls = 0; bool take(const std::string& from, std::string& to, std::vector<int>& seen) { for (char c : from) { to += c; to += c; seen.push_back(c); } calls++; return !seen.empty(); } }

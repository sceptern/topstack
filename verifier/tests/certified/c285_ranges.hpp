#pragma once
#include <string>
#include <vector>
inline int sum(const std::vector<int>& v) { int s = 0; for (int x : v) s += x; return s; }
inline bool before(const std::string& a, const std::string& b) { return a < b; }

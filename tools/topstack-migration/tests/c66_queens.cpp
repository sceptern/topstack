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
int solve(int r, int n, vector<int>& c) { if (r == n) return 1; int t = 0; for (int i = 0; i < n; i++) { bool ok = true; for (int k = 0; k < r; k++) if (c[k] == i || abs(c[k] - i) == r - k) { ok = false; break; } if (ok) { c[r] = i; t += solve(r + 1, n, c); } } return t; }
int main() { vector<int> c(6); cout << solve(0, 6, c) << endl; }

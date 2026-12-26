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
struct Event { int time; string what; bool operator<(const Event& o) const { return time > o.time; } };
int main() { priority_queue<Event> q; q.push({5, "five"}); q.push({1, "one"}); q.push({3, "three"}); while (!q.empty()) { Event e = q.top(); q.pop(); cout << e.time << " " << e.what << endl; } }

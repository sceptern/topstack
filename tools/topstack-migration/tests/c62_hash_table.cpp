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
class Table { struct Entry { int key, value; Entry* next; }; vector<Entry*> b; public: Table(int n) : b(n, nullptr) {} ~Table() { for (Entry* e : b) while (e) { Entry* t = e->next; delete e; e = t; } } void put(int k, int v) { int i = k % b.size(); for (Entry* e = b[i]; e; e = e->next) if (e->key == k) { e->value = v; return; } b[i] = new Entry{k, v, b[i]}; } int get(int k) const { for (Entry* e = b[k % b.size()]; e; e = e->next) if (e->key == k) return e->value; return -1; } };
int main() { Table t(7); for (int i = 0; i < 20; i++) t.put(i, i * i); cout << t.get(13) << " " << t.get(99) << endl; }

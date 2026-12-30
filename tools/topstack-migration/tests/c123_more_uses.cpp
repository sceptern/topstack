// V102: more uses of vectors, maps and sets
#include <iostream>
#include <vector>
#include <string>
#include <map>
#include <set>
#include <unordered_map>
#include <algorithm>
#include <cmath>
#include <numeric>
#include <iomanip>
using namespace std;
int partition(vector<int>& a, int lo, int hi) { int p = a[hi], i = lo - 1; for (int j = lo; j < hi; j++) if (a[j] <= p) swap(a[++i], a[j]); swap(a[i + 1], a[hi]); return i + 1; }
void quick(vector<int>& a, int lo, int hi) { if (lo < hi) { int p = partition(a, lo, hi); quick(a, lo, p - 1); quick(a, p + 1, hi); } }
void merge(vector<int>& a, int l, int m, int r) { vector<int> L(a.begin() + l, a.begin() + m + 1), R(a.begin() + m + 1, a.begin() + r + 1); size_t i = 0, j = 0; int k = l; while (i < L.size() && j < R.size()) a[k++] = L[i] <= R[j] ? L[i++] : R[j++]; while (i < L.size()) a[k++] = L[i++]; while (j < R.size()) a[k++] = R[j++]; }
void msort(vector<int>& a, int l, int r) { if (l >= r) return; int m = l + (r - l) / 2; msort(a, l, m); msort(a, m + 1, r); merge(a, l, m, r); }
int bsearch(const vector<int>& a, int x) { int lo = 0, hi = a.size() - 1; while (lo <= hi) { int m = (lo + hi) / 2; if (a[m] == x) return m; if (a[m] < x) lo = m + 1; else hi = m - 1; } return -1; }
double mean(const vector<double>& v) { return v.empty() ? 0 : accumulate(v.begin(), v.end(), 0.0) / v.size(); }
template <class T> void show(const vector<T>& v, const string& name) { cout << name << ": "; for (auto& x : v) cout << x << ' '; cout << endl; }
int main() {
    vector<int> a{5, 3, 8, 1, 9, 2}; quick(a, 0, a.size() - 1); show(a, "quick"); vector<int> b{5, 3, 8, 1, 9, 2}; msort(b, 0, b.size() - 1); show(b, "merge");
    cout << bsearch(a, 8) << " " << bsearch(a, 7) << endl; vector<double> d{1, 2, 3.5}; cout << fixed << setprecision(3) << mean(d) << endl;
    unordered_map<string, int> age; age["bob"] = 42; age["al"] = 7; if (age.find("bob") != age.end()) cout << age["bob"] << endl; cout << age.count("zed") << endl;
    set<int> s; for (int x : b) s.insert(x % 4); for (int x : s) cout << x << ","; cout << "\n"; }

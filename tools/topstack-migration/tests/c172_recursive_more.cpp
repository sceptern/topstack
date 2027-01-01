// V105: more recursive functions with vectors: results in rows, vectors changed for the caller, one that changes places with another (stays).
#include <cstdio>
#include <string>
#include <utility>
#include <vector>
typedef std::vector<int> V;
std::vector<V> perms(V left) { std::vector<V> all; if (left.empty()) { all.push_back(V()); return all; }
    for (size_t i = 0; i < left.size(); i++) { V rest; for (size_t j = 0; j < left.size(); j++) if (j != i) rest.push_back(left[j]); for (V p : perms(rest)) { p.insert(p.begin(), left[i]); all.push_back(p); } } return all; }
int pick(V items, int room, int depth) { int best = 0; for (int x : items) { if (x > room) continue; V rest; for (int y : items) if (y != x) rest.push_back(y); int k = x + pick(rest, room - x, depth + 1); if (k > best) best = k; } return best; }
void quick(V& v) { if (v.size() < 2) return; int p = v[0]; V lo, same, hi; for (int x : v) { if (x < p) lo.push_back(x); else if (x == p) same.push_back(x); else hi.push_back(x); } quick(lo); quick(hi); v.clear(); for (int x : lo) v.push_back(x); for (int x : same) v.push_back(x); for (int x : hi) v.push_back(x); }
struct Item { std::string name; int w; };
int names(std::vector<Item> v, std::string sofar) { if (v.empty()) { printf("%s ", sofar.c_str()); return 1; } int n = 0; std::vector<Item> rest; for (size_t i = 1; i < v.size(); i++) rest.push_back(v[i]); n += names(rest, sofar); if (!rest.empty()) rest[0].w++; n += names(rest, sofar + v[0].name); return n + v[0].w; }
long tree(int n, V& path, long s) { if (n == 0) { for (int x : path) s = s * 3 + x; return s; } V mine; for (int i = 0; i < 2; i++) { mine.push_back(i * n); path.push_back(i); s = tree(n - 1, path, s) + (int)mine.size(); path.pop_back(); } for (int m : mine) s += m; return s; }
int swapped(int n, V& a, V& b) { if (n == 0) return a.empty() ? -1 : a[0]; a.push_back(n); int r = swapped(n - 1, b, a); return r * 2 + (int)a.size(); }
int main() {
    for (const V& p : perms({1, 2, 3})) { for (int x : p) printf("%d", x); printf(" "); }
    printf("%d\n", pick({5, 9, 4, 7}, 17, 0)); V v = {4, 1, 7, 4, 9, 2}; quick(v); for (int x : v) printf("%d ", x);
    V path; printf("%ld %d\n", tree(4, path, 1), (int)path.size()); V a = {3}, b; int z = swapped(5, a, b); printf("%d %d %d\n", z, (int)a.size(), (int)b.size());
    printf("%d\n", names({{"a", 1}, {"b", 2}, {"c", 3}, {"d", 4}}, ">"));
}

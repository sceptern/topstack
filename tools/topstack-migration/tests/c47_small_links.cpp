// V78: a tree that is only built and read: its nodes come from make and link with OptRef16
#include <iostream>
struct T { int v; T* l; T* r; };
T* build(int lo, int hi) { if (lo > hi) return nullptr; int m = lo + (hi - lo) / 2; T* n = new T{m, build(lo, m - 1), build(m + 1, hi)}; return n; }
long sum(T* t) { if (t == nullptr) return 0; return t->v + sum(t->l) + sum(t->r); }
int depth(T* t) { if (!t) return 0; int a = depth(t->l), b = depth(t->r); return 1 + (a > b ? a : b); }
int main() { T* t = build(1, 200); long s = 0; for (int i = 0; i < 2; i++) s += sum(t); std::cout << s << " " << depth(t) << std::endl; }

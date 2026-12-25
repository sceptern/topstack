// V78: nodes held by unique_ptr or shared_ptr
#include <iostream>
#include <memory>
struct T { int k; std::shared_ptr<T> l, r; T(int x) : k(x) {} };
std::shared_ptr<T> ins(std::shared_ptr<T> t, int k) { if (!t) return std::make_shared<T>(k); if (k < t->k) t->l = ins(t->l, k); else t->r = ins(t->r, k); return t; }
int sum(std::shared_ptr<T> t) { return t ? t->k + sum(t->l) + sum(t->r) : 0; }
int main() { std::shared_ptr<T> t; for (int x : {5, 2, 8, 1}) t = ins(t, x); std::cout << sum(t) << std::endl; std::shared_ptr<T> q = t->l; if (q != nullptr) std::cout << q->k << std::endl; }

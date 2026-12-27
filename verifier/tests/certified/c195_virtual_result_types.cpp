// V91: void, bool, pointer, double and long long results
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Node { int v = 0; };
struct Op { long long total = 0; double scale = 1.5; bool on = true; Node* last = nullptr;
  virtual void add(int v) { total = total + v; }
  virtual bool big() const { return total > 100; }
  virtual Node* keep(Node* n) { last = n; return n; }
  virtual double mean(double by) const { return scale * by; }
  virtual long long get() const { return total; } };
struct Twice : Op { unsigned n = 0u; void add(int v) override { total = total + 2 * v; n = n + 1u; } bool big() const override { return total > 10; } Node* keep(Node*) override { return last; } double mean(double by) const override { return by + scale; } };
}
void topstack_main() { topstack::Scope s;
  Twice* w = topstack::make<Twice>(); if (!w) return; Op* o = topstack::make<Op>(); if (!o) return; Node* n = topstack::make<Node>(Node{5}); if (!n) return;
  Op* p = w; p->add(6); bool b1 = p->big(); Node* g = p->keep(n); double d1 = p->mean(2.0); long long l1 = p->get();
  p = o; p->add(6); bool b2 = p->big(); Node* h = p->keep(n); double d2 = p->mean(2.0); long long l2 = p->get();
  int x = 0; if (g != nullptr) { x = 1; } if (h != nullptr) { x = x + h->v; } int i1 = 0; int i2 = 0; if (b1) { i1 = 1; } if (b2) { i2 = 1; }
  std::printf("%d %d %d %.3f %.3f %lld %lld\n", i1, i2, x, d1, d2, l1, l2); }
int main() { topstack_main(); return 0; }

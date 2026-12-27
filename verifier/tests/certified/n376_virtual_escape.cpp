// V91: one override returns an object of its own Scope, untested
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
// UNSAFE: one override returns an object of a Scope that has ended. Must be refused.
namespace {
struct Node { int v = 0; };
struct Source { int id = 0; virtual Node* get(Node* n) const { return n; } };
struct Bad : Source { Node* get(Node*) const override { topstack::Scope mine; Node* m = topstack::make<Node>(Node{0}); return m; } };
}
void topstack_main() {
    topstack::Scope s;
    Node* n = topstack::make<Node>(Node{0}); if (!n) return;
    Bad* b = topstack::make<Bad>(); if (!b) return;
    const Source* src = b;
    Node* g = src->get(n);
    if (!g) return;
    int x = g->v;
    std::printf("%d\n", x);
}
int main() { topstack_main(); return 0; }

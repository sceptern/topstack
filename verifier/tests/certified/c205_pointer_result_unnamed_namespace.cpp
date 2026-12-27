// V91: a function that returns a pointer to a struct of an unnamed namespace
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
namespace {
struct Node { int v = 0; };
Node* pick(Node* a, int k) { if (k > 0) { return a; } return nullptr; }
}
void topstack_main() { topstack::Scope s; Node* n = topstack::make<Node>(Node{3}); if (!n) return; Node* g = pick(n, 1); if (!g) return; int x = g->v; std::printf("%d\n", x); }
int main() { topstack_main(); return 0; }

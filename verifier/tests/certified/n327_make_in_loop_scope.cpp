// V77: made in the loop's Scope, linked to a list that outlives it.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/scratch.hpp>
struct Node { int v = 0; Node* l = nullptr; Node* r = nullptr; };
static Node* fresh(int v, Node* next) { Node* n = topstack::make<Node>(Node{v, next, nullptr}); if (!n) std::abort(); return n; }
void topstack_main() { topstack::Scope s; Node* t = nullptr; int i = 0; while (i < 3) { topstack::Scope in; t = fresh(i, t); i = i + 1; } if (t != nullptr) { int v = t->v; std::printf("%d", v); } }
int main() { topstack_main(); }

// V77: make in a recursive function that opens no Scope: the object is on the stack of the caller's Scope.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/grow_buf.hpp>
struct Node { int v = 0; Node* l = nullptr; Node* r = nullptr; };
static Node* insert(Node* t, int v) { if (t == nullptr) { Node* n = topstack::make<Node>(Node{v, nullptr, nullptr}); if (!n) std::abort(); return n; }
 if (v < t->v) { Node* a = insert(t->l, v); t->l = a; } else { Node* b = insert(t->r, v); t->r = b; } return t; }
static int sum(Node* t) { if (t == nullptr) { return 0; } return t->v + sum(t->l) + sum(t->r); }
void topstack_main(int n) { topstack::Scope s; Node* t = nullptr; int i = 0; while (i < n) { t = insert(t, i * 7919 % 100003); i = i + 1; } int k = sum(t); std::printf("%d\n", k); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? std::atoi(argv[1]) : 1000); }

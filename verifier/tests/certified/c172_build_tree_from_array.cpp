// V77: a loop that builds a tree from an array: the recursive insert allocates, and the array keeps its length.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/heap_pool.hpp>
struct Node { long d = 0; Node* l = nullptr; Node* r = nullptr; };
static Node* mk(long d) { topstack::Scope s; topstack::Escape<Node> n(Node{d, nullptr, nullptr}); return n; }
static Node* ins(Node* root, long d) { if (root == nullptr) { Node* n = topstack::heap_new<Node>(Node{d, nullptr, nullptr}); return n; } if (d <= root->d) { Node* a = root->l; Node* b = ins(a, d); root->l = b; } else { Node* a2 = root->r; Node* b2 = ins(a2, d); root->r = b2; } return root; }
static Node* find(Node* root, long d) { Node* p = root; while (p != nullptr) { if (p->d == d) { return p; } if (d < p->d) { p = p->l; } else { p = p->r; } } return nullptr; }
struct T { int none = 0; void run() {  } };
void topstack_main() { topstack::Scope s; int k[7] = {1,2,3,4,5,6,7}; Node* t = nullptr; for (int i = 0; i < 7; ++i) { t = ins(t, k[i]); } }
int main() { topstack_main(); }

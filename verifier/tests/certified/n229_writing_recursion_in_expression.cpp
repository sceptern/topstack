#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = nullptr;
};

static int bump(Node* n) {
if (n == nullptr) return 0;
n->v = n->v + 1;
return n->v + bump(n->left);
}

void run(int k) {
topstack::Scope hs;
Node* a = topstack::heap_new<Node>(Node{k, nullptr});
int b = bump(a);
b = b + 1;
}

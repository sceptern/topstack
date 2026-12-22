// V68 (n228 before): no caller passes null, so the pointer followed is never null.
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = nullptr;
};

static int first(Node* n) {
int x = 0;
if (n == nullptr) {
x = 1;
}
return n->v + x;
}

void run(int k) {
topstack::Scope hs;
Node* a = topstack::heap_new<Node>(Node{k, nullptr});
int f = first(a);
f = f + 1;
}

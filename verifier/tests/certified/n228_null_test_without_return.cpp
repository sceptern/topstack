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
Node* a = nullptr;
if (k > 3) {
Node* b = topstack::heap_new<Node>(Node{k, nullptr});
a = b;
}
int f = first(a);
f = f + 1;
}

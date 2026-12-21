#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = nullptr;
};

static int depth(Node* n, int d) {
int r = d;
if (n != nullptr) {
n = n->left;
r = depth(n, d + 1);
}
return r;
}

void run(int k) {
topstack::Scope hs;
Node* a = topstack::heap_new<Node>(Node{1, nullptr});
int x = depth(a, k);
x = x + 1;
}

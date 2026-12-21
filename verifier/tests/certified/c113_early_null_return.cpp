#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = nullptr;
Node* right = nullptr;
};

static int sum(Node* n) {
if (n == nullptr) return 0;
int l = sum(n->left);
int r = sum(n->right);
return n->v + l + r;
}

static int first(Node* n) {
if (n == nullptr) return -1;
return n->v;
}

void run(int k) {
topstack::Scope hs;
Node* a = topstack::heap_new<Node>(Node{k, nullptr, nullptr});
Node* b = topstack::heap_new<Node>(Node{2, nullptr, nullptr});
a->left = b;
int s = sum(a);
int f = first(a);
s = s + f;
}

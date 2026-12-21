#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = nullptr;
Node* right = nullptr;
};

static int sum(Node* n) {
int t = 0;
if (n != nullptr) {
int a = sum(n->left);
int b = sum(n->right);
t = n->v + a + b;
}
return t;
}

static int count(Node* a, Node* b) {
int c = 0;
if (a != nullptr) {
if (b != nullptr) {
int x = count(a->left, b->left);
int y = count(a->right, b->right);
c = 1 + x + y;
}
}
return c;
}

void run(int k) {
topstack::Scope hs;
Node* l = topstack::heap_new<Node>(Node{k, nullptr, nullptr});
Node* r = topstack::heap_new<Node>(Node{2, nullptr, nullptr});
Node* root = topstack::heap_new<Node>(Node{3, l, r});
Node* r2 = topstack::heap_new<Node>(Node{4, l, nullptr});
int s = sum(root);
int c = count(root, r2);
}

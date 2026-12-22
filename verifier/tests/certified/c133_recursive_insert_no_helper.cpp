// V68 (n225 before): a recursive insert that stores what it returns into the node.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = nullptr;
Node* right = nullptr;
};

static void insert(Node* root, Node* n) {
if (root != nullptr) {
if (n != nullptr) {
if (n->v < root->v) {
if (root->left == nullptr) {
root->left = n;
} else {
insert(root->left, n);
}
} else {
if (root->right == nullptr) {
root->right = n;
} else {
insert(root->right, n);
}
}
}
}
}

static int sum(Node* n) {
int t = 0;
if (n != nullptr) {
int a = n->v;
int l = sum(n->left);
int r = sum(n->right);
t = a + l + r;
}
return t;
}

static int height(Node* n) {
int h = 0;
if (n != nullptr) {
int l = height(n->left);
int r = height(n->right);
h = r + 1;
if (l > r) h = l + 1;
}
return h;
}

void run(int k) {
topstack::Scope hs;
Node* root = topstack::heap_new<Node>(Node{50, nullptr, nullptr});
for (int i = 0; i < k; i++) {
int x = (i * 37 + 11) % 100;
Node* n = topstack::heap_new<Node>(Node{x, nullptr, nullptr});
insert(root, n);
}
int s = sum(root);
int h = height(root);
std::printf("%d %d\n", s, h);
}

// V56: the tree walks of c112 written with NULL (GCC's and clang's __null), which
// the verifier reads as nullptr wherever C++ converts it to a pointer.
#include <cstddef>
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = NULL;
Node* right = NULL;
};

static int sum(Node* n) {
if (n == NULL) return 0;
return n->v + sum(n->left) + sum(n->right);
}

static int height(Node* n) {
if (n == NULL) return 0;
int l = height(n->left);
int r = height(n->right);
if (l > r) return l + 1;
return r + 1;
}

static bool has(Node* n, int x) {
if (n == NULL) return false;
if (n->v == x) return true;
if (x < n->v) return has(n->left, x);
return has(n->right, x);
}

static int count(Node* a, Node* b) {
if (a == NULL) return 0;
if (b == NULL) return 0;
return 1 + count(a->left, b->left) + count(a->right, b->right);
}

void run(int k) {
topstack::Scope hs;
Node* root = topstack::heap_new<Node>(Node{k, NULL, NULL});
for (int i = 0; i < k; i++) {
Node* t = topstack::heap_new<Node>(Node{(i * 7) % 11, NULL, NULL});
Node* cur = root;
bool placed = false;
while (!placed) {
if (cur != NULL) {
if (t->v < cur->v) {
if (cur->left == NULL) {
cur->left = t;
placed = true;
} else {
cur = cur->left;
}
} else {
if (cur->right == NULL) {
cur->right = t;
placed = true;
} else {
cur = cur->right;
}
}
} else {
placed = true;
}
}
}
int s = sum(root);
int h = height(root);
bool q = has(root, 3);
int c = count(root, root);
printf("%d %d %d %d\n", s, h, q ? 1 : 0, c);
}

#include <cstdio>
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

static bool has(Node* n, int x) {
bool f = false;
if (n != nullptr) {
if (n->v == x) {
f = true;
} else {
if (x < n->v) {
f = has(n->left, x);
} else {
f = has(n->right, x);
}
}
}
return f;
}

static int weigh(Node* n, int depth) {
int w = 0;
if (n != nullptr) {
int a = weigh(n->left, depth + 1);
int b = weigh(n->right, depth + 1);
w = a + b + n->v * depth;
}
return w;
}

void run(int k) {
topstack::Scope hs;
Node* root = topstack::heap_new<Node>(Node{50, nullptr, nullptr});
for (int i = 0; i < k; i++) {
int x = (i * 37 + 11) % 100;
Node* n = topstack::heap_new<Node>(Node{x, nullptr, nullptr});
Node* cur = root;
bool placed = false;
while (!placed) {
if (cur != nullptr) {
if (x < cur->v) {
if (cur->left == nullptr) {
cur->left = n;
placed = true;
} else {
cur = cur->left;
}
} else {
if (cur->right == nullptr) {
cur->right = n;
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
bool y = has(root, 48);
bool z = has(root, 49);
int w = weigh(root, 1);
int q = 0;
if (y) q = q + 1;
if (z) q = q + 2;
std::printf("%d %d %d %d\n", s, h, q, w);
}

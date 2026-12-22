// V68: the usual recursive BST insert and erase; the nodes come from a helper and belong to the caller's
// Scope.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct node {
    int data = 0;
    node *left = nullptr;
    node *right = nullptr;
};
static node *createNode(int data) {
    topstack::Scope sc;
    topstack::Escape<node> nn(node{data, nullptr, nullptr});
    return nn;
}
static node *minValue(node *root) {
    if (root == nullptr)
        return root;
    node *l = root->left;
    if (l == nullptr)
        return root;
    return minValue(l);
}
static node *insert(node *root, int item) {
    if (root == nullptr) {
        return createNode(item);
    }
    if (item < root->data) {
        node *a = root->left;
        node *b = insert(a, item);
        root->left = b;
    } else {
        node *a2 = root->right;
        node *b2 = insert(a2, item);
        root->right = b2;
    }
    return root;
}
static node *del(node *root, int e) {
    if (root == nullptr)
        return root;
    if (e < root->data) {
        node *a = root->left;
        node *b = del(a, e);
        root->left = b;
    } else if (e > root->data) {
        node *a2 = root->right;
        node *b2 = del(a2, e);
        root->right = b2;
    } else {
        if (root->left == nullptr) {
            node *t = root->right;
            return t;
        }
        if (root->right == nullptr) {
            node *t2 = root->left;
            return t2;
        }
        node *r = root->right;
        node *m = minValue(r);
        if (m == nullptr)
            return root;
        int v = m->data;
        root->data = v;
        node *b3 = del(r, v);
        root->right = b3;
    }
    return root;
}
void run() {
    topstack::Scope sc;
    node *root = nullptr;
    for (int i = 0; i < 7; i++)
        root = insert(root, (i * 5) % 7);
    root = del(root, 5);
    root = del(root, 0);
    if (root != nullptr) {
        int d = root->data;
        std::printf("%d\n", d);
    }
}
int main() {
    run();
    return 0;
}

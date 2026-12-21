// The textbook recursive insert. Goose's recursion rule (7.8) refuses storing a link
// into a node handed down a recursive call, so the verifier refuses it and says why.
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
    int v = 0;
    Node* left = nullptr;
    Node* right = nullptr;
};

static Node* insert(Node* root, Node* t) {
    if (root == nullptr) return t;
    if (t->v < root->v) root->left = insert(root->left, t);
    else root->right = insert(root->right, t);
    return root;
}

static int sum(Node* n) {
    if (n == nullptr) return 0;
    return n->v + sum(n->left) + sum(n->right);
}

void run(int k) {
    topstack::Scope hs;
    Node* root = nullptr;
    int m = k % 8;
    for (int i = 0; i < m; i++) {
        Node* t = topstack::heap_new<Node>(Node{(i * 7) % 11, nullptr, nullptr});
        root = insert(root, t);
    }
    int s = sum(root);
    if (s < 0) return;
}

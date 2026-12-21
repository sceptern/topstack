#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V57: recursive functions that return a node pointer, written the usual way:
// `return find(n->left, x);` and pointer locals that hold a recursive call's result.
struct Node {
    int v = 0;
    Node* left = nullptr;
    Node* right = nullptr;
};

static Node* find(Node* n, int x) {
    if (n == nullptr) return nullptr;
    if (n->v == x) return n;
    if (x < n->v) return find(n->left, x);
    return find(n->right, x);
}

static Node* rightmost(Node* n) {
    if (n == nullptr) return nullptr;
    if (n->right == nullptr) return n;
    return rightmost(n->right);
}

static Node* lca(Node* n, int a, int b) {
    if (n == nullptr) return nullptr;
    if (a < n->v && b < n->v) return lca(n->left, a, b);
    if (a > n->v && b > n->v) return lca(n->right, a, b);
    return n;
}

static Node* maxnode(Node* n) {
    if (n == nullptr) return nullptr;
    Node* l = maxnode(n->left);
    Node* r = maxnode(n->right);
    Node* best = n;
    int bv = n->v;
    if (l != nullptr) {
        if (l->v > bv) {
            best = l;
            bv = l->v;
        }
    }
    if (r != nullptr) {
        if (r->v > bv) best = r;
    }
    return best;
}

void run(int n, int m) {
    if (n < 0) return;
    if (m <= 2) return;
    if (n > 200) return;
    if (m > 400) return;
    topstack::Scope hs;
    Node* root = topstack::heap_new<Node>(Node{m / 2, nullptr, nullptr});
    for (int i = 0; i < n; i++) {
        int key = 0;
        if (m > 0) {
            key = (i * 7 + 3) % m;
        }
        Node* t = topstack::heap_new<Node>(Node{key, nullptr, nullptr});
        Node* cur = root;
        bool placed = false;
        while (!placed) {
            if (cur != nullptr) {
                if (t->v < cur->v) {
                    if (cur->left == nullptr) {
                        cur->left = t;
                        placed = true;
                    } else {
                        cur = cur->left;
                    }
                } else {
                    if (cur->right == nullptr) {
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
    int found = 0;
    int fsum = 0;
    for (int j = 0; j < m; j++) {
        Node* f = find(root, j);
        if (f != nullptr) {
            found = found + 1;
            fsum = fsum + f->v * j;
        }
    }
    int hi = -1;
    Node* rm = rightmost(root);
    if (rm != nullptr) hi = rm->v;
    int mx = -1;
    Node* mn = maxnode(root);
    if (mn != nullptr) mx = mn->v;
    int anc = -1;
    Node* c = lca(root, 1, m - 2);
    if (c != nullptr) anc = c->v;
    if (found + fsum + hi + mx + anc < -100000) return;
}

#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V58: `cur = cur->left` on a node with more than two fields, followed by a store
// through cur's later field. The model loads every field of the new target before
// it reads `cur->left` again (its runs are checked in model_runs.json).
struct Node {
    int v = 0;
    Node* left = nullptr;
    Node* right = nullptr;
};

void walk(int k) {
    if (k < 0) return;
    if (k > 100) return;
    topstack::Scope hs;
    Node* root = topstack::heap_new<Node>(Node{5, nullptr, nullptr});
    Node* b = topstack::heap_new<Node>(Node{10, nullptr, nullptr});
    Node* c = topstack::heap_new<Node>(Node{6, nullptr, nullptr});
    root->right = b;
    b->left = c;
    Node* t = topstack::heap_new<Node>(Node{k, nullptr, nullptr});
    Node* cur = root;
    bool placed = false;
    int steps = 0;
    while (!placed) {
        if (cur != nullptr) {
            steps = steps + 1;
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
    int below_right = -1;
    Node* q = c->right;
    if (q != nullptr) below_right = q->v;
    int below_left = -1;
    Node* q2 = c->left;
    if (q2 != nullptr) below_left = q2->v;
    if (below_right + below_left + steps < -1000) return;
}

#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V57: a pointer local that a recursive call can follow is set only from null, another
// pointer, a pointer field or a call of the same recursion. Here it comes from a
// different function's result, so it is refused.
struct Node {
    int v = 0;
    Node* left = nullptr;
    Node* right = nullptr;
};

static Node* pick(Node* a, Node* b) {
    if (a == nullptr) return b;
    return a;
}

static Node* deepest_left(Node* n) {
    if (n == nullptr) return nullptr;
    Node* m = pick(n->left, n);
    Node* r = deepest_left(n->left);
    if (r != nullptr) return r;
    return m;
}

void run(int k) {
    if (k < 0) return;
    topstack::Scope hs;
    Node* root = topstack::heap_new<Node>(Node{k, nullptr, nullptr});
    int got = -1;
    Node* d = deepest_left(root);
    if (d != nullptr) got = d->v;
    if (got < -1000) return;
}

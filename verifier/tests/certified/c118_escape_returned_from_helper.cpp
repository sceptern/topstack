// V59: a function under one Scope returns an Escape; it belongs to the caller's Scope at the call
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
    int v = 0;
    Node* left = nullptr;
    Node* right = nullptr;
};

static Node* createNode(int value) {
    topstack::Scope inner;
    topstack::Escape<Node> node(Node{value, nullptr, nullptr});
    return node;
}

static int sumTree(Node* n) {
    if (n == nullptr) return 0;
    return n->v + sumTree(n->left) + sumTree(n->right);
}

void work(int k) {
    topstack::Scope outer;
    Node* p = createNode(10);
    Node* q = createNode(k);
    p->left = q;
    int s = sumTree(p);
    if (s < -1000) return;
}

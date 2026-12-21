// V59: the object of a call under Scope b is stored into one of Scope a, and b ends first
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* left = nullptr; Node* right = nullptr; };
static Node* createNode(int value) {
    topstack::Scope inner;
    topstack::Escape<Node> node(Node{value, nullptr, nullptr});
    return node;
}
void work(int k) {
    topstack::Scope a;
    Node* keep = createNode(1);
    if (k > 0) {
        topstack::Scope b;
        Node* t = createNode(k);
        keep->left = t;
    }
    Node* l = keep->left;
    if (l != nullptr) { if (l->v < -1000) return; }
}

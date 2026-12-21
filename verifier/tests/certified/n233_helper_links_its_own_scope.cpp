// V59: the returned object links an object of the helper's own Scope, which ends at the return
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* left = nullptr; Node* right = nullptr; };
static Node* createPair(int value) {
    topstack::Scope inner;
    topstack::Escape<Node> node(Node{value, nullptr, nullptr});
    Node* kid = topstack::heap_new<Node>(Node{value + 1, nullptr, nullptr});
    node->left = kid;
    return node;
}
void work(int k) {
    topstack::Scope a;
    Node* p = createPair(k);
    Node* l = p->left;
    if (l != nullptr) { if (l->v < -1000) return; }
}

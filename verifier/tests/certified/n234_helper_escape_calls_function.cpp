// V59: a helper that returns an Escape calls another function, so it is not placed in its caller
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* left = nullptr; Node* right = nullptr; };
static int twice(int x) { return x * 2; }
static Node* createNode(int value) {
    topstack::Scope inner;
    topstack::Escape<Node> node(Node{value, nullptr, nullptr});
    int t = twice(value);
    node->v = t;
    return node;
}
void work(int k) {
    topstack::Scope a;
    Node* p = createNode(k);
    if (p->v < -1000) return;
}

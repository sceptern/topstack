// V63: a helper that makes a node for the caller, called under an inner Scope: the node dies
// with that Scope, while the list that holds it lives on
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <cstdio>
struct Node { int val = 0; Node* next = nullptr; };
namespace {
class List {
public:
    Node* head = nullptr;
    void add(int v) {
        Node* n = topstack::heap_new<Node>(Node{v, nullptr});
        Node* h = head;
        n->next = h;
        head = n;
    }
};
}
static void mk(List& l, int v) {
    Node* n = topstack::heap_new<Node>(Node{v, nullptr});
    l.head = n;
}
void run() {
    topstack::Scope s;
    List l;
    if (true) {
        topstack::Scope inner;
        mk(l, 3);
    }
    Node* h = l.head;
    if (h != nullptr) { int v = h->val; std::printf("%d\n", v); }
}

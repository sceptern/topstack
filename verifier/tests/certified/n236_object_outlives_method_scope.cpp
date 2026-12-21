// V63: a method makes a node into an object declared before the Scope: the object outlives it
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
void run() {
    List l;
    if (true) {
        topstack::Scope s;
        l.add(1);
    }
    Node* h = l.head;
    if (h != nullptr) { int v = h->val; std::printf("%d\n", v); }
}

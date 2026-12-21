// V63: a method that makes nodes, called with no Scope open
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
    l.add(1);
}

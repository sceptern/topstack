// V63: a Scope-less helper is replaced only where its caller has a Scope open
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
static void twice(List& l) { mk(l, 1); mk(l, 2); }
void run() {
    topstack::Scope s;
    List l;
    twice(l);
}

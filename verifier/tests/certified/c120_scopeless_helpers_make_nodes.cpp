// V63: a method and a free helper that open no Scope make nodes with heap_new; the objects
// belong to the caller's innermost Scope, where each call stands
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
    l.add(1);
    l.add(2);
    mk(l, 5);
    Node* h = l.head;
    if (h != nullptr) { int v = h->val; std::printf("%d\n", v); }
}
void walk(int k) {
    topstack::Scope s;
    List l;
    l.add(k);
    l.add(2);
    mk(l, 5);
    l.add(7);
    int total = 0;
    int count = 0;
    Node* p = l.head;
    while (p != nullptr) {
        total = total + p->val;
        count = count + 1;
        p = p->next;
    }
}

// V64: two pointers compared (p == stop, a == b): by the objects they name
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <cstdio>
struct Node { int val = 0; Node* next = nullptr; };
static int count_until(Node* head, Node* stop) {
    int k = 0;
    Node* p = head;
    while (p != nullptr) {
        if (p == stop) break;
        k = k + 1;
        p = p->next;
    }
    return k;
}
void run() {
    topstack::Scope s;
    Node* c = topstack::heap_new<Node>(Node{3, nullptr});
    Node* b = topstack::heap_new<Node>(Node{2, c});
    Node* a = topstack::heap_new<Node>(Node{1, b});
    c->next = a;
    int n = count_until(b, a);
    std::printf("%d\n", n);
    if (a == b) { std::printf("same\n"); }
}
void cycle(int k) {
    topstack::Scope s;
    Node* c = topstack::heap_new<Node>(Node{k, nullptr});
    Node* b = topstack::heap_new<Node>(Node{2, c});
    Node* a = topstack::heap_new<Node>(Node{1, b});
    c->next = a;
    int n = count_until(b, a);
    int same = 0;
    if (a == b) { same = 1; }
    int diff = 0;
    if (a != c) { diff = 1; }
    Node* d = a;
    int alias = 0;
    if (d == a) { alias = 1; }
}

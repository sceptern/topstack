// V56: NULL as a field default, in a brace list, a test, an assignment and an early
// return; NULL used as a number stays ordinary C++.
#include <cstddef>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
    int v = 0;
    Node* next = NULL;
};

static int len(Node* n) {
    if (n == NULL) return 0;
    return 1 + len(n->next);
}

void run(int k) {
    topstack::Scope hs;
    Node* head = NULL;
    int m = k % 8;
    for (int i = 0; i < m; i++) {
        Node* t = topstack::heap_new<Node>(Node{i, head});
        head = t;
    }
    Node* e = head;
    int steps = 0;
    while (e != NULL) {
        steps = steps + 1;
        e = e->next;
    }
    e = head;
    int a = len(head);
    if (e != NULL) e->next = NULL;
    Node* p = head;
    p = NULL;
    if (p == NULL && a >= 0) return;
}

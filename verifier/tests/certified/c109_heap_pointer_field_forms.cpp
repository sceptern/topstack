#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V53: a pointer field of a heap_new object inside an expression: a null test
// (`h->next != nullptr`), a call argument (`val(h->next)`), a copy into another pointer
// field (`u->next = h->next`) and a returned value (`return q->next;`).
struct Node {
int v = 0;
Node* next = nullptr;
};

static int val(Node* q) {
int r = 0;
if (q != nullptr) r = q->v;
return r;
}

static Node* after(Node* q) {
Node* r = nullptr;
if (q != nullptr) {
if (q->next != nullptr) return q->next;
}
return r;
}

void run(int n) {
topstack::Scope hs;
Node* h = topstack::heap_new<Node>(Node{1, nullptr});
Node* t = topstack::heap_new<Node>(Node{2, nullptr});
Node* u = topstack::heap_new<Node>(Node{3, nullptr});
h->next = t;
u->next = h->next;
int x = 0;
if (h->next != nullptr) {
int y = val(h->next);
x = y;
}
if (u->next == nullptr) x = x + 100;
Node* a = after(u);
if (a != nullptr) x = x + a->v * 10;
std::printf("%d\n", x + n);
}

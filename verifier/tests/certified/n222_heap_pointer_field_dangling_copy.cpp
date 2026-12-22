#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V53: copying a pointer field into an object that outlives its target: `w->next` points
// into the inner Scope, and `h` belongs to the outer one. Goose refuses the store.
namespace {
struct Node {
int v = 0;
Node* next = nullptr;
};
}

void run(int n) {
topstack::Scope hs;
Node* h = topstack::heap_new<Node>(Node{1, nullptr});
if (n > 0) {
topstack::Scope inner;
Node* t = topstack::heap_new<Node>(Node{2, nullptr});
Node* w = topstack::heap_new<Node>(Node{3, nullptr});
w->next = t;
h->next = w->next;
}
Node* d = h->next;
if (d == nullptr) return;
int x = d->v;
if (x < -1000) return;
}

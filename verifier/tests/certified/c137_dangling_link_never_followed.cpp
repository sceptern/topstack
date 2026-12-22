// V68 (n222 before): a link into a closed Scope is stored, and nothing follows it.
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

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
}

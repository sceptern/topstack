#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V53: a pointer field's null test reads the field, so the pointer that holds it must be
// known non-null: `q` may be null here.
namespace {
struct Node {
int v = 0;
Node* next = nullptr;
};
}

void run(int n) {
topstack::Scope hs;
Node* h = topstack::heap_new<Node>(Node{1, nullptr});
Node* q = h->next;
int x = n;
if (q->next != nullptr) x = 1;
}

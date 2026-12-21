#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V53: passing a pointer field reads it, so its owner must be known non-null: `q` may be null.
namespace {
struct Node {
int v = 0;
Node* next = nullptr;
};
}

static int val(Node* p) {
int r = 0;
if (p != nullptr) r = p->v;
return r;
}

void run(int n) {
topstack::Scope hs;
Node* h = topstack::heap_new<Node>(Node{1, nullptr});
Node* q = h->next;
int x = val(q->next);
x = x + n;
}

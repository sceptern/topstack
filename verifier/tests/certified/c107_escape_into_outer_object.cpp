#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
int* other = nullptr;
};

void probe(int n) {
topstack::Scope outer;
Node* a = topstack::heap_new<Node>(Node{1, nullptr});
if (n > 0) {
topstack::Scope s;
topstack::Escape<int> q(n);
a->other = q;
}
int* o = a->other;
if (o != nullptr) {
a->v = *o;
}
}

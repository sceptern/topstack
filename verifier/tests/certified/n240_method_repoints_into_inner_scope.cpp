// V63: a method that re-points its object's field at a node made under an inner Scope: the
// object outlives the node
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <iostream>

struct node {
    int data = 0;
    node* next = nullptr;
};
namespace {
class Holder {
 public:
    node* keep = nullptr;
    void set(node* n) {
        keep = n;
    }
};
}  // namespace
void run() {
    topstack::Scope s;
    Holder h;
    if (true) {
        topstack::Scope inner;
        node* t = topstack::heap_new<node>(node{1, nullptr});
        h.set(t);
    }
    node* k = h.keep;
    if (k != nullptr) {
        int v = k->data;
        std::cout << v << '\n';
    }
}

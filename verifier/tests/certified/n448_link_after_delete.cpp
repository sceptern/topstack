// V94: the link of a node that may be a newer one is not tested for null
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
void topstack_main() {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    Node* b = topstack::heap_new<Node>(Node{2, a});
    Node* c = b->next;
    topstack::heap_delete(c);
    Node* d = topstack::heap_new<Node>(Node{3, nullptr});
    d->next = nullptr;
    Node* e = b->next;
    Node* f = e->next;
    int y = f->v;
    std::printf("%d\n", y);
}
int main() {
    topstack_main();
    return 0;
}

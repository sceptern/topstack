// V94: a divisor is tested, and then a heap_new may reuse the node
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    int n = 1;
    Node* next = nullptr;
};
void topstack_main() {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, 5, nullptr});
    Node* b = topstack::heap_new<Node>(Node{2, 5, a});
    Node* c = b->next;
    topstack::heap_delete(c);
    if (a->n > 0) {
        Node* d = topstack::heap_new<Node>(Node{3, 0, nullptr});
        int r = 100 / a->n;
        int y = d->v;
        std::printf("%d %d\n", r, y);
    }
}
int main() {
    topstack_main();
    return 0;
}

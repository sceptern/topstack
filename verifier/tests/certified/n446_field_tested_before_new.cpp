// V94: a field is tested, and then a heap_new may reuse the node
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
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 4; i++) {
        if (!b.push(i)) return;
    }
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    Node* q = a;
    Node* z = topstack::heap_new<Node>(Node{1, a});
    Node* w = z->next;
    topstack::heap_delete(w);
    if (q->v >= 0 && q->v < 4) {
        Node* n = topstack::heap_new<Node>(Node{99, nullptr});
        int r = b[q->v];
        int y = n->v;
        std::printf("%d %d\n", r, y);
    }
}
int main() {
    topstack_main();
    return 0;
}

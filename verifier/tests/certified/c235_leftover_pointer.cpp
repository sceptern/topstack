// V94: a second pointer to a deleted node: it leads to a proper node, maybe a newer one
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
    int x = 0;
    if (a) {
        x = a->v;
    }
    int y = d->v;
    std::printf("%d %d\n", x, y);
}
int main() {
    topstack_main();
    return 0;
}

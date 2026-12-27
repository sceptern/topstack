// V94: every node of a list is deleted in a loop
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
    Node* h = nullptr;
    for (int i = 0; i < 10; i++) {
        Node* n = topstack::heap_new<Node>(Node{i, h});
        h = n;
    }
    while (h) {
        Node* w = h->next;
        topstack::heap_delete(h);
        h = w;
    }
    std::printf("done\n");
}
int main() {
    topstack_main();
    return 0;
}

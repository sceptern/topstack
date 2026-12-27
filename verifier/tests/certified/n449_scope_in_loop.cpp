// V94: the Scope is opened in a loop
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
    for (int i = 0; i < 3; i++) {
        topstack::Scope s;
        Node* a = topstack::heap_new<Node>(Node{1, nullptr});
        Node* b = topstack::heap_new<Node>(Node{2, a});
        Node* c = b->next;
        topstack::heap_delete(c);
    }
}
int main() {
    topstack_main();
    return 0;
}

// V94: the node has a method, so `this` may be a local
#include <cstdio>
#include <cstdlib>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
    int twice() const { return v + v; }
};
void topstack_main() {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    Node* b = topstack::heap_new<Node>(Node{2, a});
    Node* c = b->next;
    topstack::heap_delete(c);
    int r = b->v;
    std::printf("%d\n", r);
}
int main() {
    topstack_main();
    return 0;
}

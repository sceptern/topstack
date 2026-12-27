// V94: a Scope of a function makes such a node
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
static int work(Node* p) {
    topstack::Scope in;
    Node* t = topstack::heap_new<Node>(Node{5, nullptr});
    topstack::heap_delete(p);
    return t->v;
}
void topstack_main() {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    Node* b = topstack::heap_new<Node>(Node{1, a});
    Node* c = b->next;
    int r = work(c);
    std::printf("%d\n", r);
}
int main() {
    topstack_main();
    return 0;
}

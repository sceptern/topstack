// V94: a function with a Scope of its own calls one that makes such a node
#include <cstdio>
#include <cstdlib>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
static Node* fresh(int v) {
    Node* n = topstack::heap_new<Node>(Node{v, nullptr});
    return n;
}
static int work(int k) {
    topstack::Scope mine;
    Node* a = fresh(k);
    int r = a->v;
    return r;
}
void topstack_main() {
    topstack::Scope s;
    Node* a = fresh(1);
    Node* b = topstack::heap_new<Node>(Node{2, a});
    Node* c = b->next;
    topstack::heap_delete(c);
    int r = work(3);
    std::printf("%d\n", r);
}
int main() {
    topstack_main();
    return 0;
}

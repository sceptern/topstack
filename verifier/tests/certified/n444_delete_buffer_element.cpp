// V94: ... an element of a buffer
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
static void drop(Node* p) { topstack::heap_delete(p); }
void topstack_main() {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    drop(a);
    topstack::GrowBuf<Node> b;
    if (!b.push(Node{2, nullptr})) return;
    Node* p = &b[0];
    drop(p);
}
int main() {
    topstack_main();
    return 0;
}

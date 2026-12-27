// V94: ... an object of make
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
    Node* p = topstack::make<Node>(Node{2, nullptr});
    if (!p) return;
    drop(p);
}
int main() {
    topstack_main();
    return 0;
}

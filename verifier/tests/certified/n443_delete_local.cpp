// V94: a function that deletes is given a local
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
    Node x;
    Node* p = &x;
    drop(p);
}
int main() {
    topstack_main();
    return 0;
}

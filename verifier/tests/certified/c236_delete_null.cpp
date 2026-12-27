// V94: deleting nullptr does nothing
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
    Node* b = a->next;
    topstack::heap_delete(b);
    int y = a->v;
    std::printf("%d\n", y);
}
int main() {
    topstack_main();
    return 0;
}

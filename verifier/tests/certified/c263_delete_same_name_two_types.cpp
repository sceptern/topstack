// V98: refused before; two variables of one name are told apart now (everyday.py)
// V94: two pointers of one name, to different types
#include <cstdio>
#include <cstdlib>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
struct Other {
    int w = 0;
};
void topstack_main() {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    Node* b = topstack::heap_new<Node>(Node{2, a});
    if (b->v > 0) {
        Node* c = b->next;
        topstack::heap_delete(c);
    }
    if (b->v > 1) {
        Other* c = topstack::heap_new<Other>(Other{1});
        int r = c->w;
        std::printf("%d\n", r);
    }
}
int main() {
    topstack_main();
    return 0;
}

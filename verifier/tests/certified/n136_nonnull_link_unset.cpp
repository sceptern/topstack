#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>

// V26: a non-null link with no {this} default must be given a target whenever its
// element is built: left out, it is unset (a release build reads garbage through it).
struct Node {
    int key = 0;
    topstack::Ref<Node> next;
};

void unset(int n) {
    topstack::GrowBuf<Node> nodes;
    Node* a = nodes.push(n);
    if (!a) return;
    Node* b = a->next.get();
    b->key = 1;
}

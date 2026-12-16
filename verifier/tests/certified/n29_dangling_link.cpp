#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A node in a long-lived buffer points at a node in a Scope that ends first.
struct Node {
    int value = 0;
    Node* next = nullptr;
};

void dangling_link(int n) {
    topstack::GrowBuf<Node> nodes;
    Node* a = nodes.push(Node{1, nullptr});
    if (!a) return;
    if (n > 0) {
        topstack::Scope s;
        Node* b = topstack::make<Node>(Node{2, nullptr});
        if (!b) return;
        a->next = b;
    }
    Node* c = a->next;
    if (c != nullptr) {
        int v = c->value;
    }
}
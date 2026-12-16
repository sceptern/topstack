#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>

// V26: only a non-null link (Ref, Ref16, Link8) to its own struct defaults to {this}, as
// Goose's `self` does.
struct Node {
    int key = 0;
    topstack::OptRef<Node> next{this};
};

void opt(int n) {
    topstack::GrowBuf<Node> nodes;
    Node* a = nodes.push(n);
    if (!a) return;
}

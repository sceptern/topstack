#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// The same hole with links: truncating a buffer whose elements link to each other.
struct Node {
    int value = 0;
    topstack::OptRef<Node> next;
};

void cut(int n) {
    topstack::GrowBuf<Node> a;
    Node* p = a.push(1, nullptr);
    if (!p) return;
    Node* q = a.push(2, p);
    if (!q) return;
    a.clear();
}

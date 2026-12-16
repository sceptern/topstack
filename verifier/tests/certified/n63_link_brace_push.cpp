#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// push(Node{...}) builds the node in a temporary on the native stack and copies it: a
// link set there measures its offset from the temporary. Links are built in place,
// push(n, head).
struct Node {
    int value = 0;
    topstack::OptRef<Node> next;
};

void brace(int n) {
    topstack::GrowBuf<Node> a;
    Node* head = nullptr;
    for (int i = 0; i < n; i++) {
        Node* p = a.push(Node{i, head});
        if (!p) return;
        head = p;
    }
}

#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// The hole found in V10 (present since V8): an element's pointer field still names an
// element that truncate removed. Goose accepts this ("type-safe reuse", Goose spec 5.1
// and 9.4: the slot keeps a value of the right type), but in C++ that element's
// lifetime has ended, and the Coq model calls the write a fault. Now rejected: a
// buffer whose elements hold pointers cannot be truncated or cleared.
struct Node {
    int value = 0;
    Node* next = nullptr;
};

void dangle(int n) {
    topstack::GrowBuf<Node> a;
    Node* p = a.push(Node{1, nullptr});
    if (!p) return;
    Node* q = a.push(Node{2, nullptr});
    if (!q) return;
    p->next = q;
    a.truncate(1);
    if (0 < a.size()) {
        Node* r = a[0].next;
        if (r != nullptr) {
            r->value = n;
        }
    }
}

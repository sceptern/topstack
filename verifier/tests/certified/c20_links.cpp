#include <topstack/grow_buf.hpp>
#include <topstack/link8.hpp>
#include <topstack/ref.hpp>
#include <topstack/ref16.hpp>
#include <topstack/stack.hpp>

// TopStack's self-relative links as fields: the 4-byte OptRef, the 2-byte OptRef16 and
// the 1-byte OptLink8. Each node is built in place from its fields (push(a, b, ...)),
// so every link measures its offset from where it lives.
struct Node {
    int value = 0;
    topstack::OptRef<Node> next;
    topstack::OptRef16<Node> prev;
    topstack::OptLink8<Node> near;
};

static int total(Node* head) {
    int sum = 0;
    Node* cur = head;
    while (cur != nullptr) {
        sum = sum + cur->value;
        cur = cur->next.get();
    }
    return sum;
}

void links(int n) {
    topstack::GrowBuf<Node> nodes;
    Node* head = nullptr;
    for (int i = 0; i < n; i++) {
        Node* p = nodes.push(i, head, nullptr, head);
        if (!p) return;
        if (head != nullptr) {
            head->prev = p;
        }
        head = p;
    }
    int forward = total(head);
    if (0 < nodes.size()) {
        Node* back = nodes[0].prev.get();
        while (back != nullptr) {
            forward = forward - back->value;
            back = back->prev.get();
        }
        nodes[0].next = nullptr;
    }
}

// A chain made in a Scope: each node links to the previous one when it is made, and
// the 1-byte link reaches it because consecutive nodes are close together.
void chain(int n) {
    topstack::Scope s;
    Node* last = topstack::make<Node>(0, nullptr, nullptr, nullptr);
    if (!last) return;
    for (int i = 0; i < n; i++) {
        Node* p = topstack::make<Node>(i + 1, last, nullptr, last);
        if (!p) return;
        last->prev = p;
        last = p;
    }
    int sum = 0;
    Node* cur = last;
    while (cur != nullptr) {
        sum = sum + cur->value;
        Node* q = cur->near.get();
        if (q != nullptr) {
            sum = sum + q->value;
        }
        cur = cur->next.get();
    }
}

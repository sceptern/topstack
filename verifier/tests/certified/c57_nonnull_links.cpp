#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/ref16.hpp>
#include <topstack/stack.hpp>

// V26: non-null links (Ref, Ref16). A link that defaults to {this} points at its own
// element when the element is built without it (Goose's `self`), so a structure can use
// non-null links throughout: here a ring with a sentinel, which needs no null checks.
struct Node {
    int key = 0;
    topstack::Ref<Node> next{this};
    topstack::Ref16<Node> prev{this};
};

static int walk(Node* head, int n) {
    int sum = 0;
    if (head != nullptr) {
        Node* cur = head->next.get();
        for (int k = 0; k < n; k++) {
            sum = sum + cur->key;
            cur = cur->next.get();
        }
    }
    return sum;
}

void ring(int n) {
    topstack::GrowBuf<Node> nodes;
    Node* head = nodes.push(-1);
    if (!head) return;
    for (int i = 0; i < n; i++) {
        Node* last = head->prev.get();
        Node* p = nodes.push(i, head, last);
        if (!p) return;
        last->next = p;
        head->prev = p;
    }
    int forward = walk(head, n);
    Node* back = head->prev.get();
    int first = back->key;
    head->key = forward + first;
}

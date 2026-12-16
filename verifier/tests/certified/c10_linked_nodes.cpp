#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A linked list whose nodes live in a GrowBuf: each node holds a pointer to the node
// pushed before it. The pointer is stored in TopStack memory and read back.
struct Node {
    int value = 0;
    Node* next = nullptr;
};

void list_sum(int n) {
    topstack::GrowBuf<Node> nodes;
    Node* head = nullptr;
    for (int i = 0; i < n; i++) {
        Node* p = nodes.push(Node{i, head});
        if (!p) return;
        head = p;
    }
    int sum = 0;
    Node* cur = head;
    while (cur != nullptr) {
        sum = sum + cur->value;
        cur = cur->next;
    }
    if (1 < nodes.size()) {
        nodes[1].next = nullptr;
        Node* second = nodes[1].next;
        if (second != nullptr) {
            sum = sum + second->value;
        }
    }
}

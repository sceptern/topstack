// V86: a divisor that is never 0 (len is i + 1, with i > 0), in a file whose pointers Goose follows. Refused before, as n315: the pointer proof took no such divisor.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
struct Node { char data = '\0'; unsigned freq = 0; Node* left = nullptr; Node* right = nullptr; };
struct Slot { Node* p = nullptr; };

static bool heap_push(topstack::GrowBuf<Slot>& h, int& len, Node* n) {
    int i = len;
    if (i < 0) return false;
    if (i < static_cast<int>(h.size())) { h[i].p = n; } else {
        if (!h.push(Slot{n})) return false;
        i = static_cast<int>(h.size()) - 1;
    }
    len = i + 1;
    while (i > 0) {
        int up = (i - 1) / len;
        Node* a = h[up].p;
        Node* b = h[i].p;
        if (a == nullptr || b == nullptr) return true;
        if (a->freq <= b->freq) return true;
        h[up].p = b;
        h[i].p = a;
        i = up;
    }
    return true;
}
static Node* heap_pop(topstack::GrowBuf<Slot>& h, int& len) {
    int n = len - 1;
    if (n < 0 || n >= static_cast<int>(h.size())) return nullptr;
    Node* top = h[0].p;
    Node* last = h[n].p;
    h[0].p = last;
    len = n;
    int i = 0;
    while (2 * i + 1 < n) {
        int c = 2 * i + 1;
        if (c + 1 < n) {
            Node* x = h[c].p;
            Node* y = h[c + 1].p;
            if (x != nullptr && y != nullptr) { if (y->freq < x->freq) { c = c + 1; } }
        }
        Node* p = h[i].p;
        Node* q = h[c].p;
        if (p == nullptr || q == nullptr) return top;
        if (p->freq <= q->freq) return top;
        h[i].p = q;
        h[c].p = p;
        i = c;
    }
    return top;
}
static bool print_codes(Node* n, int code, int bits) {
    if (n == nullptr) return true;
    if (n->data != '$') {
        char d = n->data;
        std::printf("%c: ", d);
        for (int k = 0; k < bits; k++) {
            int bit = (code >> ((bits - 1 - k) & 31)) & 1;
            std::printf("%d", bit);
        }
        std::printf("\n");
    }
    if (!print_codes(n->left, code * 2, bits + 1)) return false;
    if (!print_codes(n->right, code * 2 + 1, bits + 1)) return false;
    return true;
}
void huffman() {
    topstack::Scope s;
    topstack::GrowBuf<Node> nodes;
    topstack::GrowBuf<Slot> heap;
    int len = 0;
    char data[6] = {'a', 'b', 'c', 'd', 'e', 'f'};
    unsigned freq[6] = {5u, 9u, 12u, 13u, 16u, 45u};
    for (int i = 0; i < 6; i++) {
        Node* n = nodes.push(Node{data[i], freq[i], nullptr, nullptr});
        if (!n) return;
        if (!heap_push(heap, len, n)) return;
    }
    while (len > 1) {
        Node* l = heap_pop(heap, len);
        Node* r = heap_pop(heap, len);
        if (l == nullptr || r == nullptr) return;
        Node* t = nodes.push(Node{'$', l->freq + r->freq, l, r});
        if (!t) return;
        if (!heap_push(heap, len, t)) return;
    }
    Node* root = heap_pop(heap, len);
    if (!print_codes(root, 0, 0)) return;
}
int main() { huffman(); return 0; }

// V95: two pointers changed by one function, in loops
#include <cstdio>
struct Node { int v; Node* next; };
static void push(Node*& head, Node*& tail, int v) { Node* n = new Node{v, nullptr}; if (!head) head = n; else tail->next = n; tail = n; }
static Node* pop(Node*& head) { Node* n = head; if (n) head = n->next; return n; }
static bool take(Node** from, Node** last, int* out) { if (*from == nullptr) return false; Node* n = *from; *from = n->next; *last = n; *out = n->v; return true; }
int main() {
    Node* h = nullptr; Node* t = nullptr;
    for (int i = 0; i < 6; i++) push(h, t, i * i);
    Node* a = pop(h);
    if (a) std::printf("%d\n", a->v);
    int x = 0; Node* l = nullptr;
    while (true) { if (!take(&h, &l, &x)) break; std::printf("%d %d\n", x, l->v); }
    return 0;
}

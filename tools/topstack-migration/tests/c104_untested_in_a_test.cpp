// V101: `||` with a second part that reads through a pointer nobody tested: only that part gets the test, not the whole `if`.
#include <iostream>
struct Node { int v; Node* next; Node* other; };
bool same(Node* a, Node* b) {
    while (a != NULL && b != NULL) {
        if ((a->v != b->v) || (a->other->v != b->other->v)) return false;
        a = a->next; b = b->next;
    }
    return a == NULL && b == NULL;
}
int kind(Node* p) {
    int k = 0;
    if (p->v > 5 || p->next->v > 5) k = 1; else k = 2;
    if (p->next != NULL && p->next->v == 3) k += 10;
    return k;
}
int main() {
    Node* a = new Node; a->v = 9; a->next = NULL; a->other = NULL;     // a->next is never read here: 9 > 5
    Node* b = new Node; b->v = 3; b->next = NULL; b->other = b;
    Node* c = new Node; c->v = 4; c->next = b; c->other = c;
    std::cout << same(a, b) << same(b, b) << same(c, c) << "\n";
    std::cout << kind(a) << " " << kind(c) << "\n";
    return 0;
}

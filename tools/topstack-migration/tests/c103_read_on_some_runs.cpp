// V101: a pointer read only on some runs (`p->next ? p->next->v : 5`): the statement still happens when it is null.
#include <iostream>
struct Node { int v; Node* next; };
struct Box { Node* head; int n; };
int first(Box* b) { return 1 + (b->head ? b->head->v : 5); }
int size(Node* p) { int s = 0; s += (p->next ? p->next->v : 7); return s; }
int main() {
    Box* b = new Box; b->head = NULL; b->n = 2;
    std::cout << (b->head ? b->head->v : 5) << " ";
    std::cout << first(b) << " ";
    Node* p = new Node; p->v = 3; p->next = NULL;
    std::cout << size(p) << "\n";
    b->n = (p->next ? p->next->v : 9); std::cout << b->n << "\n";
    b->n = (p->next && p->next->v > 2) ? 1 : 4; std::cout << b->n << "\n";
    if (!(p->next ? p->next->v : 9)) std::cout << "no"; else std::cout << "yes\n";
    return 0;
}

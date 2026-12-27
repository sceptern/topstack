// V94: a destructor deletes the nodes of a list: its Scope's list of deleted nodes doesn't reach there
#include <cstdio>
#include <cstdlib>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct List {
    Node* head = nullptr;
    void push(int v) { Node* h = head; Node* n = topstack::heap_new<Node>(Node{v, h}); head = n; }
    ~List() { Node* p = head; while (p) { Node* n = p->next; topstack::heap_delete(p); p = n; } }
};
void topstack_main() {
    topstack::Scope s;
    List l;
    l.push(1);
    l.push(2);
    std::printf("done\n");
}
int main() { topstack_main(); return 0; }

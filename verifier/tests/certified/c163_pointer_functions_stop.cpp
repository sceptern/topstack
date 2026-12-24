// V76: a queue of nodes in a function that returns a pointer; recursive insert and print.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
struct Node { int v = 0; Node* l = nullptr; Node* r = nullptr; };
struct Ref { Node* p = nullptr; };
// a queue of nodes inside a function that returns a pointer
static Node* deepest(Node* root) {
    topstack::GrowBuf<Ref> q;
    if (!q.push(Ref{root})) std::abort();
    Node* last = root;
    int i = 0;
    while (i < q.size()) {
        Node* n = q[i].p;
        if (n != nullptr) {
            last = n;
            Node* l = n->l;
            Node* r = n->r;
            if (l != nullptr) { if (!q.push(Ref{l})) std::abort(); }
            if (r != nullptr) { if (!q.push(Ref{r})) std::abort(); }
        }
        i = i + 1;
    }
    return last;
}
static Node* insert(Node* t, int v) {
    if (t == nullptr) { Node* n = topstack::heap_new<Node>(Node{v, nullptr, nullptr}); return n; }
    if (v < t->v) { Node* a = insert(t->l, v); t->l = a; } else { Node* b = insert(t->r, v); t->r = b; }
    return t;
}
static void walk(Node* t) {
    if (t == nullptr) return;
    walk(t->l);
    int v = t->v; std::printf("%d ", v);
    walk(t->r);
}
void topstack_main() {
    topstack::Scope s;
    Node* t = nullptr;
    int i = 0;
    while (i < 9) { t = insert(t, i * 7 % 10); i = i + 1; }
    walk(t);
    Node* d = deepest(t);
    if (d != nullptr) { int v = d->v; std::printf("| %d\n", v); }
}
int main() { topstack_main(); }

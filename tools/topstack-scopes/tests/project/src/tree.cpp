#include "tree.h"
Node* G = nullptr;
Node* make_tree(int d) {                   // NO: returns what it built
    if (d == 0) return topstack::make<Node>(nullptr, nullptr, 1);
    Node* a = make_tree(d - 1);
    Node* b = make_tree(d - 1);
    return topstack::make<Node>(a, b, d);
}
long check(const Node* n) { return n ? n->v + check(n->l.get()) + check(n->r.get()) : 0; }
void add_child(Node* parent) {             // NO: stored into the caller's node
    parent->l = topstack::make<Node>(nullptr, nullptr, 5);
}
Node* keep() { G = topstack::make<Node>(nullptr, nullptr, 2); return G; }    // NO: global
long tree_local(int d) { return check(make_tree(d)); }                       // YES
long t1() { return tmpl_work<true>(3); }

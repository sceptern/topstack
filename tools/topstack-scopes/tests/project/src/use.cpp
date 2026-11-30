#include "tree.h"
long tree_check(int d) {                   // YES: make_tree and check are in tree.cpp
    return check(make_tree(d));
}
long use_add() {                           // YES: add_child stores into this function's own node
    Node* n = topstack::make<Node>(nullptr, nullptr, 1);
    add_child(n);
    return check(n);
}
long use_keep() { return keep()->v; }      // NO: keep() keeps it in a global
long use_outside() {                       // NO: not_in_project is defined nowhere here
    Node* n = topstack::make<Node>(nullptr, nullptr, 1);
    not_in_project(n);
    return n->v;
}
long use_inl() { return inl_sum(5) + tmpl_work<false>(4); }   // YES: tmpl_work<false> keeps nothing

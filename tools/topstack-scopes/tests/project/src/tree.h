#pragma once
#include <topstack/stack.hpp>
#include <topstack/ref.hpp>
struct Node { topstack::OptRef<Node> l, r; int v; };
extern Node* G;
Node* make_tree(int d);
long check(const Node* n);
void add_child(Node* parent);
Node* keep();
void not_in_project(Node* n);              // declared, defined nowhere in the project

inline long inl_sum(int n) {               // YES (once, though two files include it)
    int* a = topstack::make_array<int>(n);
    long s = 0;
    for (int i = 0; i < n; i++) { a[i] = i; s += a[i]; }
    return s;
}
template <bool Keep>
long tmpl_work(int n) {                    // NO: tmpl_work<true>, used in another file, keeps it
    int* a = topstack::make_array<int>(n);
    a[0] = n;
    if constexpr (Keep) { static int* kept; kept = a; }
    return a[0];
}

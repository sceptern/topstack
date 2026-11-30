// Each function says whether it should get a Scope (YES) or not (NO); check.sh
// compares the lines marked YES with the lines topstack-scopes warns on.
#include <topstack/stack.hpp>
#include <topstack/ref.hpp>
#include <cstdint>
#include <cstdio>
#include <vector>

struct Node { topstack::OptRef<Node> l, r; int v; };
static Node* G;

Node* make_tree(int d) {                                   // NO: returns what it built
    if (d == 0) return topstack::make<Node>(nullptr, nullptr, 1);
    Node* a = make_tree(d - 1);
    Node* b = make_tree(d - 1);
    return topstack::make<Node>(a, b, d);
}
long check(const Node* n) { return n ? n->v + check(n->l.get()) + check(n->r.get()) : 0; }

long tree_check(int d) {                                   // YES: the tree never leaves
    return check(make_tree(d));
}
long outer() { return tree_check(3) + 1; }                 // NO: tree_check frees its own
long outer2() { Node* t = make_tree(2); return check(t); } // YES

void add_child(Node* parent) {                             // NO: stored into the caller's node
    parent->l = topstack::make<Node>(nullptr, nullptr, 5);
}
Node* keep() { G = topstack::make<Node>(nullptr, nullptr, 2); return G; }   // NO: global
long use_keep() { keep(); return 1; }                      // NO: keep() returns it... and keeps it
void keep2() { G = topstack::make<Node>(nullptr, nullptr, 2); }              // NO: global
long use_keep2() { keep2(); return G->v; }                 // NO: keep2 lets it escape

long temp_sum(int n) {                                     // YES: a temporary array
    int* a = topstack::make_array<int>(n);
    long s = 0;
    for (int i = 0; i < n; i++) { a[i] = i; s += a[i]; }
    return s;
}
long rec(int d) {                                          // YES: a temporary at each level
    int* t = topstack::make_array<int>(4);
    t[0] = d;
    if (d == 0) return t[0];
    return rec(d - 1) + t[0];
}
long via_vector(std::vector<Node*>& v) {                   // NO: the vector keeps it
    v.push_back(topstack::make<Node>(nullptr, nullptr, 1));
    return 1;
}
void external(Node*);
long ext() { external(topstack::make<Node>(nullptr, nullptr, 1)); return 0; }   // NO: unknown keeps
void unrelated();
long ext2() { Node* n = topstack::make<Node>(nullptr, nullptr, 3); unrelated(); return n->v; }  // NO: unknown may allocate
std::uintptr_t addr() { return reinterpret_cast<std::uintptr_t>(topstack::make<Node>(nullptr, nullptr, 1)); }  // NO
long on_param(topstack::Stack& s) { Node* n = s.make<Node>(nullptr, nullptr, 4); return n->v; }   // YES: Scope(s)
Node* build_on(topstack::Stack& s) { return s.make<Node>(nullptr, nullptr, 4); }                // NO
long use_build(topstack::Stack& s) { return build_on(s)->v; }                                   // YES: Scope(s)
long use_build_ptr(topstack::Stack* s) { return build_on(*s)->v; }                              // YES: Scope(*s)
long already() { topstack::Scope scope; Node* n = topstack::make<Node>(nullptr, nullptr, 1); return n->v; }  // NO: has one
struct Holder { Node* n; };
Holder hold() { return Holder{topstack::make<Node>(nullptr, nullptr, 1)}; }   // NO: returned in a struct
long local_struct() { Holder h{topstack::make<Node>(nullptr, nullptr, 7)}; return h.n->v; }     // YES
long lambda_case() { Node* n = topstack::make<Node>(nullptr, nullptr, 1); auto f = [&] { return n->v; }; return f(); }  // YES: the lambda only reads n
long linked() {                                            // YES: nodes linking to nodes
    Node* a = topstack::make<Node>(nullptr, nullptr, 1);
    Node* b = topstack::make<Node>(a, nullptr, 2);
    b->r = a;
    return check(b);
}
void into_param_out(Node** out) { *out = topstack::make<Node>(nullptr, nullptr, 1); }   // NO: out parameter
long uses_out() { Node* n = nullptr; into_param_out(&n); return n->v; }                 // YES: n gets the node, and stays here
long uses_hold() { Holder h = hold(); return h.n->v; }     // YES: hold's result stays here
int main() {
    std::vector<Node*> v;
    auto [s, e] = topstack::Stack::create();
    std::printf("%ld %ld %ld %ld %ld %ld %ld %ld %ld\n", tree_check(3), outer(), outer2(), temp_sum(10), rec(5),
                on_param(*s), use_build(*s), linked(), local_struct() + uses_hold() + use_build_ptr(s.get()));
    std::printf("plain stack in use: %zu\n", topstack::plain_stack().used());
}

// heap_new objects belong to the innermost open Scope, whatever stack that Scope is
// for: a Scope frees them at its brace. Each function says whether it should get a
// Scope (YES) or not (NO); check.sh compares the YES lines with the tool's warnings.
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <cstdio>

struct Node {
    int v; Node* next = nullptr;
    explicit Node(int x) : v(x) {}
};
static Node* GH;

long temp_obj(int n) {                                     // YES: the object never leaves
    Node* a = topstack::heap_new<Node>(n);
    return a->v + 1;
}
Node* build(int n) { return topstack::heap_new<Node>(n); } // NO: returns it
long use_build(int n) {                                    // YES: build's object stays here
    Node* p = build(n);
    long v = p->v;
    topstack::heap_delete(p);
    return v;
}
void keep_h(int n) { GH = topstack::heap_new<Node>(n); }   // NO: stored in a global
long use_keep_h(int n) { keep_h(n); return GH->v; }        // NO: keep_h lets it escape

Node* mixed(int n) {                                       // NO: a Scope would free the returned object
    int* t = topstack::make_array<int>(4);
    t[0] = n;
    return topstack::heap_new<Node>(t[0]);
}
Node* mixed_param(topstack::Stack& s, int n) {             // NO: Scope(s) would free it too
    int* t = s.make_array<int>(4);
    t[0] = n;
    return topstack::heap_new<Node>(t[0]);
}
long both(int n) {                                         // YES: one Scope for both
    int* t = topstack::make_array<int>(4);
    Node* a = topstack::heap_new<Node>(n);
    t[0] = a->v;
    return t[0];
}
long loop_h(int n) {
    long s = 0;
    for (int i = 0; i < n; i++) {                          // YES-LOOP: each object dies in its iteration
        Node* a = topstack::heap_new<Node>(i);
        s += a->v;
    }
    return s;
}
long loop_keep(int n) {                                    // YES: the last object leaves the loop, not the function
    Node* last = nullptr;
    for (int i = 0; i < n; i++) {
        last = topstack::heap_new<Node>(i);
    }
    return last ? last->v : 0;
}
void del(Node* p) { topstack::heap_delete(p); }            // NO: makes nothing
long del_use(int n) {                                      // YES: del keeps nothing
    Node* a = topstack::heap_new<Node>(n);
    long v = a->v;
    del(a);
    return v;
}
long esc(int n) {                                          // NO: an Escape's owner would change
    topstack::Escape<Node> e(n);
    long v = e->v;
    topstack::heap_delete(e);
    return v;
}
long call_esc(int n) {                                     // NO: esc makes an Escape
    int* t = topstack::make_array<int>(2);
    t[0] = int(esc(n));
    return t[0];
}
long esc_scoped(int n) {                                   // NO: has one
    topstack::Scope scope;
    topstack::Escape<Node> e(n);                           // owned by the caller's Scope
    return e->v;
}
long call_esc_scoped(int n) {                              // YES: the Escape dies here
    return esc_scoped(n) + 1;
}
Node* esc_ret(int n) {                                     // NO: has one
    topstack::Scope scope;
    topstack::Escape<Node> e(n);
    Node* p = e;
    return p;
}
long keep_esc(int n, Node** out) {                         // NO: the Escape outlives it
    *out = esc_ret(n);
    return 0;
}
long use_esc_ret(int n) {                                  // YES: used, then dropped
    return esc_ret(n)->v;
}
long esc_two(int n) {                                      // NO: has one
    topstack::Scope a;
    long v = 0;
    {
        topstack::Scope b;
        topstack::Escape<Node> e(n);                       // owned by a: nothing leaves
        v = e->v;
    }
    return v;
}
long call_esc_two(int n) {                                 // YES: esc_two leaves nothing
    int* t = topstack::make_array<int>(2);
    t[0] = int(esc_two(n));
    return t[0];
}
long esc_loop(int n) {                                     // NO: has one; no loop Scope
    topstack::Scope scope;
    long v = 0;
    for (int i = 0; i < n; i++) {
        topstack::Escape<Node> e(i);                       // a loop Scope would own it
        v += e->v;
    }
    return v;
}
long call_esc_loop(int n) {                                // YES: the Escapes die here
    return esc_loop(n);
}
long nested_h(int n) {                                     // NO: makes nothing it leaves
    long v = 0;
    {
        topstack::Scope inner;
        Node* a = topstack::heap_new<Node>(n);             // owned by inner
        v = a->v;
    }
    return v;
}
long call_nested_h(int n) {                                // YES: nested_h leaves nothing
    int* t = topstack::make_array<int>(2);
    t[0] = int(nested_h(n));
    return t[0];
}
long already_h(int n) {                                    // NO: has one
    topstack::Scope scope;
    Node* a = topstack::heap_new<Node>(n);
    return a->v;
}

struct HList {
    Node* head = nullptr;
    void push(int i) { Node* a = topstack::heap_new<Node>(i); a->next = head; head = a; }
    int sum() { int t = 0; for (Node* a = head; a; a = a->next) t += a->v; return t; }
};
static void push_ref(HList& l, int i) { l.push(i); }
long list_h(int n) {                                       // YES: the list and its nodes stay here
    HList l;
    for (int i = 0; i < n; i++) { l.push(i); }             // NO: the list keeps each node
    for (int i = 0; i < n; i++) { push_ref(l, i); }        // NO: the same, through a parameter
    return l.sum();
}

int main() {
    long s = 0;
    for (int i = 1; i < 50; i++) {
        s += temp_obj(i) + use_build(i) + use_keep_h(i) + both(i) + loop_h(i) + loop_keep(i);
        s += list_h(i) + del_use(i) + call_esc(i) + already_h(i);
        s += call_esc_scoped(i) + use_esc_ret(i) + call_esc_two(i) + call_esc_loop(i) + call_nested_h(i);
        Node* k = nullptr;
        s += keep_esc(i, &k) + (k ? k->v : 0);
        Node* m = mixed(i);
        s += m->v;
        topstack::heap_delete(m);
        Node* q = mixed_param(topstack::plain_stack(), i);
        s += q->v;
        topstack::heap_delete(q);
    }
    std::printf("sum %ld\n", s);
    return 0;
}

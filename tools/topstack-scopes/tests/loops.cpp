#include <topstack/stack.hpp>
#include <topstack/ref.hpp>
#include <cstdio>
struct Node { topstack::OptRef<Node> l, r; int v; };
Node* make_tree(int d) {
    if (d == 0) return topstack::make<Node>(nullptr, nullptr, 1);
    Node* a = make_tree(d - 1);
    Node* b = make_tree(d - 1);
    return topstack::make<Node>(a, b, d);
}
long check(const Node* n) { return n ? n->v + check(n->l.get()) + check(n->r.get()) : 0; }

long many_trees(int n) {
    long total = 0;
    for (int i = 0; i < n; i++) {        // YES-LOOP: each iteration's tree is done with in the iteration
        Node* t = make_tree(4);
        total += check(t);
    }
    return total;
}
Node* list(int n) {                      // NO loop Scope: each node links to the previous one
    Node* head = nullptr;
    for (int i = 0; i < n; i++) {
        head = topstack::make<Node>(head, nullptr, i);
    }
    return head;
}
long keep_last(int n) {                  // YES (function): the last tree is used after the loop
    Node* last = nullptr;
    for (int i = 0; i < n; i++) {
        last = make_tree(2);
    }
    return check(last);
}
long nested(int n) {
    long total = 0;
    for (int i = 0; i < n; i++) {        // YES-LOOP: once the inner loop has one, `keep` is per iteration too
        Node* keep = topstack::make<Node>(nullptr, nullptr, i);
        for (int j = 0; j < 3; j++) {    // YES-LOOP: the inner tree is per inner iteration
            Node* t = make_tree(2);
            total += check(t);
        }
        total += keep->v;
    }
    return total;
}
long while_loop(int n) {
    long total = 0;
    int i = 0;
    while (i < n) {                      // YES-LOOP: a while body
        int* tmp = topstack::make_array<int>(16);
        tmp[0] = i;
        total += tmp[0];
        i++;
    }
    return total;
}
long into_outer_array(int n) {           // YES (function): no loop Scope, nodes go into an array from before the loop
    Node** keep = topstack::make_array<Node*>(n);
    for (int i = 0; i < n; i++) {
        keep[i] = topstack::make<Node>(nullptr, nullptr, i);
    }
    long t = 0;
    for (int i = 0; i < n; i++) { t += keep[i]->v; }
    return t;
}
long break_out(int n) {                  // YES (function): no loop Scope, the found node leaves through `found`
    Node* found = nullptr;
    for (int i = 0; i < n; i++) {
        Node* c = topstack::make<Node>(nullptr, nullptr, i);
        if (i == 3) { found = c; break; }
    }
    return found ? found->v : -1;
}
Node* larger(Node* a, Node* b) { return a->v > b->v ? a : b; }
struct Step { int v = 0; Step& next() { v++; return *this; } Step* self() { return this; } };
long hands_back(int n) {                 // YES (function): no loop Scope, an iteration allocates nothing (V100)
    Step* s = topstack::make<Step>();
    long t = 0;
    for (int i = 0; i < n; i++) { t += s->next().v; }
    for (int i = 0; i < n; i++) { t += s->self()->v; }
    return t;
}
long hands_back_new(int n) {             // YES (function): no loop Scope, `best` may be this iteration's
    Node* best = topstack::make<Node>(nullptr, nullptr, -1);
    for (int i = 0; i < n; i++) {
        Node* c = topstack::make<Node>(nullptr, nullptr, i % 4);
        best = larger(best, c);
    }
    return best->v;
}
long hands_back_here(int n) {
    long t = 0;
    for (int i = 0; i < n; i++) {        // YES-LOOP: what is handed back was made in the iteration
        Step* s = topstack::make<Step>();
        t += s->next().v;
    }
    return t;
}
int main() {
    std::printf("%ld %ld %ld %ld %ld %ld %ld %ld %ld %ld\n", many_trees(10), check(list(5)), keep_last(3), nested(4), while_loop(5),
                into_outer_array(4), break_out(6), hands_back(5), hands_back_new(9), hands_back_here(5));
    std::printf("plain stack in use: %zu\n", topstack::plain_stack().used());
}

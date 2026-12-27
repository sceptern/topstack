// V96: pointers: any list, null too. And a file whose only faults are two lines: the rest is proved in the program.
// proved: length add last_or_zero
// open: first take
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* next = nullptr; };
static int length(Node* p) { int n = 0; while (p != nullptr) { n = n + 1; p = p->next; } return n; }
static int first(Node* p) { return p->v; }       // no null test
static Node* add(Node* p, int v) { Node* n = topstack::heap_new<Node>(Node{0, nullptr}); n->v = v; n->next = p; return n; }
static int last_or_zero(Node* p) { int x = 0; while (p != nullptr) { x = p->v; p = p->next; } return x; }
static void take(std::vector<Node*>& all, Node* p) { all.push_back(p); }
int main() {
    topstack::Scope s;
    Node* a = add(nullptr, 1);
    std::vector<Node*> all; take(all, a);
    std::printf("%d %d %d\n", length(a), first(a), last_or_zero(a));
    return 0;
}

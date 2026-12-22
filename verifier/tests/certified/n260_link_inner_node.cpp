// V68: a node of an inner Scope linked into a node of the caller.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
namespace {
struct Node {
    int v = 0;
    Node *next = nullptr;
};
} // namespace
static void hang(Node *p, int v) {
    topstack::Scope in;
    Node *t = topstack::heap_new<Node>(Node{v, nullptr});
    p->next = t;
}
void run(int n) {
    topstack::Scope s;
    Node *a = topstack::heap_new<Node>(Node{n, nullptr});
    hang(a, 2);
    Node *b = a->next;
    if (b != nullptr) {
        const int r = b->v;
        std::printf("%d\n", r);
    }
}
int main() { run(3); }

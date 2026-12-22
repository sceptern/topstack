// V68: a node made in the function's own Scope and returned.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node *next = nullptr;
};
static Node *mk(int v) {
    topstack::Scope in;
    Node *t = topstack::heap_new<Node>(Node{v, nullptr});
    return t;
}
void run(int n) {
    topstack::Scope s;
    Node *a = mk(n);
    if (a != nullptr) {
        const int r = a->v;
        std::printf("%d\n", r);
    }
}
int main() { run(3); }

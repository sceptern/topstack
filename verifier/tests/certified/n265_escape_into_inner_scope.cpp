// V68: an Escape object belongs to the innermost Scope of the caller, which closes first.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node *next = nullptr;
};
static Node *mk(int v) {
    topstack::Scope in;
    topstack::Escape<Node> t(Node{v, nullptr});
    return t;
}
void run(int n) {
    topstack::Scope s;
    Node *k = nullptr;
    if (n > 0) {
        topstack::Scope in;
        k = mk(n);
    }
    if (k != nullptr) {
        const int q = k->v;
        std::printf("%d\n", q);
    }
}
int main() { run(3); }

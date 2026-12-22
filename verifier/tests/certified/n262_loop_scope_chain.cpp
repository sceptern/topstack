// V68: each turn's node links to the last turn's, whose Scope is closed.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
namespace {
struct Node {
    int v = 0;
    Node *next = nullptr;
};
} // namespace
void run(int n) {
    topstack::Scope s;
    Node *head = nullptr;
    for (int i = 0; i < n; i++) {
        topstack::Scope in;
        Node *a = topstack::heap_new<Node>(Node{i, head});
        head = a;
    }
    if (head != nullptr) {
        const int r = head->v;
        std::printf("%d\n", r);
    }
}
int main() { run(3); }

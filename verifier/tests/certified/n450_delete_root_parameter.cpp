// V94: a root deletes what it was given from outside
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
void root(Node* p) {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    if (p) {
        topstack::heap_delete(p);
    }
    int y = a->v;
    std::printf("%d\n", y);
}
int main() {
    Node x;
    root(&x);
    return 0;
}

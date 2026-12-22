// V68: a pointer that is null on one path is followed.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node *next = nullptr;
};
void run(int n) {
    topstack::Scope s;
    Node *a = nullptr;
    if (n > 5) {
        Node *b = topstack::heap_new<Node>(Node{n, nullptr});
        a = b;
    }
    const int q = a->v;
    std::printf("%d\n", q);
}
int main() { run(3); }

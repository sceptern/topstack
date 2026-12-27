// V94: a linked queue: pop deletes the front
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
struct Q {
    Node* first = nullptr;
    Node* last = nullptr;
};
static void push(Q& q, int v) {
    Node* n = topstack::heap_new<Node>(Node{v, nullptr});
    Node* l = q.last;
    if (l) {
        l->next = n;
    } else {
        q.first = n;
    }
    q.last = n;
}
static int pop(Q& q) {
    Node* f = q.first;
    if (!f) return -1;
    int v = f->v;
    Node* n = f->next;
    q.first = n;
    if (!n) {
        q.last = nullptr;
    }
    topstack::heap_delete(f);
    return v;
}
void topstack_main() {
    topstack::Scope s;
    Q q;
    int sum = 0;
    for (int i = 0; i < 100; i++) {
        push(q, i);
        push(q, i + 1);
        int a = pop(q);
        sum = sum + a;
    }
    std::printf("%d\n", sum);
}
int main() {
    topstack_main();
    return 0;
}

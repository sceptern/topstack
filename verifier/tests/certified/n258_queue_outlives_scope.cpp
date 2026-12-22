// V68: a queue filled inside a shorter Scope and read after it.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node *next = nullptr;
};
namespace {
struct Q {
    Node *front = nullptr;
    void push(int v) {
        Node *t = topstack::heap_new<Node>(Node{v, front});
        front = t;
    }
    int top() {
        if (front == nullptr)
            return -1;
        return front->v;
    }
};
} // namespace
void run(int n) {
    topstack::Scope s;
    Q q;
    if (n > 0) {
        topstack::Scope in;
        q.push(n);
    }
    const int r = q.top();
    std::printf("%d\n", r);
}
int main() { run(3); }

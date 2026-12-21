// V64: a compared pointer is read through first: one deleted earlier is refused by the delete rule
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <cstdio>
struct Node { int val = 0; Node* next = nullptr; };
void run() {
    topstack::Scope s;
    Node* a = topstack::heap_new<Node>(Node{1, nullptr});
    Node* b = a;
    topstack::heap_delete(a);
    Node* c = topstack::heap_new<Node>(Node{2, nullptr});
    if (b == c) { std::printf("reused\n"); }
}

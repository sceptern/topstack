// V98: a const pointer that may be null
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
struct Node { int v = 0; Node* next = nullptr; };
static int value(const Node* p) { return p->next->v; }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Scope sc;
    Node* p = topstack::heap_new<Node>(Node{4, nullptr}); if (!p) return;
    int x = value(p);
    std::cout << x;
}
int main() { root(9); return 0; }

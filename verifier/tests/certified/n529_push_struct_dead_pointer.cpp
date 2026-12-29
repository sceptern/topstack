// V100: the pointer in it points into a Scope that has ended
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Ref { Node* p = nullptr; int k = 0; };
void topstack_main(int n) {
    topstack::Scope s; topstack::GrowBuf<Ref> q; Ref r;
    if (n > 0) { topstack::Scope t; Node* a = topstack::heap_new<Node>(Node{1, nullptr}); r.p = a; if (!q.push(r)) return; }
    if (q.size() > 0) { Node* b = q[0].p; if (b != nullptr) { std::printf("%d\n", b->v); } }
}
int main() { topstack_main(1); return 0; }

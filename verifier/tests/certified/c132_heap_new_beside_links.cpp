// V68 (n143 before): heap_new in a file whose struct has links.
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

struct Node {
int value = 0;
topstack::OptRef<Node> next;
};

void run(int n) {
topstack::GrowBuf<Node> nodes;
Node* a = nodes.push(n, nullptr);
if (!a) return;
topstack::Scope s;
int* k = topstack::heap_new<int>(n);
*k = a->value;
}

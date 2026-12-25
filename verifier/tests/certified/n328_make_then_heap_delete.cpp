// V77: heap_delete of an object that make put on the stack.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/scratch.hpp>
struct Node { int v = 0; Node* l = nullptr; Node* r = nullptr; };
static Node* fresh(int v) { Node* n = topstack::make<Node>(Node{v, nullptr, nullptr}); if (!n) std::abort(); topstack::heap_delete(n); return nullptr; }
void topstack_main() { topstack::Scope s; Node* t = fresh(1); if (t != nullptr) { int v = t->v; std::printf("%d", v); } }
int main() { topstack_main(); }

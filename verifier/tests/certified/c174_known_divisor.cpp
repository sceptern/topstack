// V78: a division by a value that is known, beside pointers: the size of a table of lists.
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node { int key = 0; Node* next = nullptr; };
struct Ref { Node* p = nullptr; };
namespace {
class Map {
    topstack::GrowBuf<Ref> table; int size = 0;
public:
    Map(int n) { size = n; int k = 0; while (k < size) { if (!table.push(Ref{nullptr})) std::abort(); k = k + 1; } }
    void put(int k) { int h = k % size; Node* e = table[h].p; Node* n = topstack::heap_new<Node>(Node{k, e}); table[h].p = n; }
    int count(int k) { int h = k % size; int c = 0; Node* e = table[h].p; while (e != nullptr) { c = c + 1; e = e->next; } return c; }
};
}
void topstack_main() { topstack::Scope s; Map m(7); m.put(1); m.put(8); int c = m.count(1); std::printf("%d\n", c); }
int main() { topstack_main(); return 0; }

// V74: pointers read at a literal and at a computed index of a buffer, with a Str beside them (so
// only the direct pointer proof covers the file).
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Slot { int rank = 0; Node* p = nullptr; };
static Node* front(topstack::GrowBuf<Slot>& h) {
    if (h.size() < 1) return nullptr;
    Node* top = h[0].p;
    return top;
}
static Node* after(topstack::GrowBuf<Slot>& h, int i) {
    if (i < 0 || i + 1 >= static_cast<int>(h.size())) return nullptr;
    Node* n = h[i + 1].p;
    return n;
}
void run() {
    topstack::Scope s;
    topstack::GrowBuf<Slot> h;
    topstack::Str name = "heap ";
    for (int i = 0; i < 3; i++) {
        Node* n = topstack::heap_new<Node>(Node{i * 5, nullptr});
        if (!h.push(Slot{i, n})) return;
    }
    Node* a = front(h);
    Node* b = after(h, 1);
    name += "front";
    name.write(stdout);
    if (a != nullptr && b != nullptr) { int x = a->v; int y = b->v; std::printf(" %d %d\n", x, y); }
}
int main() { run(); return 0; }

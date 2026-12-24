// A pointer to a buffer that has ended, beside an index only the bounds prover can show.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Slot { Node* p = nullptr; };
static bool fill(topstack::GrowBuf<Slot>& all, int n) {
    topstack::GrowBuf<Node> own;
    for (int i = 0; i < n; i++) {
        Node* x = own.push(Node{i, nullptr});
        if (!x) return false;
        if (!all.push(Slot{x})) return false;
    }
    return true;
}
void run(int n) {
    topstack::GrowBuf<Slot> all;
    if (!fill(all, n)) return;
    int i = static_cast<int>(all.size()) - 1;
    while (i > 0) {
        int up = (i - 1) / 2;
        Node* a = all[up].p;
        if (a != nullptr) { int v = a->v; std::printf("%d\n", v); }
        i = up;
    }
}
int main() { run(5); return 0; }

// The mirror passes an object's pointer fields by value, so a helper that re-points one is not for Goose.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Ends { Node* head = nullptr; };
static void reset(Ends& e) { e.head = nullptr; }
void run(int n) {
    topstack::GrowBuf<Node> nodes;
    Ends e;
    Node* x = nodes.push(Node{3, nullptr});
    if (!x) return;
    e.head = x;
    if (e.head != nullptr) {
        reset(e);
        int k = n & 1;
        while (k < static_cast<int>(nodes.size()) && k > 0) { k = k / 2; }
        int v = e.head->v;
        std::printf("%d\n", v);
    }
}
int main() { run(1); return 0; }

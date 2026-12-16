#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// A struct with links lives in TopStack memory only: as a local, its link would be on
// the native stack, far from any TopStack target.
struct Node {
    int value = 0;
    topstack::OptRef<Node> next;
};

void local(int n) {
    topstack::GrowBuf<Node> a;
    Node* p = a.push(n, nullptr);
    if (!p) return;
    Node mine;
    mine.value = n;
}

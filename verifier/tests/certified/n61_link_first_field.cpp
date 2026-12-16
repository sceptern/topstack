#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// A link may not be the first field: a link from a node to itself would be offset 0,
// which an OptRef reads as null (a release build does not check).
struct Node {
    topstack::OptRef<Node> self;
    int value = 0;
};

void first(int n) {
    topstack::GrowBuf<Node> a;
    Node* p = a.push(nullptr, n);
    if (!p) return;
    p->self = p;
}

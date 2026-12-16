#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// A 4-byte link must stay within its own buffer: two buffers are on different
// TopStack stacks, 16 GB apart, so the offset would not fit (a release build stores
// garbage). Goose refuses a relative reference into another root.
struct Node {
    int value = 0;
    topstack::OptRef<Node> next;
};

void across(int n) {
    topstack::GrowBuf<Node> a;
    topstack::GrowBuf<Node> b;
    Node* p = a.push(n, nullptr);
    if (!p) return;
    Node* q = b.push(n, nullptr);
    if (!q) return;
    p->next = q;
}

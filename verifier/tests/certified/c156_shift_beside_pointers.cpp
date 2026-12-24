// V73: a shift by `n & 31` in a function that follows pointers: the count is always in range.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node { int mask = 0; Node* left = nullptr; Node* right = nullptr; };

static Node* build(int level) {
    if (level <= 0) return nullptr;
    int m = 1 << ((level + 40) & 31);
    int down = m >> (level & 15);
    Node* n = topstack::heap_new<Node>(Node{0, nullptr, nullptr});
    n->mask = m + down;
    Node* l = build(level - 1);
    n->left = l;
    Node* r = build(level - 2);
    n->right = r;
    return n;
}

void topstack_main() {
    topstack::Scope s;
    Node* root = build(5);
    if (root != nullptr) {
        int v = root->mask;
        std::printf("%d\n", v);
    }
}

int main() { topstack_main(); return 0; }

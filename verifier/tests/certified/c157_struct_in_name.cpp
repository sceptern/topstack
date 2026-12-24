// V73: a struct whose name ends in "struct" keeps its whole name.
#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct quad_struct { int mask = 0; quad_struct* left = nullptr; quad_struct* right = nullptr; };

static quad_struct* build(int level) {
    if (level <= 0) return nullptr;
    int m = level * 2;
    int down = m / 2;
    quad_struct* n = topstack::heap_new<quad_struct>(quad_struct{0, nullptr, nullptr});
    n->mask = m + down;
    quad_struct* l = build(level - 1);
    n->left = l;
    quad_struct* r = build(level - 2);
    n->right = r;
    return n;
}

void topstack_main() {
    topstack::Scope s;
    quad_struct* root = build(5);
    if (root != nullptr) {
        int v = root->mask;
        std::printf("%d\n", v);
    }
}

int main() { topstack_main(); return 0; }

// V84: The tree is made in a Scope of the task, so it is gone when the caller reads it.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Pair { int a = 0; int b = 0; };
struct Hold { Node* p = nullptr; int n = 0; };
struct Tree { int v = 0; Tree* l = nullptr; Tree* r = nullptr; };
static Tree* build(int d, int v) { Tree* n = topstack::make<Tree>(Tree{v, nullptr, nullptr}); if (!n) std::abort(); if (d > 0) { Tree* a = build(d - 1, v % 1000 * 2); Tree* b = build(d - 1, v % 1000 * 2 + 1); n->l = a; n->r = b; } return n; }
static int total_of(const Tree* n) { if (n == nullptr) { return 0; } int a = total_of(n->l); int b = total_of(n->r); return (n->v + a + b) % 1000; }
void topstack_main() {
    topstack::Scope s;
    Node* head = nullptr;
    for (int i = 0; i < 10; i++) { Node* n = topstack::make<Node>(Node{i, head}); if (!n) return; head = n; }
    topstack::GrowBuf<int> out; topstack::GrowBuf<int> in; topstack::GrowBuf<Pair> pairs; topstack::GrowBuf<Hold> holds;
    for (int i = 0; i < 400; i++) { if (!out.push(0)) return; if (!in.push(i)) return; if (!pairs.push(Pair{0, 0})) return; if (!holds.push(Hold{head, 0})) return; }
    int k = 2; int total = 0; Pair one{1, 2};
    topstack::GrowBuf<Tree*> trees; for (int j = 0; j < 50; j++) { if (!trees.push(nullptr)) return; } topstack::parallel_for(trees, [&](std::size_t i, Tree*& slot) { topstack::Scope mine; Tree* n = build(2, 1); slot = n; }); std::size_t j = 0; while (j < trees.size()) { Tree* p = trees[j]; if (p != nullptr) { total = total + p->v; } j = j + 1; }
    std::printf("%d\n", total);
}
int main() { topstack_main(); return 0; }

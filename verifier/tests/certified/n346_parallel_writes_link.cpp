// A shared node is written through an OptRef.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
#include <topstack/ref.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Pair { int a = 0; int b = 0; };
struct Hold { Node* p = nullptr; int n = 0; };
struct Link { int v = 0; topstack::OptRef<Link> next; };
void topstack_main() {
    topstack::Scope s;
    Node* head = nullptr;
    for (int i = 0; i < 10; i++) { Node* n = topstack::make<Node>(Node{i, head}); if (!n) return; head = n; }
    topstack::GrowBuf<int> out; topstack::GrowBuf<int> in; topstack::GrowBuf<Pair> pairs; topstack::GrowBuf<Hold> holds;
    for (int i = 0; i < 400; i++) { if (!out.push(0)) return; if (!in.push(i)) return; if (!pairs.push(Pair{0, 0})) return; if (!holds.push(Hold{head, 0})) return; }
    int k = 2; int total = 0; Pair one{1, 2};
    Link* l = topstack::make<Link>(); if (!l) return; l->next = l; topstack::parallel_for(out, [&](std::size_t i, int& slot) { if (l->next) { l->next->v = 1; } slot = 1; });
    std::printf("%d\n", total);
}
int main() { topstack_main(); return 0; }

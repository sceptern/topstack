// V84: An object with a destructor stays: the order would differ from the loop.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Pair { int a = 0; int b = 0; };
struct Hold { Node* p = nullptr; int n = 0; };
struct Dt { int v = 0; Dt* n = nullptr; ~Dt() { v = 0; } };
void topstack_main() {
    topstack::Scope s;
    Node* head = nullptr;
    for (int i = 0; i < 10; i++) { Node* n = topstack::make<Node>(Node{i, head}); if (!n) return; head = n; }
    topstack::GrowBuf<int> out; topstack::GrowBuf<int> in; topstack::GrowBuf<Pair> pairs; topstack::GrowBuf<Hold> holds;
    for (int i = 0; i < 400; i++) { if (!out.push(0)) return; if (!in.push(i)) return; if (!pairs.push(Pair{0, 0})) return; if (!holds.push(Hold{head, 0})) return; }
    int k = 2; int total = 0; Pair one{1, 2};
    topstack::GrowBuf<Dt*> ds; if (!ds.push(nullptr)) return; topstack::parallel_for(ds, [&](std::size_t i, Dt*& slot) { Dt* a = topstack::make<Dt>(Dt{1, nullptr}); if (!a) std::abort(); slot = a; });
    std::printf("%d\n", total);
}
int main() { topstack_main(); return 0; }

// V84: Ordinary code links other objects with OptRef while tasks keep some of a type no small link leads to.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
#include <topstack/ref.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Pair { int a = 0; int b = 0; };
struct Hold { Node* p = nullptr; int n = 0; };
struct Near { int v = 0; topstack::OptRef<Near> next; };
struct Bee { int v = 0; Bee* z = nullptr; };
void topstack_main() {
    topstack::Scope s;
    Node* head = nullptr;
    for (int i = 0; i < 10; i++) { Node* n = topstack::make<Node>(Node{i, head}); if (!n) return; head = n; }
    topstack::GrowBuf<int> out; topstack::GrowBuf<int> in; topstack::GrowBuf<Pair> pairs; topstack::GrowBuf<Hold> holds;
    for (int i = 0; i < 400; i++) { if (!out.push(0)) return; if (!in.push(i)) return; if (!pairs.push(Pair{0, 0})) return; if (!holds.push(Hold{head, 0})) return; }
    int k = 2; int total = 0; Pair one{1, 2};
    topstack::GrowBuf<Bee*> bs; if (!bs.push(nullptr)) return; topstack::parallel_for(bs, [&](std::size_t i, Bee*& slot) { Bee* a = topstack::make<Bee>(Bee{1, nullptr}); if (!a) std::abort(); slot = a; }); Near* y = topstack::make<Near>(1, nullptr); if (!y) return; Near* w = topstack::make<Near>(1, y); if (!w) return; w->next = y;
    std::printf("%d\n", total);
}
int main() { topstack_main(); return 0; }

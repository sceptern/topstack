// V84: Two kept nodes, perhaps on two stacks, are joined with an OptRef after the loop.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
#include <topstack/ref.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Pair { int a = 0; int b = 0; };
struct Hold { Node* p = nullptr; int n = 0; };
struct Near { int v = 0; topstack::OptRef<Near> next; };
void topstack_main() {
    topstack::Scope s;
    Node* head = nullptr;
    for (int i = 0; i < 10; i++) { Node* n = topstack::make<Node>(Node{i, head}); if (!n) return; head = n; }
    topstack::GrowBuf<int> out; topstack::GrowBuf<int> in; topstack::GrowBuf<Pair> pairs; topstack::GrowBuf<Hold> holds;
    for (int i = 0; i < 400; i++) { if (!out.push(0)) return; if (!in.push(i)) return; if (!pairs.push(Pair{0, 0})) return; if (!holds.push(Hold{head, 0})) return; }
    int k = 2; int total = 0; Pair one{1, 2};
    topstack::GrowBuf<Near*> nears; for (int j = 0; j < 50; j++) { if (!nears.push(nullptr)) return; } Near* first = topstack::make<Near>(0, nullptr); if (!first) return; topstack::parallel_for(nears, [&](std::size_t i, Near*& slot) { Near* a = topstack::make<Near>(1, nullptr); if (!a) std::abort(); slot = a; }); Near* p = nears[0]; Near* q = nears[1]; if (p != nullptr && q != nullptr) { p->next = q; }
    std::printf("%d\n", total);
}
int main() { topstack_main(); return 0; }

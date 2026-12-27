// V95: as c245, but a pointer into the table is written through
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
struct Edge { int from = 0; int to = 0; };
static void visit(topstack::GrowBuf<Edge>& es, topstack::GrowBuf<int>& seen, int u, int& count) {
    seen[u] = 1;
    count = count + 1; int* q = &seen[0]; if (count > 2) { *q = 7; }
    for (int i = 0; i < 4; i++) {
        int a = es[i].from; int b = es[i].to;
        if (a == u) { int s = seen[b]; int w = seen[0]; s = s + seen[w % 9]; if (s == 0) { visit(es, seen, b, count); } }
    }
}
void topstack_main() {
    topstack::Scope sc;
    topstack::GrowBuf<Edge> es; topstack::GrowBuf<int> seen;
    if (!es.push(Edge{0, 1})) std::abort(); if (!es.push(Edge{1, 2})) std::abort(); if (!es.push(Edge{2, 0})) std::abort(); if (!es.push(Edge{0, 3})) std::abort();
    for (int i = 0; i < 5; i++) { if (!seen.push(0)) std::abort(); }
    int count = 0; visit(es, seen, 0, count); std::printf("%d\n", count);
}
int main() { topstack_main(); return 0; }

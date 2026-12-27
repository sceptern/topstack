// V92: fields of structs in an array: `src` and `dst` are indexes, `weight` is not
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
struct Edge {
    int src = 0;
    int weight = 0;
    int dst = 0;
};
void topstack_main() {
    topstack::GrowBuf<Edge> e;
    if (!e.push(Edge{0, -7, 1})) return;
    if (!e.push(Edge{1, 90, 3})) return;
    if (!e.push(Edge{3, 5, 2})) return;
    topstack::GrowBuf<int> d;
    for (int k = 0; k < 4; k++) {
        if (!d.push(0)) return;
    }
    int n = 3;
    for (int i = 0; i < n; i++) {
        int u = e[i].src;
        int v = e[i].dst;
        int w = e[i].weight;
        d[v] = d[u] + w;
    }
    int r = d[2];
    std::printf("%d\n", r);
}
int main() {
    topstack_main();
    return 0;
}

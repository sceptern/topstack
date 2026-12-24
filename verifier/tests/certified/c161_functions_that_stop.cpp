// V76: functions with a result, void ones that print and bool predicates run out of memory with std::abort().
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
struct Node { int v = 0; Node* l = nullptr; Node* r = nullptr; };
static int fill(topstack::GrowBuf<int>& out, int n) {
    int k = 0;
    while (k < n) { if (!out.push(k * k)) std::abort(); k = k + 1; }
    return static_cast<int>(out.size());
}
static void show(topstack::GrowBuf<int>& a) {
    for (int x : a) { std::printf("%d ", x); }
    std::printf("\n");
}
static int total(int n) {
    topstack::GrowBuf<int> t;
    int k = fill(t, n);
    if (k > 1000) std::abort();
    show(t);
    int s = 0;
    for (int x : t) { s += x; }
    return s;
}
static bool even(int n) {
    topstack::GrowBuf<int> t;
    if (!t.push(n)) std::abort();
    return n % 2 == 0;
}
void topstack_main() {
    topstack::Scope scope;
    int s = total(10);
    bool e = even(s);
    if (e) { std::printf("even %d\n", s); }
    std::printf("%d\n", s);
}
int main() { topstack_main(); }

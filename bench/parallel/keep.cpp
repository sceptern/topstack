// Tasks build trees and the caller keeps them all: build in parallel, read in parallel, free.   ./keep [threads]
#include <topstack/parallel.hpp>
#include <topstack/ref.hpp>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <memory_resource>
#include <vector>
using namespace std; using C = chrono::steady_clock;
constexpr int D = 11; constexpr size_t N = 2000;                    // 2000 trees of 4095 nodes: 8.2 million
struct Node { long v; Node* l = nullptr; Node* r = nullptr; };
struct Near { int v; topstack::OptRef<Near> l, r; };
template <class M> static Node* build(int d, long v, const M& m) { Node* n = m(); n->v = v; if (d) { n->l = build(d - 1, v * 2, m); n->r = build(d - 1, v * 2 + 1, m); } return n; }
static Near* near(int d, long v) { Near* n = topstack::make<Near>(); n->v = int(v); if (d) { n->l = near(d - 1, v * 2); n->r = near(d - 1, v * 2 + 1); } return n; }
static long sum(const Node* n) { return n ? n->v + sum(n->l) + sum(n->r) : 0; }
static long sumn(const Near* n) { return n->v + (n->l ? sumn(n->l.get()) + sumn(n->r.get()) : 0); }
static void drop(Node* n) { if (n) { drop(n->l); drop(n->r); delete n; } }
static double ms(C::time_point a, C::time_point b) { return chrono::duration<double, milli>(b - a).count(); }
template <class F> static void show(const char* name, unsigned T, const F& once) {
    vector<array<double, 3>> r; long s = 0; for (int k = 0; k < 7; k++) { array<double, 3> t; s = once(t); r.push_back(t); }
    double m[3]; for (int i = 0; i < 3; i++) { vector<double> x; for (auto& t : r) x.push_back(t[i]); sort(x.begin(), x.end()); m[i] = x[3]; }
    printf("%2u threads  %-46s build %5.0f ms   read %4.0f ms   free %5.1f ms   all %5.0f ms   (%ld)\n", T, name, m[0], m[1], m[2], m[0] + m[1] + m[2], s); fflush(stdout);
}
int main(int c, char** v) {
    const unsigned most = c > 1 ? unsigned(atoi(v[1])) : 2;
    for (unsigned T = 1;; T = min(T * 2, most)) {
        topstack::set_parallel_threads(T);
        show("C++: new and delete", T, [](array<double, 3>& t) { topstack::GrowBuf<Node*> a; for (size_t i = 0; i < N; i++) (void)a.push(nullptr); auto t0 = C::now();
            topstack::parallel_for(a, [](size_t i, Node*& x) { x = build(D, long(i % 7 + 1), [] { return new Node{}; }); }); auto t1 = C::now();
            long s = topstack::parallel_sum(N, [&](size_t i) { return sum(a[i]); }); auto t2 = C::now(); topstack::parallel_for(a, [](size_t, Node*& x) { drop(x); }); t = {ms(t0, t1), ms(t1, t2), ms(t2, C::now())}; return s; });
        show("C++: std::pmr arena per tree", T, [](array<double, 3>& t) { vector<unique_ptr<pmr::monotonic_buffer_resource>> m(N); topstack::GrowBuf<Node*> a; for (size_t i = 0; i < N; i++) (void)a.push(nullptr); auto t0 = C::now();
            topstack::parallel_for(a, [&](size_t i, Node*& x) { m[i] = make_unique<pmr::monotonic_buffer_resource>(); auto* p = m[i].get(); x = build(D, long(i % 7 + 1), [p] { return new (p->allocate(sizeof(Node), alignof(Node))) Node{}; }); }); auto t1 = C::now();
            long s = topstack::parallel_sum(N, [&](size_t i) { return sum(a[i]); }); auto t2 = C::now(); topstack::parallel_for(a, [&](size_t i, Node*&) { m[i].reset(); }); t = {ms(t0, t1), ms(t1, t2), ms(t2, C::now())}; return s; });
        auto top = [](bool near_, array<double, 3>& t) { auto o = make_unique<topstack::Scope>(); topstack::GrowBuf<Node*> a; topstack::GrowBuf<Near*> b; for (size_t i = 0; i < N; i++) { (void)a.push(nullptr); (void)b.push(nullptr); } auto t0 = C::now(); 
            if (near_) topstack::parallel_for(b, [](size_t i, Near*& x) { x = near(D, long(i % 7 + 1)); }); else topstack::parallel_for(a, [](size_t i, Node*& x) { x = build(D, long(i % 7 + 1), [] { return topstack::make<Node>(); }); }); auto t1 = C::now();
            long s = topstack::parallel_sum(N, [&](size_t i) { return near_ ? sumn(b[i]) : sum(a[i]); }); auto t2 = C::now(); o.reset(); t = {ms(t0, t1), ms(t1, t2), ms(t2, C::now())}; return s; };
        show("C++: TopStack, make in the caller's Scope", T, [&](array<double, 3>& t) { return top(false, t); });
        show("C++: TopStack, the same with OptRef links", T, [&](array<double, 3>& t) { return top(true, t); });
        if (T == most) break;
    }
}

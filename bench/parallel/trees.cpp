// Many tasks, each building its own trees: ordinary new/delete against TopStack.   ./trees [threads]
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory_resource>
#include <thread>
#include <vector>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/parallel.hpp>
using namespace std; using C = chrono::steady_clock;
struct Node { long v; Node* l; Node* r; };
struct Small { int v = 0; topstack::OptRef<Small> l, r; };
template <class A> Node* build(int d, long v, A& make) { Node* n = make(); n->v = v; n->l = d ? build(d - 1, v * 2, make) : nullptr; n->r = d ? build(d - 1, v * 2 + 1, make) : nullptr; return n; }
long sum(Node* n) { return n ? n->v + sum(n->l) + sum(n->r) : 0; }
void drop(Node* n) { if (n) { drop(n->l); drop(n->r); delete n; } }
Small* small(int d, int v) { Small* n = topstack::make<Small>(); n->v = v; if (d) { n->l = small(d - 1, v * 2); n->r = small(d - 1, v * 2 + 1); } return n; }
long sum(Small* n) { long s = n->v; if (n->l) s += sum(&*n->l); if (n->r) s += sum(&*n->r); return s; }
int main(int c, char** v) {
    const int most = c > 1 ? atoi(v[1]) : 2, D = 11, jobs = 6000; atomic<long> total{0};
    for (int T = 1;; T = min(T * 2, most)) {
        auto run = [&](const char* name, auto job) { vector<double> r; for (int k = 0; k < 5; k++) { atomic<int> next{0}; total = 0; auto t0 = C::now(); vector<thread> w;
                auto work = [&] { long s = 0; for (int i; (i = next.fetch_add(1)) < jobs;) s += job(i); total += s; };
                for (int t = 1; t < T; t++) w.emplace_back(work); work(); for (auto& x : w) x.join(); r.push_back(chrono::duration<double, milli>(C::now() - t0).count()); }
            sort(r.begin(), r.end()); printf("%2d threads  %-44s %7.0f ms   (check %ld)\n", T, name, r[2], total.load()); fflush(stdout); };
        run("C++: new and delete", [&](int i) { auto m = [] { return new Node; }; Node* t = build(D, i % 7 + 1, m); long s = sum(t); drop(t); return s; });
        run("C++: std::pmr arena per task", [&](int i) { pmr::monotonic_buffer_resource a; auto m = [&] { return static_cast<Node*>(a.allocate(sizeof(Node), alignof(Node))); }; return sum(build(D, i % 7 + 1, m)); });
        run("C++: TopStack Scope + make", [&](int i) { topstack::Scope s; auto m = [] { return topstack::make<Node>(); }; return sum(build(D, i % 7 + 1, m)); });
        run("C++: TopStack Scope + make, OptRef links", [&](int i) { topstack::Scope s; return sum(small(D, i % 7 + 1)); });
        // The same with TopStack's own loop: it splits the work and keeps its threads.
        topstack::set_parallel_threads(unsigned(T));
        { vector<double> r; long sum_all = 0; for (int k = 0; k < 5; k++) { auto t0 = C::now();
              sum_all = topstack::parallel_sum(size_t(jobs), [&](size_t i) { topstack::Scope s; auto m = [] { return topstack::make<Node>(); }; return sum(build(D, long(i % 7 + 1), m)); });
              r.push_back(chrono::duration<double, milli>(C::now() - t0).count()); }
          sort(r.begin(), r.end()); printf("%2d threads  %-44s %7.0f ms   (check %ld)\n", T, "C++: TopStack parallel_sum + make", r[2], sum_all); }
        if (T == most) break; }
}

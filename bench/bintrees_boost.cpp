// bintrees with Boost.Container's pmr arena, boost::container::pmr::
// monotonic_buffer_resource (Boost 1.83), the same two ways as bintrees_pmr.cpp uses
// the standard library's:
//   VARIANT 0: a new resource per tree, getting its memory from new/delete.
//   VARIANT 1: one buffer, sized once, reused for every tree: each tree's resource
//              starts on the same buffer and never calls new/delete.
#include "bench.h"
#include <boost/container/pmr/global_resource.hpp>
#include <boost/container/pmr/monotonic_buffer_resource.hpp>
#include <cstddef>
#include <new>
#include <vector>
#ifndef MAXDEPTH
#define MAXDEPTH BENCH_N
#endif
namespace bpmr = boost::container::pmr;
static const int MINDEPTH = 4;
struct Node { Node* l; Node* r; };
static Node* make(bpmr::memory_resource& m, int d) {
    void* p = m.allocate(sizeof(Node), alignof(Node));
    if (d == 0) return new (p) Node{nullptr, nullptr};
    Node* l = make(m, d - 1); Node* r = make(m, d - 1);
    return new (p) Node{l, r};
}
static long long check(const Node* n) { if (!n->l) return 1; return 1 + check(n->l) + check(n->r); }
#if VARIANT == 1
static std::vector<std::byte> buf(sizeof(Node) << (MAXDEPTH + 2));
#endif
static long long tree_check(int d) {
#if VARIANT == 1
    bpmr::monotonic_buffer_resource m(buf.data(), buf.size(), bpmr::null_memory_resource());
#else
    bpmr::monotonic_buffer_resource m;
#endif
    return check(make(m, d));
}
int main() {
    emit(tree_check(MAXDEPTH + 1));
    bpmr::monotonic_buffer_resource longm;
    Node* lroot = make(longm, MAXDEPTH);
    for (int d = MINDEPTH; d <= MAXDEPTH; d += 2) {
        long long iters = 1LL << (MAXDEPTH - d + MINDEPTH), sum = 0;
        for (long long i = 0; i < iters; i++) sum += tree_check(d);
        emit(iters); emit(d); emit(sum);
    }
    emit(check(lroot));
}

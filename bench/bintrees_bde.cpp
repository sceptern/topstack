// bintrees with Bloomberg's sequential allocators (BDE 4.39.0.0, package bdlma): bump
// allocation in blocks that grow geometrically, from an upstream allocator (new/delete
// by default).
//   VARIANT 0: a new bdlma::SequentialAllocator per tree (the usual use, through its
//              virtual bslma::Allocator interface).
//   VARIANT 1: one SequentialAllocator for all the trees, rewind()ed after each: it keeps
//              its blocks and starts over.
//   VARIANT 2: a bdlma::BufferedSequentialAllocator per tree on one buffer, sized once and
//              reused (like bintrees_pmr.cpp's reused buffer).
//   VARIANT 3: bdlma::SequentialPool, the non-virtual layer under the allocator, one for
//              all the trees, rewind()ed after each: BDE's fastest way.
// The long-lived tree has its own SequentialAllocator for the whole run.
#include "bench.h"
#include <bdlma_bufferedsequentialallocator.h>
#include <bdlma_sequentialallocator.h>
#include <bdlma_sequentialpool.h>
#include <cstddef>
#include <new>
#include <vector>
#ifndef MAXDEPTH
#define MAXDEPTH BENCH_N
#endif
static const int MINDEPTH = 4;
struct Node { Node* l; Node* r; };
#if VARIANT == 3
using Alloc = BloombergLP::bdlma::SequentialPool;
#else
using Alloc = BloombergLP::bslma::Allocator;
#endif
static Node* make(Alloc& a, int d) {
    void* p = a.allocate(sizeof(Node));
    if (d == 0) return new (p) Node{nullptr, nullptr};
    Node* l = make(a, d - 1); Node* r = make(a, d - 1);
    return new (p) Node{l, r};
}
static long long check(const Node* n) { if (!n->l) return 1; return 1 + check(n->l) + check(n->r); }
#if VARIANT == 1
static BloombergLP::bdlma::SequentialAllocator reused;
#elif VARIANT == 2
static std::vector<char> buf(sizeof(Node) << (MAXDEPTH + 2));
#elif VARIANT == 3
static BloombergLP::bdlma::SequentialPool reused;
#endif
static long long tree_check(int d) {
#if VARIANT == 1 || VARIANT == 3
    long long c = check(make(reused, d));
    reused.rewind();
    return c;
#elif VARIANT == 2
    BloombergLP::bdlma::BufferedSequentialAllocator a(buf.data(), (int)buf.size());
    return check(make(a, d));
#else
    BloombergLP::bdlma::SequentialAllocator a;
    return check(make(a, d));
#endif
}
int main() {
    emit(tree_check(MAXDEPTH + 1));
#if VARIANT == 3
    BloombergLP::bdlma::SequentialPool longa;
#else
    BloombergLP::bdlma::SequentialAllocator longa;
#endif
    Node* lroot = make(longa, MAXDEPTH);
    for (int d = MINDEPTH; d <= MAXDEPTH; d += 2) {
        long long iters = 1LL << (MAXDEPTH - d + MINDEPTH), sum = 0;
        for (long long i = 0; i < iters; i++) sum += tree_check(d);
        emit(iters); emit(d); emit(sum);
    }
    emit(check(lroot));
}

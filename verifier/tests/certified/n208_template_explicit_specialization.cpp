// V45 (refused): an explicit specialization of a function template.
#include <cstdio>
#include <topstack/grow_buf.hpp>
template <class T> static int size_of_kind(T x) { return 1; }
template <> int size_of_kind<long long>(long long x) { return 2; }
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    long long w = n;
    int r = size_of_kind(n) + size_of_kind(w);
    std::printf("%d\n", r);
}

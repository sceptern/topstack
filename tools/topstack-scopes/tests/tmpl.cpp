#include <topstack/stack.hpp>
#include <cstdio>
static int* G;
template <bool Keep>
long work(int n) {                        // NO: work<true> keeps its array in G
    int* a = topstack::make_array<int>(n);
    for (int i = 0; i < n; i++) a[i] = i;
    if constexpr (Keep) G = a;
    return a[n - 1];
}
template <class T>
long sum_temp(int n) {                    // YES: no instantiation keeps anything
    T* a = topstack::make_array<T>(n);
    long s = 0; for (int i = 0; i < n; i++) { a[i] = T(i); s += long(a[i]); }
    return s;
}
int main() {
    std::printf("%ld %ld %ld %ld\n", work<false>(5), work<true>(6), sum_temp<int>(4), sum_temp<char>(3));
    std::printf("plain stack in use: %zu\n", topstack::plain_stack().used());
}

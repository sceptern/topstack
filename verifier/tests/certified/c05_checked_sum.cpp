#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Reads up to n numbers, keeps the positive ones, and sums them with overflow checks.
void sum_positive(int n) {
    topstack::GrowBuf<int> v;
    for (int k = 0; k < n; ++k) {
        int x = 0;
        if (!(std::cin >> x)) return;
        if (x > 0) {
            if (!v.push(x)) return;
        }
    }
    int sum = 0;
    int i = 0;
    while (i >= 0 && i < v.size()) {
        if (__builtin_add_overflow(sum, v[i], &sum)) return;
        if (__builtin_add_overflow(i, 1, &i)) return;
    }
    int last = -1;
    int j = 0;
    if (__builtin_sub_overflow(n, 1, &j)) return;
    if (j >= 0 && j < v.size()) {
        last = v[j];
    } else if (0 < v.size()) {
        last = v[0];
    } else {
        last = 0;
    }
}

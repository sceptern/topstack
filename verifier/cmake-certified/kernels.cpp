#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Reads n values (n from the caller) into a GrowBuf, then overwrites slot i if it exists.
void load(int n, int i) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        int x = 0;
        if (!(std::cin >> x)) return;
        if (!b.push(x)) return;
    }
    if (i >= 0 && i < b.size()) {
        int* p = &b[i];
        *p = 0;
    }
    if (n > 1) {
        b.truncate(1);
    }
}

void scratch_cell(int v) {
    topstack::Scope s;
    int* p = topstack::make<int>(v);
    if (!p) return;
    *p = 1;
}

// V6: char buffers, while loops and checked arithmetic.
// Builds "ab" repeated n times, then counts the 'b's; returns early on overflow.
void count_b(int n) {
    topstack::GrowBuf<char> s;
    for (int k = 0; k < n; k++) {
        if (!s.push('a')) return;
        if (!s.push('b')) return;
    }
    int count = 0;
    int i = 0;
    while (i < s.size()) {
        if (s[i] == 'b') {
            if (__builtin_add_overflow(count, 1, &count)) return;
        } else if (s[i] != 'a') {
            count = -1;
        }
        if (__builtin_add_overflow(i, 1, &i)) return;
    }
    int twice = 0;
    if (__builtin_mul_overflow(count, 2, &twice)) return;
}

#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Counts the 'a's in a char buffer with a while loop and checked arithmetic.
void text(int n) {
    topstack::GrowBuf<char> s;
    for (int k = 0; k < n; k++) {
        if (!s.push('a')) return;
    }
    int total = 0;
    int i = 0;
    while (i < s.size()) {
        if (s[i] == 'a') {
            if (__builtin_add_overflow(total, 1, &total)) return;
        } else if (i > 3) {
            total = 0;
        }
        if (__builtin_add_overflow(i, 1, &i)) return;
    }
    topstack::Scope r;
    char* c = topstack::make<char>('b');
    if (!c) return;
    char d = *c;
    if (0 < s.size()) {
        s[0] = d;
    }
    if (__builtin_mul_overflow(total, n, &total)) return;
}

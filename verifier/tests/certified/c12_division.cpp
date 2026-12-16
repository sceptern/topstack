#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Division and remainder: by a literal other than 0 and -1, or by a variable after the
// check `if (b <= 0) return;`, which rules out both division by zero and INT_MIN / -1.
void averages(int n, int parts) {
    topstack::GrowBuf<int> buckets;
    for (int i = 0; i < n; ++i) {
        if (!buckets.push(i * 7 % 10)) return;
    }
    int sum = 0;
    for (int i = 0; i < n; ++i) {
        if (i < buckets.size()) {
            sum = sum + buckets[i];
        }
    }
    int half = sum / 2;
    int odd = sum % 2;
    int per = 0;
    if (parts <= 0) return;
    per = sum / parts;
    int rest = 0;
    if (parts <= 0) return;
    rest = sum % parts;
    int idx = per / -3;
    if (idx >= 0 && idx < buckets.size()) {
        buckets[idx] = half + odd + rest;
    }
}

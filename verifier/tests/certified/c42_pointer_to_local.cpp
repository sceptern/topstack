#include <cstdio>
#include <topstack/grow_buf.hpp>

// V23: a pointer to a local (a scalar, a field of a local object) that is never
// re-pointed or handed on is another name for it.
struct Stats { int count = 0; int sum = 0; };

void tally(int n) {
    int best = 0;
    int* top = &best;
    Stats st;
    int* cnt = &st.count;
    topstack::GrowBuf<int> seen;
    for (int i = 0; i < n; i++) {
        int v = (i * 7) % 11;
        if (v > *top) *top = v;
        *cnt = *cnt + 1;
        st.sum = st.sum + v;
        if (!seen.push(v)) return;
    }
    if (top != nullptr) best = best + 1;
    int count = st.count;
    int sum = st.sum;
    std::printf("tally: best %d, count %d, sum %d\n", best, count, sum);
}

int main() {
    tally(9);
    return 0;
}

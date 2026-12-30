// V102: as c282, but the right half is read one element further
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static void merge(topstack::GrowBuf<int>& a, int l, int m, int r) {
    topstack::GrowBuf<int> L; topstack::GrowBuf<int> R;
    for (int i = l; i < m + 1; i++) { if (!L.push(a[i])) std::abort(); }
    for (int i = m + 1; i < r + 2; i++) { if (!R.push(a[i])) std::abort(); }
    int i = 0; int j = 0; int k = l;
    while (i < static_cast<int>(L.size()) && j < static_cast<int>(R.size())) {
        if (L[i] <= R[j]) { a[k] = L[i]; i++; } else { a[k] = R[j]; j++; }
        k++;
    }
    while (i < static_cast<int>(L.size())) { a[k] = L[i]; i++; k++; }
    while (j < static_cast<int>(R.size())) { a[k] = R[j]; j++; k++; }
}
static void msort(topstack::GrowBuf<int>& a, int l, int r) { if (l >= r) return; int m = l + (r - l) / 2; msort(a, l, m); msort(a, m + 1, r); merge(a, l, m, r); }
void topstack_main() { topstack::Scope s; topstack::GrowBuf<int> a; for (int i = 0; i < 9; i++) { if (!a.push(9 - i)) std::abort(); } msort(a, 0, static_cast<int>(a.size()) - 1); std::printf("%d\n", a[0]); }
int main() { topstack_main(); return 0; }

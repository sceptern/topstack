// V102: as c283, but k starts one later than the range that was counted
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static void merge(topstack::GrowBuf<int>& a, int l, int m, int r) {
int n = m + 1 - l; int k = l + 1; int i = 0; while (i < n) { a[k] = 1; k++; i++; }
}
void topstack_main(int l, int m, int r) { topstack::Scope s; topstack::GrowBuf<int> a; for (int i = 0; i < 9; i++) { if (!a.push(9 - i)) std::abort(); } if (l >= 0 && l <= m && m < 9) { merge(a, l, m, r); } std::printf("%d\n", a[0]); }
int main() { topstack_main(0, 1, 2); return 0; }

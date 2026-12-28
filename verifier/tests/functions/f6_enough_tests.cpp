// V98: which tests are enough. The division stands in ordinary C++ beside the proof, and its line was named: it needs its own.
// proved:
// open: topstack_main
// enough: 13:i>=0&&i<a.size() 14:size>0
#include <cstdio>
#include <topstack/grow_buf.hpp>
void topstack_main(int size) {
    topstack::GrowBuf<int> a;
    for (int i = 0; i < 10; i++) {
        if (!a.push(i)) return;
    }
    int sum = 0;
    for (int i = 0; i < size; i++) { sum += a[i]; }
    std::printf("%d %d\n", sum, sum / size);
}
int main() {
    int n = 0;
    if (std::scanf("%d", &n) == 1) topstack_main(n);
    return 0;
}

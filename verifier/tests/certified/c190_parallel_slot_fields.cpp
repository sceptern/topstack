// V86: two arrays and a number in each slot
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
struct Counts { int n[256] = {}; long long sum = 0; double w[4] = {}; };
void topstack_main() {
    topstack::GrowBuf<int> data;
    for (int i = 0; i < 1000000; i++) { if (!data.push(i * 7 % 1000)) return; }
    topstack::GrowBuf<Counts> parts;
    for (int i = 0; i < 64; i++) { if (!parts.push(Counts{})) return; }
    std::size_t step = data.size() / 64 + 1;
    topstack::parallel_for(parts, [&](std::size_t p, Counts& slot) {
        std::size_t i = p * step;
        std::size_t end = i + step;
        while (i < end && i < data.size()) {
            int b = data[i] & 255;
            if (b >= 0 && b < 256) { slot.n[b] = slot.n[b] + 1; slot.sum = slot.sum + b; } slot.w[2] = 1.5;
            i = i + 1;
        }
    });
    topstack::GrowBuf<int> total;
    for (int i = 0; i < 256; i++) { if (!total.push(0)) return; }
    topstack::parallel_for(total, [&](std::size_t b, int& slot) {
        std::size_t p = 0;
        while (p < parts.size()) { if (b < 256) { slot = slot + parts[p].n[b]; } p = p + 1; }
    });
    int a = total[3];
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }

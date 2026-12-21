#include <cstdio>

namespace {
struct P {
int a = 0;
int b = 0;
};
}

// Clean: a fresh object every iteration, freed at the end of the iteration.
void run(int n) {
int total = 0;
for (int i = 0; i < n; i++) {
P* q = new P{i, i * 2};
total = total + q->a * q->b;
delete q;
}
std::printf("%d\n", total);
}

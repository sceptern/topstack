#include <cstdio>

// Leaky but otherwise correct: nothing is ever deleted.
void run(int n) {
int total = 0;
for (int i = 0; i < n; i++) {
int* k = new int(i * i);
total = total + *k;
}
std::printf("%d\n", total);
}

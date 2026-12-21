#include <cstdio>

// Clean: every recursive call allocates its own temporary and frees it.
static int tri(int n) {
if (n <= 0) return 0;
int* t = new int(n);
int here = *t;
delete t;
return here + tri(n - 1);
}

void run(int n) {
std::printf("%d\n", tri(n));
}

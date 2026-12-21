#include <cstdio>

namespace {
struct Acc {
int total = 0;
int count = 0;
};
}

// Clean: the caller owns the object, a helper fills it in through a pointer.
static void add(Acc* a, int v) {
a->total = a->total + v;
a->count = a->count + 1;
}

void run(int n) {
Acc* a = new Acc{};
for (int i = 0; i < n; i++) {
add(a, i);
}
std::printf("%d %d\n", a->total, a->count);
delete a;
}

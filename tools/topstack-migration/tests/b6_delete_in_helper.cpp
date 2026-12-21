#include <cstdio>

namespace {
struct Acc {
int total = 0;
};
}

// Bug: a helper frees an object the caller still uses.
static void finish(Acc* a) {
std::printf("%d\n", a->total);
delete a;
}

void run(int n) {
Acc* a = new Acc{n};
finish(a);
a->total = a->total + 1;
std::printf("%d\n", a->total);
}

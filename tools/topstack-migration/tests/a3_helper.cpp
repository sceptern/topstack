#include <cstdio>

namespace {
struct Box {
int w = 0;
int h = 0;
};
}

// Clean: a helper allocates, works, frees, and returns a plain value.
static int area(int w, int h) {
Box* b = new Box{w, h};
int r = b->w * b->h;
delete b;
return r;
}

void run(int n) {
int s = 0;
for (int i = 0; i < n; i++) {
s = s + area(i, i + 1);
}
std::printf("%d\n", s);
}

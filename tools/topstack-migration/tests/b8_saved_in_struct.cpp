#include <cstdio>

namespace {
struct Holder {
int* item = nullptr;
};
}

// Bug: stores a pointer in a longer-lived object, frees it, then reads it through the holder.
void run(int n) {
Holder h;
for (int i = 0; i < n; i++) {
int* v = new int(i);
h.item = v;
delete v;
}
if (h.item != nullptr) {
std::printf("%d\n", *h.item);
}
}

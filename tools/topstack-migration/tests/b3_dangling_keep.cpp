#include <cstdio>

// Bug: keeps a pointer from inside the loop, frees it, then reads it after the loop.
void run(int n) {
int* keep = nullptr;
for (int i = 0; i < n; i++) {
int* q = new int(i);
keep = q;
delete q;
}
if (keep != nullptr) {
std::printf("%d\n", *keep);
}
}

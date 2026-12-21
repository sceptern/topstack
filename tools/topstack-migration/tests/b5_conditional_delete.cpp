#include <cstdio>

// Bug: frees on one path only, then reads on every path.
void run(int n) {
int* p = new int(n);
if (n > 3) {
delete p;
}
std::printf("%d\n", *p);
}

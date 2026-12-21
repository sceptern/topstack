#include <cstdio>

// Bug: frees the same object twice.
void run(int n) {
int* p = new int(n);
std::printf("%d\n", *p);
delete p;
delete p;
}

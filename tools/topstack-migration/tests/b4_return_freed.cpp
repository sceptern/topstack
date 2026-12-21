#include <cstdio>

// Bug: a helper frees the object and then returns the pointer to it.
static int* doubled(int n) {
int* p = new int(n);
*p = *p * 2;
delete p;
return p;
}

void run(int n) {
int* got = doubled(n);
if (got != nullptr) {
std::printf("%d\n", *got);
}
}

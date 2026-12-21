#include <cstdio>

// Bug: reads the object after deleting it.
void run(int n) {
int* p = new int(n);
delete p;
std::printf("%d\n", *p);
}

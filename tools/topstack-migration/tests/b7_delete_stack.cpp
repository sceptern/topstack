#include <cstdio>

// Bug: deletes something that was never made with new.
void run(int n) {
int x = n;
int* p = &x;
std::printf("%d\n", *p);
delete p;
}

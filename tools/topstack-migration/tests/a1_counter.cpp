#include <cstdio>

// Clean: allocate one int, use it, free it.
void run(int n) {
int* p = new int(n);
*p = *p + 1;
std::printf("%d\n", *p);
delete p;
}

// V106: a file with <emmintrin.h>, whose gcc version only gcc can read.
#include <emmintrin.h>
#include <cstdio>
#include <vector>
int main() {
    std::vector<int> v;
    for (int i = 0; i < 4; i++) v.push_back(i * i);
    int* p = new int(3);
    std::printf("%d %d\n", v[3], *p);
    delete p;
}

// V67: writes one past the end of its array. The tool adds no check: it leaves the program
// uncertified and names the line, which is the bug.
#include <cstdio>

int main() {
    int n = 4;
    int *a = new int[n];
    for (int i = 0; i <= n; i++) {
        a[i] = i;
        printf("%d\n", i);
    }
    delete[] a;
    return 0;
}

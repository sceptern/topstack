#include <cstdio>
#include <cstdlib>
#include <cstring>
int main() {
    int n = 20, l = 0;
    int *a = (int *)malloc(n * sizeof(int));
    for (int i = 0; i < n; i++) { a[i] = i * 7 % 11; if (a[i] > l) l = a[i]; }
    int m = l + 1;
    int *b = (int *)malloc(m * sizeof(int));
    memset(b, 0, m * sizeof(b[0]));
    for (int i = 0; i < n; i++) { int k = a[i]; if (k >= 0 && k < m) b[k]++; }
    for (int i = 0; i < m; i++) printf("%d ", b[i]);
    free(a); free(b);
    return 0;
}

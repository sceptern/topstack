// C forms in a program that is C++ already: a result through a pointer, an unused function, a block of
// its own, prototypes ahead of functions that print, a float argument, odd malloc sizes, OpenMP.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#ifdef _OPENMP
#include <omp.h>
#endif

typedef float REAL;
enum Mode { slow, fast = 4 };

void fill(int* a, int n);
void step(int* a, int n, long* total);
void show(int total);

int never_called(int* p) { return p[7]; }

void fill(int* a, int n) {
#pragma omp parallel for
    for (int i = 0; i < n; i++) a[i] = i * 3 % 11;
}

void step(int* a, int n, long* total) {
    *total = 0;
    for (int i = 0; i < n; i++) *total += a[i];
}

void show(int total) { printf("total %d\n", total); }

int main(int argc, char** argv) {
    int n = 20;
    REAL scale = 1.5f;
    int* a;
    int i;
    int* twice;
    if (argc > 1) { n = atoi(argv[1]); scale = atof(argv[2]); }
    if (n < 1 || n > 1000000) return 0;
    a = (int*)malloc(sizeof(long) * n);
    if (a == NULL) { fprintf(stderr, "no memory\n"); exit(1); }
    fill(a, n);
    long total = 0;
    step(a, n, &total);
    Mode m = total > 50 ? fast : slow;
    { int k = 0; for (k = 0; k < 2; ++k) total += (total > 90) ^ (k == 1); }
    for (int i = 0; i < 2; i++) total += m;
    i = (int)total;
    show(i);
    REAL half = scale / 2;
    printf("%d %.3f\n", m, half);
    twice = (int*)malloc((n - 1) * sizeof(int) * 2);     // (n - 1) keeps its brackets
    for (int i = 0; i < (n - 1) * 2; i++) twice[i] = i;
    int last = n > 1 ? twice[(n - 1) * 2 - 1] : 0;
    printf("%d\n", last);
    free(twice);
    free(a);
    return 0;
}

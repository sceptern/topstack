// V71: old spellings (register, .5, return(x), a line of stars), and a message that prints argv after
// the last test of it. Run short of memory, the converted program stops with std::abort() (V76).
#include <cstdio>
#include <cstdlib>
/*******************************/
static double half(register int x) { return(x * .5); }
/*******************************/
int main(int argc, char** argv) {
    int n = 6;
    if (argc > 1) n = atoi(argv[1]);
    const char* name = argv[0];
    if (n < 1 || n > 1000) { fprintf(stderr, "%s: bad size\n", name); exit(2); }
    double* a = (double*)malloc(n * sizeof(double));
    for (int i = 0; i < n; i++) a[i] = half(i);
    double s = 0;
    for (int i = 0; i < n; i++) s += a[i];
    if (s < 0) { free(a); return 0; }
    printf("%d %.2f\n", n, s);
    free(a);
    return 0;
}

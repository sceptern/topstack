// C habits: typedef struct, arrays at file scope from malloc, scanf into fields, FILE*, exit, math.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct Reading_ { float level; double scale; char kind; int n; } Reading;
#if !defined(USE_THREADS) && !defined(USE_OPENMP)
#define ROUNDS 3
#endif
Reading *data;
float *out;
int count;
float smooth(float x, double s) { return (float)(sqrt(x) * exp(-0.5 * s) + pow(s, 2)); }
void work(int n) { for (int r = 0; r < ROUNDS; r++) for (int i = 0; i < n; i++) out[i] = smooth(data[i].level, data[i].scale); }
int main() {
    FILE* f = fopen("/dev/stdin", "r");
    if (f == NULL) { printf("no input\n"); exit(1); }
    int rv = fscanf(f, "%d", &count);
    if (rv != 1) { count = 4; }
    if (count < 1 || count > 1000) { printf("bad count\n"); exit(1); }
    data = (Reading*)malloc(count * sizeof(Reading));
    out = (float*)malloc(count * sizeof(float));
    for (int i = 0; i < count; i++) {
        data[i].level = i + 1; data[i].scale = 0.25 * i; data[i].kind = 'a'; data[i].n = i;
        if (rv == 1 && fscanf(f, "%f %lf %c", &data[i].level, &data[i].scale, &data[i].kind) != 3) { printf("short\n"); exit(1); }
    }
    fclose(f);
    work(count);
    for (int i = 0; i < count; i++) printf("%.4f %d\n", out[i], (data[i].kind == 'a') ? 1 : 0);
    free(data); free(out);
    return 0;
}

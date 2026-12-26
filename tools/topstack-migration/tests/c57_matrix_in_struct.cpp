#include <stdio.h>
#include <stdlib.h>
struct Graph { int n; int **edges; };
static void make(struct Graph *g, int n) {
    g->n = n;
    g->edges = (int **)malloc(n * sizeof(int *));
    for (int i = 0; i < n; i++) {
        g->edges[i] = (int *)malloc(n * sizeof(int));
        for (int j = 0; j < n; j++) g->edges[i][j] = 1000;
        g->edges[i][i] = 0;
    }
}
static void add(struct Graph *g, int a, int b, int w) { if (a >= 0 && a < g->n && b >= 0 && b < g->n) g->edges[a][b] = w; }
static void warshall(struct Graph *g) {
    int n = g->n;
    int d[n][n];
    for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) d[i][j] = g->edges[i][j];
    for (int k = 0; k < n; k++) for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (d[i][k] + d[k][j] < d[i][j]) d[i][j] = d[i][k] + d[k][j];
    for (int i = 0; i < n; i++) { for (int j = 0; j < n; j++) printf("%d ", d[i][j]); printf("\n"); }
}
static void drop(struct Graph *g) { for (int i = 0; i < g->n; i++) free(g->edges[i]); free(g->edges); }
int main() {
    struct Graph g;
    make(&g, 4);
    add(&g, 0, 1, 3); add(&g, 1, 2, 4); add(&g, 2, 3, 1); add(&g, 3, 0, 9);
    warshall(&g);
    drop(&g);
    return 0;
}

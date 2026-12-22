// V66: arrays made with new[] and malloc: passed to functions, returned, freed, sorted, copied;
// a table made row by row; a global array; division by a variable.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>

int hits[12];

static void insertion(int *a, int n) {
    for (int i = 1; i < n; i++) {
        int key = a[i], j = i - 1;
        while (j >= 0 && a[j] > key) {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = key;
    }
}

// a new array that belongs to the caller
static int *prefix_sums(const int *a, int n) {
    int *s = new int[n + 1];
    s[0] = 0;
    for (int i = 0; i < n; i++) s[i + 1] = s[i] + a[i];
    return s;
}

static int lcs(const int *a, const int *b, int n, int m) {
    int **t = new int *[n + 1];
    for (int i = 0; i <= n; i++) {
        t[i] = new int[m + 1];
        memset(t[i], 0, sizeof(int) * (m + 1));
    }
    for (int i = 1; i <= n; i++)
        for (int j = 1; j <= m; j++) {
            if (a[i - 1] == b[j - 1])
                t[i][j] = t[i - 1][j - 1] + 1;
            else
                t[i][j] = std::max(t[i - 1][j], t[i][j - 1]);
        }
    int r = t[n][m];
    for (int i = 0; i <= n; i++) delete[] t[i];
    delete[] t;
    return r;
}

int main() {
    int a[] = {9, 4, 7, 1, 8, 2, 6}, n = sizeof(a) / sizeof(a[0]);
    int *copy = (int *)malloc(n * sizeof(int));
    for (int i = 0; i < n; i++) copy[i] = a[i];
    insertion(copy, n);
    int *sums = prefix_sums(copy, n);
    for (int i = 0; i <= n; i++) printf("%d ", sums[i]);
    printf("\n%d\n", lcs(a, copy, n, n));
    std::sort(a, a + n);
    for (int i = n - 1; i >= 0; i--) {
        int h = a[i];
        if (h >= 0 && h < 12) hits[h]++;          // the data decides h, so its author tests it
        printf("%d ", a[i] / (i + 2));
    }
    printf("\n%d %d\n", hits[9], hits[5]);
    delete[] sums;
    free(copy);
    return 0;
}

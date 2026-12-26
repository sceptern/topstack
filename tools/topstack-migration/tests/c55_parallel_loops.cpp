// OpenMP loops: which ones run on every core afterwards, and which stay on one thread.
#include <cstdio>
#include <cstdlib>
#include <vector>

#define N 60
double grid[N][N];
double next_grid[N][N];
int marks[400];
const double KEEP = 0.25;

// each step writes its own element, two loops into one buffer
void smooth() {
    int i, j;
#pragma omp parallel for private(j)
    for (i = 0; i < N; i++) {
        for (j = 0; j < N; j++) {
            double s = grid[i][j];
            if (i > 0 && j > 0 && i < N - 1 && j < N - 1) s = KEEP * (grid[i - 1][j] + grid[i + 1][j] + grid[i][j - 1] + grid[i][j + 1]);
            next_grid[i][j] = s;
        }
    }
}

// local buffers: rows times columns
long multiply(int n) {
    std::vector<int> a(n * n), b(n * n), c(n * n);
    for (int i = 0; i < n * n; i++) { a[i] = i % 7; b[i] = i % 5; }
#pragma omp parallel for collapse(2)
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            int sum = 0;
            for (int k = 0; k < n; k++) sum += a[i * n + k] * b[k * n + j];
            c[i * n + j] = sum;
        }
    long all = 0;
#pragma omp parallel for reduction(+ : all)
    for (int i = 0; i < n * n; i++) all += c[i];
    return all;
}

// a race: each step reads what the step before it writes
void running() {
#pragma omp parallel for
    for (int i = 1; i < 400; i++) marks[i] = marks[i - 1] + marks[i];
}

// a race: two steps may count in the same place
void count(std::vector<int>& bins, const std::vector<int>& v) {
#pragma omp parallel for
    for (int i = 0; i < (int)v.size(); i++) bins[v[i] & 15]++;
}

// three buffers: a parallel_for each, in this order, because the second reads what the first wrote
struct Points { int n; std::vector<double> x, v; std::vector<int> cell; };
void move(Points& p, double dt) {
#pragma omp parallel for
    for (int i = 0; i < p.n; i++) {
        if (i < (int)p.v.size()) p.v[i] = p.v[i] * 0.5 + dt;
        if (i < (int)p.x.size() && i < (int)p.v.size()) p.x[i] += p.v[i] * dt;
    }
}

// what a step uses is set after the write in it, and the pragma is in an #ifdef
int last_rows(int n) {
    std::vector<int> up(n * 4), sum(n * 4);
    for (int i = 0; i < n * 4; i++) up[i] = i % 11;
    int r, c, k;
#ifdef _OPENMP
#pragma omp parallel for private(r, c, k)
#endif
    for (r = 0; r < n; r++) {
        for (c = 0; c < 4; c++) {
            k = r * 4 + c;
            sum[k] = up[k] + r;
            if (sum[k] > 20) sum[k] = 20;
        }
    }
    int best = 0;
#pragma omp parallel for reduction(max : best)
    for (int i = 0; i < n * 4; i++) if (sum[i] > best) best = sum[i];
    return best * 1000 + sum[n * 4 - 1];
}

int main() {
    for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) grid[i][j] = (i * 31 + j * 17) % 100;
    smooth();
    double s = 0;
    for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) s += next_grid[i][j];
    printf("%.6f\n%ld\n", s, multiply(24));
    for (int i = 0; i < 400; i++) marks[i] = i % 3;
    running();
    std::vector<int> bins(16), v(1000);
    for (int i = 0; i < 1000; i++) v[i] = i * i % 97;
    count(bins, v);
    printf("%d %d %d\n", marks[399], bins[0], bins[15]);
    Points p{50, {}, {}, {}};
    for (int i = 0; i < 50; i++) { p.x.push_back(i); p.v.push_back(i % 4); p.cell.push_back(0); }
    move(p, 0.25);
    printf("%.6f %.6f %d\n", p.x[0], p.x[49], last_rows(30));
    return 0;
}

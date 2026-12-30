// V102: rows of a matrix: loops, calls, copies
#include <iostream>
#include <vector>
#include <algorithm>
typedef std::vector<std::vector<double>> Matrix;
double sum(const std::vector<double>& r) { double s = 0; for (double x : r) s += x; return s; }
void show(const Matrix& m) { for (const auto& row : m) { for (double x : row) { std::cout << x << " "; } std::cout << "\n"; } }
Matrix times(const Matrix& a, const Matrix& b) {
    int n = a.size(), m = b[0].size(), k = b.size();
    Matrix c(n, std::vector<double>(m));
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) for (int l = 0; l < k; l++) c[i][j] += a[i][l] * b[l][j];
    return c;
}
class Graph {
    int n; std::vector<std::vector<int>> adj;
public:
    Graph(int n_) : n(n_), adj(n_, std::vector<int>(n_, 0)) {}
    void edge(int a, int b) { adj[a][b] = 1; adj[b][a] = 1; }
    int degree(int a) const { int d = 0; for (int x : adj[a]) d += x; return d; }
};
int main() {
    Matrix a = {{1, 2}, {3, 4}}, b = {{5, 6}, {7, 8}};
    show(times(a, b)); Matrix c = times(a, a); c = times(c, b); show(c); Matrix d = c; d[0][0] = 1; show(d);
    std::cout << sum(d[1]) << "\n"; std::swap(d[0], d[1]); for (auto& row : d) row[0] *= 2; show(d);
    Graph g(4); g.edge(0, 1); g.edge(1, 2); for (int i = 0; i < 4; i++) std::cout << g.degree(i) << " "; std::cout << "\n";
}

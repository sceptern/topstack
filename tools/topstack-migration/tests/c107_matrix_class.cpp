// V102: a matrix class: operators, results by value, a constructor with a default argument, one object given twice
#include <iostream>
#include <string>
#include <vector>
class Matrix {
    int n, m; std::vector<double> a;
public:
    Matrix(int n, int m, double v = 0.0) : n(n), m(m), a(n * m, v) {}
    static Matrix identity(int k) { Matrix r(k, k); for (int i = 0; i < k; i++) r.at(i, i) = 1; return r; }
    double& at(int i, int j) { return a[i * m + j]; }
    double at(int i, int j) const { return a[i * m + j]; }
    double& operator()(int i, int j) { return a[i * m + j]; }
    Matrix operator*(const Matrix& o) const { Matrix r(n, o.m); for (int i = 0; i < n; i++) for (int j = 0; j < o.m; j++) { double s = 0; for (int k = 0; k < m; k++) s += at(i, k) * o.at(k, j); r.at(i, j) = s; } return r; }
    Matrix transpose() const { Matrix t(m, n); for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) t.at(j, i) = at(i, j); return t; }
    void print() const { for (int i = 0; i < n; i++) { for (int j = 0; j < m; j++) std::cout << at(i, j) << (j + 1 < m ? " " : "\n"); } }
};
Matrix power(Matrix b, int e) { Matrix r = Matrix::identity(2); while (e > 0) { if (e & 1) r = r * b; b = b * b; e >>= 1; } return r; }
int main() { Matrix a(2, 2, 1.0); a(1, 1) = 0; Matrix p = power(a, 10); p.print(); a.print(); Matrix q = p * a.transpose(); q.print(); }

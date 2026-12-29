#include <iostream>
#include <vector>
// V100: matrices as lists, by name of type, made by a function and handed on
typedef std::vector<double> Row;
typedef std::vector<Row> Matrix;
static std::vector<std::vector<int>> times(const std::vector<std::vector<int>>& a, const std::vector<std::vector<int>>& b) {
    std::vector<std::vector<int>> c(a.size(), std::vector<int>(b[0].size(), 0));
    for (size_t i = 0; i < a.size(); i++) for (size_t j = 0; j < b[0].size(); j++) for (size_t k = 0; k < b.size(); k++) c[i][j] += a[i][k] * b[k][j];
    return c;
}
static void show(const std::vector<std::vector<int>>& m) { for (size_t i = 0; i < m.size(); i++) { for (size_t j = 0; j < m[i].size(); j++) std::cout << m[i][j] << " "; std::cout << "|"; } std::cout << "\n"; }
static double trace(const Matrix& m) { double t = 0; for (unsigned i = 0; i < m.size(); i++) t += m[i][i]; return t; }
int main() {
    std::vector<std::vector<int>> a = {{1, 2, 3}, {4, 5, 6}}, b = {{1, 0}, {0, 1}, {2, 2}};
    auto c = times(a, b); show(c); std::vector<std::vector<int>> e = {{2, 1}, {1, 3}}; auto d = times(c, e); show(d); show(b);
    Matrix m(3, Row(3, 0.5)); m[1][1] = 2; std::cout << trace(m) << "\n";
    return 0;
}

#include <algorithm>
#include <cstdio>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <queue>
#include <set>
#include <sstream>
#include <stack>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>
using namespace std;
class Matrix { int r, c; vector<double> d; public: Matrix(int r, int c) : r(r), c(c), d(r * c, 0.0) {} double& at(int i, int j) { return d[i * c + j]; } double at(int i, int j) const { return d[i * c + j]; } int rows() const { return r; } int cols() const { return c; } Matrix mul(const Matrix& o) const { Matrix m(r, o.c); for (int i = 0; i < r; i++) for (int j = 0; j < o.c; j++) for (int k = 0; k < c; k++) m.at(i, j) += at(i, k) * o.at(k, j); return m; } };
int main() { Matrix a(2, 3), b(3, 2); for (int i = 0; i < 2; i++) for (int j = 0; j < 3; j++) { a.at(i, j) = i + j; b.at(j, i) = i * j; } Matrix c = a.mul(b); for (int i = 0; i < c.rows(); i++) { for (int j = 0; j < c.cols(); j++) cout << c.at(i, j) << " "; cout << endl; } }

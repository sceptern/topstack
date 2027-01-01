// V104: a class template with operator() that returns a reference, and a constructor's default T()
#include <algorithm>
#include <functional>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <map>
#include <numeric>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
template <typename T> class Matrix { std::vector<T> d; int r, c; public: Matrix(int r_, int c_, T v = T()) : d(r_ * c_, v), r(r_), c(c_) {} T& operator()(int i, int j) { return d[i * c + j]; } const T& operator()(int i, int j) const { return d[i * c + j]; } int rows() const { return r; } int cols() const { return c; } };
int main() { Matrix<int> m(2, 3); for (int i = 0; i < m.rows(); ++i) for (int j = 0; j < m.cols(); ++j) m(i, j) = i * j + 1; int s = 0; for (int i = 0; i < 2; ++i) for (int j = 0; j < 3; ++j) s += m(i, j); std::cout << s << '\n'; }

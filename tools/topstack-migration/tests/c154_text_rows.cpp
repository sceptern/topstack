#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
#include <initializer_list>
const std::vector<std::vector<std::string>> ENDS = {{"o", "as", "at"}, {"eo", "es", "et"}};
const std::vector<std::string> WHO = {"I", "you", "he"};
class matrix { size_t r_, c_; std::vector<double> v_; public: matrix(size_t r, size_t c) : r_(r), c_(c), v_(r * c) {} 
 matrix(size_t r, size_t c, std::initializer_list<double> v) : r_(r), c_(c), v_(v) {} size_t rows() const { return r_; } size_t cols() const { return c_; }
 const double& operator()(size_t i, size_t j) const { return v_[i * c_ + j]; } double& operator()(size_t i, size_t j) { return v_[i * c_ + j]; } };
matrix times(const matrix& a, const matrix& b) { matrix m(a.rows(), b.cols()); for (size_t i = 0; i < a.rows(); i++) for (size_t j = 0; j < b.cols(); j++) { double s = 0; for (size_t k = 0; k < a.cols(); k++) s += a(i, k) * b(k, j); m(i, j) = s; } return m; }
void print(const matrix& m) { for (size_t i = 0; i < m.rows(); i++) { for (size_t j = 0; j < m.cols(); j++) std::cout << m(i, j) << ' '; std::cout << '\n'; } }
void verb(int k, const std::string& stem) { for (unsigned i = 0; i < WHO.size(); ++i) std::cout << WHO[i] << ' ' << stem + ENDS[k][i] << '\n'; }
void test(const matrix& matrix) { print(times(matrix, matrix)); }
struct P { std::string a, b; };
int main() { verb(0, "am"); verb(1, "vid"); matrix matrix(2, 2, {1, 2, 3, 4}); test(matrix); const std::vector<P> ps = {{"x", "y"}, {"z", "w"}}; std::for_each(ps.begin(), ps.end(), [](const P& p) { std::cout << p.a << p.b << ' '; }); std::cout << '\n'; }

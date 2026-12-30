// V102: matrices as fields and results
#include <iostream>
#include <vector>
#include <algorithm>
#include <iterator>
#include <cmath>
using Mat = std::vector<std::vector<double>>;
void pr(const std::vector<double>& v) { for (size_t i = 0; i < v.size(); i++) std::cout << v[i] << (i + 1 < v.size() ? ", " : "\n"); }
void pr2(const Mat& m) { for (size_t i = 0; i + 1 < m.size(); i++) { pr(m[i]); } pr(m.back()); }
Mat reduce(Mat a) {
    int n = a.size();
    for (int c = 0; c < n; c++) {
        int p = c;
        for (int r = c + 1; r < n; r++) if (std::abs(a[r][c]) > std::abs(a[p][c])) p = r;
        std::vector<double> t = a[c]; a[c] = a[p]; a[p] = t;
        for (int r = c + 1; r < n; r++) { const auto& top = a[c]; double f = a[r][c] / top[c]; for (size_t k = 0; k < a[r].size(); k++) a[r][k] -= f * top[k]; }
    }
    return a;
}
struct Net { std::vector<std::vector<double>> w; std::vector<double> run(const std::vector<double>& in) { std::vector<double> out; for (auto& row : w) { double s = 0; for (size_t i = 0; i < row.size(); i++) s += row[i] * in[i]; out.push_back(s); } return out; } };
int main() {
    Mat a = {{2, 1, -1, 8}, {-3, -1, 2, -11}, {-2, 1, 2, -3}};
    pr2(a); Mat b = reduce(a); pr2(b); pr2(a);
    Net n; n.w = a; pr(n.run({1, 2, 3, 4}));
    std::vector<int> x = {1, 2, 4, 6}, y = {2, 3, 6, 9}, z; std::set_intersection(x.begin(), x.end(), y.begin(), y.end(), std::back_inserter(z));
    std::vector<int> q, r; std::set_union(x.begin(), x.end(), y.begin(), y.end(), std::back_inserter(q)); std::set_difference(x.begin(), x.end(), y.begin(), y.end(), std::back_inserter(r));
    for (int v : z) std::cout << v << " "; for (int v : q) std::cout << v << " "; for (int v : r) std::cout << v << " "; std::cout << "\n";
}

// V105: main ends with a library call as its exit status; bool elements written as numbers; a resize to the sum of two lengths.
#include <cstdio>
#include <cstdlib>
#include <vector>

std::vector<unsigned long> times(const std::vector<unsigned long>& a, const std::vector<unsigned long>& b) {
    std::vector<unsigned long> r;
    r.resize(a.size() + b.size());
    for (std::size_t i = 0; i < a.size(); i++)
        for (std::size_t j = 0; j < b.size(); j++) r[i + j] += a[i] * b[j];
    return r;
}

int main() {
    static const bool mask[2][3] = {{1, 0, 1}, {0, 1, 0}};
    int n = 2;
    std::vector<bool> on = {1, 0, true};
    on.push_back(n);
    int k = 0;
    for (int i = 0; i < 2; i++) for (int j = 0; j < 3; j++) if (mask[i][j]) k++;
    for (std::size_t i = 0; i < on.size(); i++) if (on[i]) k = k + 10;
    std::vector<unsigned long> a = {1, 2, 3}, b = {4, 5};
    std::vector<unsigned long> c = times(a, b);
    for (unsigned long x : c) std::printf("%lu ", x);
    std::printf("%d\n", k);
    std::fflush(stdout);
    return std::system("echo paused");
}

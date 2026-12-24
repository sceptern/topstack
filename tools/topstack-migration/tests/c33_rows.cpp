#include <iostream>
#include <vector>
using Row = std::vector<int>;
std::vector<std::vector<int>> pieces(const std::vector<int>& v) {
    std::vector<std::vector<int>> out;
    std::vector<int> run;
    for (int x : v) {
        if (!run.empty() && x < run.back()) { out.push_back(run); run.clear(); }
        run.push_back(x);
    }
    if (!run.empty()) out.push_back(run);
    return out;
}
void show(const std::vector<int>& r) { for (int x : r) std::cout << x << " "; std::cout << "| "; }
int main() {
    std::vector<int> v = {1, 4, 2, 3, 9, 5, 5, 1};
    std::vector<std::vector<int>> p = pieces(v);
    for (const std::vector<int>& r : p) show(r);
    std::cout << p.size() << "\n";
    std::vector<std::vector<int>> t = {{1}, {2, 3}, {4, 5, 6}};
    t.push_back({7, 8, 9, 10});
    int s = 0;
    for (size_t i = 0; i < t.size(); i++)
        for (size_t j = 0; j < t[i].size(); j++) s += t[i][j] * (int)(i + 1);
    t[1][0] = 20;
    show(t[1]);
    std::cout << s << std::endl;
    return 0;
}

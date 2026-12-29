// V100: a loop variable of more than one letter, and a vector result beside a default argument
#include <iostream>
#include <vector>
static int twice(int number) { return number * 2; }
static std::vector<int> up_to(int n, int offset = 0) { std::vector<int> r; for (int i = 0; i < n; i++) r.push_back(i + offset); return r; }
int main() {
    const std::vector<int> examples = {3, 1, 4};
    for (const int& example : examples) { int shown = twice(example); std::cout << shown << " "; }
    std::vector<int> a = up_to(3), b = up_to(2, 10);
    for (int value : a) { std::cout << twice(value) << " "; }
    for (int value : b) { std::cout << twice(value) << " "; }
    std::cout << "\n";
    return 0;
}

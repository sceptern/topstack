// V105: a function or lambda handed to a function with default arguments.
#include <cstdio>
#include <functional>
int sum(const std::function<int(int)>& f, int n, int step = 1, int from = 0) { int s = 0; for (int i = from; i < n; i += step) s += f(i); return s; }
int main() { int k = 3; printf("%d %d %d %d\n", sum([](int x) { return x * x; }, 5), sum([&](int x) { return x + k; }, 5, 2, 1), sum([&](int x) { return x - k; }, 5), sum([](int x) { return x; }, 9, 3)); }

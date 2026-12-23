// A return inside a lambda leaves the lambda, not the function around it.
#include <cstdio>
#include <functional>
static int apply(const std::function<int(int)>& f, int x) { return f(x); }
static bool any(int n) {
    bool found = false;
    auto test = [&](int v) { if (v == 3) { found = true; return true; } return false; };
    for (int i = 0; i < n; i++) if (test(i)) break;
    return found;
}
int main() {
    std::printf("%d %d %d\n", any(2), any(5), apply([](int v) { if (v < 0) return -v; return v * 2; }, 21));
    return 0;
}

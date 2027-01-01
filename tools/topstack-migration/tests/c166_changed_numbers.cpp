// V105: `const int& n` that the function changes through something else has to stay a reference.
#include <cstdio>
#include <vector>
struct Case { int n; int m; };
static int field(const int& n, Case& c) { c.n = 50; return n; }
static int whole(const int& n, Case& c) { Case d{70, 1}; c = d; return n; }
static int deep(const int& n, Case* c) { c->n++; return n; }
static int own(const int& n) { Case c{1, 2}; c.n = 9; return n + c.n; }
static int held(const int& n, int k) { int* p = nullptr; (void)p; return n + k; }
static int element(const int& n, std::vector<int>& v) { v[0] = 8; return n; }
int main() {
    Case c{3, 4}; std::vector<int> v = {1, 2};
    int a = field(c.n, c); int b = whole(c.n, c); int d = deep(c.n, &c); int e = own(c.n); int f = held(c.m, 2); int g = element(v[0], v);
    printf("%d %d %d %d %d %d %d\n", a, b, d, e, f, g, c.n);
}

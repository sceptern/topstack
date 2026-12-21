#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V28: a helper that opens a Scope runs in a block of its own in the model, so the
// Scope closes when the helper returns, whatever the call does with the result.
struct V {
int a = 0;
int b = 0;
};

static bool fill(int& out, int n) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
out = *p + 1;
return true;
}

static int* first_positive(topstack::GrowBuf<int>& b) {
topstack::Scope s;
for (int i = 0; i < 100; i++) {
if (i < b.size() && b[i] > 0) {
int* q = &b[i];
return q;
}
}
return nullptr;
}

static int twice(int n) {
topstack::Scope s;
int r = n * 2;
return r;
}

static V pair(int n) {
topstack::Scope s;
V v{n, n + 1};
return v;
}

void run(int n) {
topstack::GrowBuf<int> b;
int x = 0;
if (!fill(x, n % 100)) return;
if (!fill(x, 3)) return;
int y = twice(x);
if (x > 0) {
y = twice(y);
}
V v = pair(y % 50);
if (!b.push(x)) return;
if (!b.push(v.a + v.b)) return;
int* q = first_positive(b);
if (q != nullptr) {
*q = *q + 1;
}
}

#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

struct P {
int x = 0;
char c = 'a';
};
struct Bag {
topstack::GrowBuf<int> items;
int count = 0;
int* last = nullptr;
};

static bool add(Bag& s, int v) {
if (!s.items.push(v)) return false;
s.count = s.count + 1;
return true;
}

static bool fill(topstack::GrowBuf<P>& b, int n, int& total) {
for (int k = 0; k < n; k++) {
if (!b.push(P{k, 'b'})) return false;
total = total + k;
}
return true;
}

void run(int n, int i) {
topstack::GrowBuf<P> b;
int total = 0;
if (!fill(b, n, total)) return;
if (i >= 0 && i < b.size()) {
P* p = &b[i];
p->x = p->x * 2;
int* q = &p->x;
*q = *q + 1;
char ch = b[i].c;
}
Bag g;
if (!add(g, total)) return;
if (0 < 1) {
int* r = &g.items[0];
g.last = r;
}
if (g.last != nullptr) {
*g.last = 9;
}
topstack::Scope s;
P* m = topstack::make<P>(P{4, 'c'});
if (!m) return;
int mx = m->x;
}

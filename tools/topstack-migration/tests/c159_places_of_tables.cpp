// V105: a constant table that a function gives a place of, or the address of: the table may not end with the function. Converted wrong before.
#include <cstdio>
struct Rate { int from; double pay; };
const Rate rates[] = {{0, 1.5}, {10, 2.5}, {20, 4.0}};
const Rate& rate(int n) { for (int i = 2; i > 0; i--) if (n >= rates[i].from) return rates[i]; return rates[0]; }
const Rate* find(int n) { for (int i = 0; i < 3; i++) if (rates[i].from == n) return &rates[i]; return nullptr; }
int main() { int s = 0; for (int i = 0; i < 30; i += 7) { const Rate& r = rate(i); s += i; printf("%d %.1f %.1f\n", r.from, r.pay, rate(i + 5).pay); } const Rate* p = find(10); if (p) printf("%.1f %d\n", p->pay, s); }

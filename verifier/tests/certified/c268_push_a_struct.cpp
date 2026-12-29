// V100: push of a struct variable, of an element, and of one with a text
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/str.hpp>
struct R { long a = 0; long b = 0; };
struct N { topstack::Str name; int k = 0; };
static R mk(long a, long b) { R r; r.a = a; r.b = b; return r; }
void topstack_main(int n) {
    topstack::GrowBuf<R> v; R t = mk(2, 4); if (!v.push(t)) return; if (!v.push(R{1, 2})) return; if (!v.push(v[1])) return;
    topstack::GrowBuf<N> w; N m; m.name = "abc"; m.k = n; if (!w.push(m)) return; m.name = "x";
    long s = 0; for (int i = 0; i < v.size(); i++) { s = s * 10 + v[i].a; }
    topstack::Str z = w[0].name; char c = 'z'; if (z.size() > 2) { c = z[2]; } std::printf("%ld %c\n", s, c);
}
int main() { topstack_main(1); return 0; }

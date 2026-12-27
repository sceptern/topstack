// V91: one family's method calls another family's
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Ink { int c = 1; virtual int tone(int k) const { return c + k; } };
struct Pen { int w = 0; Ink* ink = nullptr; virtual int draw(int k) const { return w; } };
struct Red : Ink { int tone(int) const override { return 9; } };
struct Fat : Pen { int draw(int k) const override { const Ink* i = ink; if (i == nullptr) { return 0; } int t = i->tone(k); return t * 2 + w; } };
}
void topstack_main() {
    topstack::Scope s;
    Red* r = topstack::make<Red>(); if (!r) return; Fat* f = topstack::make<Fat>(); if (!f) return; f->ink = r; f->w = 1; Pen* p = f; int a = p->draw(3);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }

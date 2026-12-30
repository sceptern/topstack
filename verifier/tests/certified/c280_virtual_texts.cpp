// V102: texts as results, parameters and fields of a class with virtual functions
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/str.hpp>
namespace {
class Shape { protected: topstack::Str label; int size; public: Shape(topstack::Str l, int n) : label(l), size(n) {} virtual topstack::Str name() const { return label; } virtual int area() const = 0; virtual topstack::Str greet(topstack::Str who) const { topstack::Str t = who; t += ", "; t += label; return t; } };
class Circle : public Shape { public: explicit Circle(int r) : Shape("circle", r) {} int area() const override { return 3 * size; } };
class Square : public Shape { topstack::Str note; public: explicit Square(int w) : Shape("square", w) { note = "!"; } topstack::Str name() const override { topstack::Str t = label; t += note; return t; } int area() const override { return 2 * size; } };
}
struct Slot { Shape* p = nullptr; };
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<Slot> v;
    Shape* a = topstack::heap_new<Circle>(2); if (!v.push(Slot{a})) std::abort();
    Shape* b = topstack::heap_new<Square>(5); if (!v.push(Slot{b})) std::abort();
    for (int i = 0; i < 2; i++) {
        Shape* q = v[i].p; if (q == nullptr) std::abort();
        topstack::Str n = q->name(); n.write(stdout);
        topstack::Str g = q->greet("hello"); g.write(stdout);
        int k = q->area(); std::printf(" %d\n", k);
    }
}
int main() { topstack_main(); return 0; }

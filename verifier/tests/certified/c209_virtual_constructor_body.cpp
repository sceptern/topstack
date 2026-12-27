// V93: constructors that set their fields in the body
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
class Shape { protected: double x; double y; int uses; public: Shape(double px, double py) { x = px; y = py; uses = 0; note(); } void note() { uses = uses + 1; } virtual double area() const = 0; virtual ~Shape() {} double where() const { return x + y; } int used() const { return uses; } };
class Circle : public Shape { double r; public: Circle(double px, double py, double radius) : Shape(px, py), r(radius) {} double area() const override { return 3.0 * r * r; } };
class Rect : public Shape { double w; double h; public: Rect(double px, double py, double a, double b) : Shape(px, py) { w = a; h = b; note(); } double area() const override { return w * h; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* p = nullptr; Circle* c = topstack::make<Circle>(1.0, 2.0, 3.0); if (c == nullptr) { return; } Rect* q = topstack::make<Rect>(1.0, 1.0, 2.0, 4.0); if (!q) { return; } p = c; double a1 = p->area(); double w1 = p->where(); p = q; double a2 = p->area(); int u = p->used(); std::printf("%.1f %.1f %.1f %d\n", a1, w1, a2, u);
}
int main() { topstack_main(); return 0; }

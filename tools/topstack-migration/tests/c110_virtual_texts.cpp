// V102: a vector of smart pointers to a class family with virtual texts
#include <iostream>
#include <memory>
#include <vector>
#include <string>
class Shape { public: virtual ~Shape() = default; virtual double area() const = 0; virtual std::string name() const = 0; };
class Circle : public Shape { double r; public: explicit Circle(double r) : r(r) {} double area() const override { return 3.14159 * r * r; } std::string name() const override { return "circle"; } };
class Rect : public Shape { double w, h; public: Rect(double w, double h) : w(w), h(h) {} double area() const override { return w * h; } std::string name() const override { return "rect"; } };
int main() {
    std::vector<std::unique_ptr<Shape>> v; v.push_back(std::make_unique<Circle>(2)); v.push_back(std::make_unique<Rect>(3, 4)); v.emplace_back(new Rect(1, 2));
    double t = 0; for (const auto& s : v) { std::cout << s->name() << " " << s->area() << "\n"; t += s->area(); } std::cout << t << "\n";
}

// V97: `= default` copies and moves, which a class has by itself
#include <cstdio>
class Point {
  public:
    Point(int a, int b) : x(a), y(b) {}
    Point(const Point&) = default;
    Point& operator=(const Point&) = default;
    Point(Point&&) = default;
    Point &operator=(Point &&) = default;
    int sum() const { return x + y; }
  private:
    int x; int y;
};
int main() { Point p(1, 2); Point q(3, 4); q = p; int s = q.sum(); std::printf("%d\n", s); return 0; }

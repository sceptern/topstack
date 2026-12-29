// V100: objects made on the way get a name, and const on a result by value goes
#include <iostream>
#include <string>
#include <vector>
class Frac {
public:
    Frac(long n, long d) : num(n), den(d) {}
    Frac(long n) : num(n), den(1) {}
    Frac times(const Frac& o) const { return Frac(num * o.num, den * o.den); }
    Frac minus(const Frac& o) const { return Frac(num * o.den - o.num * den, den * o.den); }
    const std::string text() const { return std::to_string(num) + "/" + std::to_string(den); }
    long top() const { return num; }
private:
    long num, den;
};
static Frac twice(const Frac& f) { std::cout << "t"; return f.times(Frac(2)); }
int main() {
    Frac a(3, 4), b(5, 6);
    Frac c = a.times(b).minus(Frac(1, 8));
    std::cout << c.text() << " " << a.times(Frac(7, 2)).top() << "\n";
    Frac d = twice(twice(a)).minus(b.times(Frac(1, 3)));
    std::cout << d.text() << "\n";
    std::vector<int> v = {1, 2, 3}; int s = 0;
    for (int item : v) { s += static_cast<int>(a.times(Frac(item)).top()); }
    std::cout << s << "\n";
    return 0;
}

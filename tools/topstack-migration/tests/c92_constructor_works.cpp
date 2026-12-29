// V100: a constructor that does something, called in the class's own methods
#include <iostream>
#include <numeric>
#include <vector>
class Rational {
public:
    Rational(long n, long d) : num(n), den(d) { long g = std::gcd(num, den); if (g != 0) { num /= g; den /= g; } }
    Rational(long n) : num(n), den(1) {}
    Rational add(const Rational& o) const { return Rational(num * o.den + o.num * den, den * o.den); }
    Rational times(const Rational& o) const { Rational r(num * o.num, den * o.den); return r; }
    Rational flip() const { return {den, num}; }
    Rational half() const { return times(Rational(1, 2)); }
    void show() const { std::cout << num << "/" << den << " "; }
private:
    long num, den;
};
static Rational sum(const std::vector<Rational>& v) { Rational s(0); for (const Rational& r : v) { s = s.add(r); } return s; }
int main() {
    std::vector<Rational> v = {Rational(2, 4), Rational(3, 9), Rational(5)};
    sum(v).show(); v[0].times(v[1]).show(); v[1].flip().show(); v[2].half().add(Rational(6, 4)).show();
    std::cout << "\n";
    return 0;
}

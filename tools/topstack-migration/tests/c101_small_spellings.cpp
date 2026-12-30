// V101: word operators, `int x{5};`, constexpr functions, a bool beside a number, a small unsigned beside an unsigned, a statement that does nothing.
#include <cstdint>
#include <iostream>
#include <vector>
constexpr int side{4};
constexpr int twice(int x) { return 2 * x; }
constexpr int area(int x) { return x * twice(x); }
constexpr int five(int x) { return x + 3; }
struct Day { std::uint8_t day; std::uint8_t month; };
int main() {
    int table[five(2)] = {1, 0, 1, 1, 0};
    int ok{0};
    std::vector<int> a(side, 1);
    a[0] = 5; a[1] = 6;
    a[0], a[1];
    for (int i = 0; i < 5 and not (i > 3); i++) { if ((a[i] == 1) == table[i] or i == 3) ok++; }
    unsigned total = 7; Day d{200, 3};
    total = total + d.day - 1;
    std::uint16_t top = 9; std::uint64_t i = 1, s = 0;
    while (i <= top) { s += i; ++i; }
    std::cout << ok << " " << area(3) << " " << total << " " << s << " and not or\n";
    return 0;
}

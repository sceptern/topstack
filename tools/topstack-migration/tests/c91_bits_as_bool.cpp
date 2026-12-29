// V100: `return d & mask;` as a bool: the mask's cast closes before the comparison with 0
#include <iostream>
#include <vector>
class Bits {
    std::vector<unsigned long> data;
public:
    explicit Bits(int n) : data(n) {}
    void add(unsigned long x) { data[x / 8] |= 1 << (x % 8); }
    bool contains(unsigned long x) { return data[x / 8] & (1 << (x % 8)); }
};
static bool either(int a, unsigned b) { return a | b; }
int main() {
    Bits b(4); b.add(3); b.add(15); b.add(16);
    int hits = 0;
    for (unsigned long x = 0; x < 32; x++) { if (b.contains(x)) { hits++; std::cout << x << " "; } }
    bool six = 6 & 2;
    std::cout << hits << six << either(0, 0) << either(4, 0) << "\n";
    return 0;
}

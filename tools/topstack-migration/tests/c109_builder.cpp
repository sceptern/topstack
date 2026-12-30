// V102: methods that give *this back, one after another
#include <iostream>
#include <string>
#include <vector>
class Builder { std::vector<int> v; int k = 1; public: Builder& scale(int f) { k = f; return *this; } Builder& add(int x) { if (x < 0) return *this; v.push_back(x * k); return *this; } int sum() const { int s = 0; for (int x : v) s += x; return s; } };
int main() { Builder b; b.add(1).scale(3).add(2).add(-5); b.add(7); std::cout << b.sum() << "\n"; Builder c = b; c.add(100); std::cout << b.sum() << " " << c.sum() << "\n"; }

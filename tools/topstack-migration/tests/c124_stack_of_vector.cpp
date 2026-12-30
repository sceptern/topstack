// V102: a stack class over a vector, whose empty() is asked before pop()
#include <iostream>
#include <vector>
class S { std::vector<int> v; public: void push(int d) { v.push_back(d); } int pop() { int d = v.back(); v.pop_back(); return d; } bool empty() const { return v.empty(); } };
int main() { S l; for (int i = 0; i < 5; i++) l.push(i * i); while (!l.empty()) std::cout << l.pop() << " "; std::cout << "\n"; while (!l.empty()) { int x = l.pop(); std::cout << x; } }

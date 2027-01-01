// V105: a vector of structs that hold structs with methods: plain after the first round, a buffer after the second.
#include <iostream>
#include <string>
#include <vector>
struct Point { float x, y; std::string to_string() const { return "(" + std::to_string(x) + ")"; } };
struct Tri { Point a; Point b; std::string to_string() const { return "[" + a.to_string() + b.to_string() + "]"; } };
static void f(float w) { std::vector<Tri> ts; Point o(0.0f, 1.0f); Tri t(o, Point(w, 2)); ts.emplace_back(t); std::cout << t.to_string() << "\n"; for (int i = 0; i < 3; i++) { t = Tri(o, Point(w, i)); ts.emplace_back(t); } std::cout << ts.size() << ts[1].to_string() << "\n"; }
int main() { f(2.5f); }

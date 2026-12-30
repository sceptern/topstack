// V102: a new given to a vector of smart pointers stays
#include <iostream>
#include <memory>
#include <vector>
struct Noisy { int k; explicit Noisy(int k) : k(k) {} ~Noisy() { std::cout << "end " << k << "\n"; } };
int main() { { std::vector<std::unique_ptr<Noisy>> v; v.emplace_back(new Noisy(1)); v.push_back(std::make_unique<Noisy>(2)); std::cout << v[0]->k + v[1]->k << "\n"; } std::vector<Noisy*> w; w.emplace_back(new Noisy(3)); std::cout << w[0]->k << "\n"; delete w[0]; }

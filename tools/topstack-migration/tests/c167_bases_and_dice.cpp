// V105: numbers in base 2, 8, 16 and 36 out of a text, numbers drawn from a distribution straight into a table, a text that goes on behind a line's end.
#include <cstdio>
#include <iostream>
#include <random>
#include <string>
#include <vector>
int bits(const std::string& s) { return std::stoi(s.substr(1), nullptr, 2); }
int main() {
    const char* text = "a long \
line, \\n and \"more\" \
of it";
    std::cout << bits("x1011") << bits("x-0b11z") << " " << std::stoi("0x1F", nullptr, 16) << std::stoi("ff", 0, 16) << std::stoi("0xg", 0, 16) << " " << std::stoi("z1", nullptr, 36) << std::stol("778", nullptr, 8) << std::stoi("12", nullptr, 10) << text << "\n";
    std::mt19937 gen(4); std::uniform_int_distribution<int> dice(1, 6); std::uniform_int_distribution<short> coin(0, 1); std::vector<int> v(5); std::vector<short> w(5);
    for (int i = 0; i < 5; i++) { v[i] = dice(gen); w[i] = coin(gen); } v.push_back(dice(gen) + dice(gen));
    for (int x : v) std::printf("%d ", x); for (short x : w) std::printf("%d ", x); std::printf("\n");
}

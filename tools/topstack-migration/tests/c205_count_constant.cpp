// V105: the number of elements of an array as a constant int keeps its value for the proof.
#include <cstdio>
#include <vector>
int data[] = {3, 1, 2};
const int count = sizeof(data) / sizeof(data[0]);
int main() { std::vector<int> v; const std::size_t z = sizeof(data) / sizeof(data[0]); v.push_back(static_cast<int>(z)); for (int i = 0; i < count; ++i) v.push_back(data[i]); std::printf("%d\n", count); }

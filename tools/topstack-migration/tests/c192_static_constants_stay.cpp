// V105: a static constant that is pointed to lives on after its function.
#include <cstdio>
#include <vector>
static const int* first() { static const int seven = 7; return &seven; }
static const int& other() { static const int eight = 8; return eight; }
int main() { std::vector<int> v; v.push_back(*first()); v.push_back(other()); const int* p = first(); std::printf("%d %d %d\n", v[0], v[1], *p); }

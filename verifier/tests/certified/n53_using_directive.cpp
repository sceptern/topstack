#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

using namespace std;
// A using-directive at namespace scope in the file.
void with_using(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
}

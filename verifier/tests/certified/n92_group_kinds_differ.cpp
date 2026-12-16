#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// Functions that call each other return the same kind of value: here an int and a bool.
bool positive_steps(int n);
int steps(int n) {
    if (n <= 0) return 0;
    bool p = positive_steps(n - 1);
    if (p) return 1;
    return 2;
}
bool positive_steps(int n) {
    int s = steps(n - 1);
    return s > 0;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    int s = steps(n % 30);
    if (!b.push(s)) return;
}

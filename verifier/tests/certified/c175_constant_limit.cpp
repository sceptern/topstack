// A counter with a constant limit: after the loop it is at most that limit, and one buffer index needs it.
#include <cstdio>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
struct Digits { char at[27] = {}; };
static void fill(unsigned number, Digits& d, int& length) {
    int n = 0;
    while (number != 0 && n < 10) {
        d.at[length + n] = static_cast<char>('0' + static_cast<int>(number % 10));
        number /= 10;
        n++;
    }
    length += n;
}
static void fixed(unsigned number, int count, Digits& d, int& length) {
    int i = count - 1;
    while (i >= 0) {
        d.at[length + i] = static_cast<char>('0' + static_cast<int>(number % 10));
        number /= 10;
        --i;
    }
    length += count;
}
static int half(topstack::GrowBuf<int>& b, int n) {
    int k = 0;
    while (true) {
        if (k >= 6) break;
        if (n == 0) break;
        n = n / 2;
        k++;
    }
    int s = 0;
    for (int i = 0; i < 4; ++i) { s = s + b[k + i]; }
    return s;
}
void root(unsigned v, int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 10; ++i) { if (!b.push(i)) return; }
    Digits d;
    int length = 0;
    fill(v, d, length);
    fixed(v, 3, d, length);
    fixed(v, 7, d, length);
    fixed(v, 6, d, length);
    d.at[length] = '.';
    int h = half(b, n);
    std::printf("%d %d\n", length, h);
}
int main() { root(4294967295u, 100); }

// V98: const, assert, swap, max, if with a variable, enums
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
#include <algorithm>
#include <cassert>
#include <utility>
enum class Hue { red, green };
struct Node { int v = 0; Node* next = nullptr; };
static int value(const Node* p) { if (p == nullptr) { return 0; } return p->v; }
static int first(const topstack::GrowBuf<int>& b) { if (b.size() == 0) { return 0; } return b[0]; }
static int len(const topstack::Str& s) { return static_cast<int>(s.size()); }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Scope sc;
    Node* p = topstack::heap_new<Node>(Node{4, nullptr}); if (!p) return;
    const Node* q = p;
    assert(n > 1 && "checked above");
    std::swap(a[0], a[1]);
    Hue h = Hue::green;
    int x = value(q), y = std::max(a[0], a[1]);
    if (int t = first(a); t > 0) { x += t; }
    if (h == Hue::green) { x += len("abc"); }
    std::cout << x << a[1] << y << "\n";
}
int main() { root(9); return 0; }

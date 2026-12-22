// V68: SlotArray in a class template, a base class and a nested field.
#include <topstack/slot_array.hpp>
#include <cstdio>
namespace {
template <class T> struct Box {
    topstack::SlotArray<T> s;
    int n = 0;
};
struct Base {
    topstack::SlotArray<int> kids;
    int size() { return static_cast<int>(kids.count()); }
};
struct Outer {
    Base b;
    topstack::SlotArray<unsigned char> f;
};
int deep(Outer &o, int i) {
    int c = 0;
    while (o.b.kids.has(i) && o.b.kids.get(i) != 7) {
        i = o.b.kids.get(i);
        c++;
        if (c > 50)
            return c;
    }
    return c;
}
bool put(topstack::SlotArray<int> &s, int i, int v) {
    if (s.has(i)) {
        s.get(i) = v;
    } else {
        s.emplace(i, v);
    }
    return true;
}
} // namespace
void run(int n) {
    Outer o;
    Box<double> d;
    if (!o.b.kids.resize(8))
        return;
    if (!d.s.resize(2))
        return;
    if (!o.f.resize(3))
        return;
    if (!put(o.b.kids, 0, 1))
        return;
    if (!put(o.b.kids, 1, 2))
        return;
    if (!put(o.b.kids, 2, 7))
        return;
    d.s.emplace(1, 2.5);
    o.f.emplace(2, 200);
    const int a = deep(o, 0);
    const int k0 = o.b.kids.get(0);
    const int b = o.b.kids.get(k0) + static_cast<int>(o.f.get(2));
    const double e = d.s.get(1) * 2.0;
    const int ei = e > 4.0 ? 5 : 0;
    const int z = o.b.size();
    const int g = ei + z + (o.f.has(0) ? 1 : 0);
    std::printf("%d %d %d\n", a, b, g);
}
int main() { run(1); }

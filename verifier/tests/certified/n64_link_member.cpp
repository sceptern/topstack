#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// A struct with links may not be a member of another struct: the outer struct's
// initializer would build it in a temporary.
struct Inner {
    int value = 0;
    topstack::OptRef<Inner> next;
};
struct Outer {
    int key = 0;
    Inner in;
};

void member(int n) {
    topstack::GrowBuf<Outer> a;
    if (!a.push(Outer{n, Inner{n, nullptr}})) return;
}

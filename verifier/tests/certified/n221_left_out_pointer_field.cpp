#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V50: a left-out field is filled in only when its default is a number, character or bool.
namespace {
struct H {
int a = 0;
int* q = nullptr;
};
}

void run(int n) {
topstack::Scope s;
H* h = topstack::heap_new<H>(H{n});
int t = h->a;
if (t > 100) return;
}

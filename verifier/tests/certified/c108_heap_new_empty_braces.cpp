#include <cstdio>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V50: `T{}` and `T{a}` leave out fields, which take the defaults the struct gives them
// (literals). The verifier fills them in, and the AST comparison checks them (E23).
namespace {
struct Acc {
int total = 0;
long count = 7;
bool on = true;
double w = -1.5;
};
}

void run(int n) {
topstack::Scope hs;
Acc* a = topstack::heap_new<Acc>(Acc{});
Acc* b = topstack::heap_new<Acc>(Acc{n});
Acc* c = topstack::heap_new<Acc>(Acc{n, 3});
long t = a->count + b->total + c->count;
if (a->on && b->w < 0.0) {
std::printf("%ld\n", t);
}
}

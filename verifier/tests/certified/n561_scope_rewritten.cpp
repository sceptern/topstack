// V102: a program can't put its own class in the place of the library's Scope
#include <cstdio>
#include <topstack/stack.hpp>
template <> class topstack::BasicScope<topstack::Stack> { public: BasicScope() {} ~BasicScope() {} };
struct Node { int v = 0; Node* next = nullptr; };
static void fill() { topstack::Scope in; Node* n = topstack::make<Node>(); if (!n) return; n->v = 1; }
void topstack_main() { topstack::Scope s; for (int i = 0; i < 3; i++) { fill(); } std::printf("%d\n", 1); }
int main() { topstack_main(); return 0; }

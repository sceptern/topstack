// V102: a Scope made for another kind of stack, through scope_stack(), is not the plain Scope of the model
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
struct Mine { int n = 0; topstack::Stack& scope_stack() { return topstack::plain_stack(); } void scope_enter() {} };
void topstack_main(unsigned m) { Mine q; topstack::Scope s(q); topstack::GrowBuf<int> r; for (unsigned i = 0; i < 8; ++i) { if (!r.push(static_cast<int>(m & 15u))) return; } std::printf("%d\n", static_cast<int>(r.size())); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? static_cast<unsigned>(std::atoi(argv[1])) : 3u); return 0; }

// V102: a BasicScope of the program's own class called Stack, whose type clang spells the same way as the real one's
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
struct Stack { int n; };
template <> class topstack::BasicScope<Stack> { public: explicit BasicScope(::Stack&) {} };
void topstack_main(unsigned m) { Stack q{0}; topstack::BasicScope<Stack> s(q); topstack::GrowBuf<int> r; for (unsigned i = 0; i < 8; ++i) { if (!r.push(static_cast<int>(m & 15u))) return; } std::printf("%d\n", static_cast<int>(r.size())); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? static_cast<unsigned>(std::atoi(argv[1])) : 3u); return 0; }

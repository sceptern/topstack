// V102: Scope by its other name
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
void topstack_main(unsigned m) { topstack::BasicScope<topstack::Stack> s; topstack::GrowBuf<int> r; for (unsigned i = 0; i < 8; ++i) { if (!r.push(static_cast<int>(m & 15u))) return; } std::printf("%d\n", static_cast<int>(r.size())); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? static_cast<unsigned>(std::atoi(argv[1])) : 3u); return 0; }

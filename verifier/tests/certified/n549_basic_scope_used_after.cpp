// V102: use after a Scope by its other name
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
void topstack_main(unsigned m) { topstack::Scope o; int* p = topstack::make<int>(1); if (!p) return;  if (m > 2u) { topstack::BasicScope<topstack::Stack> s; int* q = topstack::make<int>(static_cast<int>(m & 7u)); if (!q) return; p = q; } std::printf("%d\n", *p); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? static_cast<unsigned>(std::atoi(argv[1])) : 3u); return 0; }

// V102: two Scopes, one by its other name, and a value copied out
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
void topstack_main(unsigned m) { topstack::Scope o; int* p = topstack::make<int>(1); if (!p) return; int k = 0; if (m > 2u) { topstack::BasicScope<topstack::Stack> s; int* q = topstack::make<int>(static_cast<int>(m & 7u)); if (!q) return; k = *q; } *p = k; std::printf("%d\n", *p); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? static_cast<unsigned>(std::atoi(argv[1])) : 3u); return 0; }

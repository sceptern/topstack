// V102: a CompactStack is not in the model
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/compact_stack.hpp>
void topstack_main(unsigned m) { topstack::CompactStack<int> q; topstack::BasicScope<topstack::CompactStack<int>> s(q); if (!q.push(1)) return; topstack::GrowBuf<int> r; for (unsigned i = 0; i < 8; ++i) { if (!r.push(static_cast<int>(m & 15u))) return; } std::printf("%d\n", static_cast<int>(r.size())); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? static_cast<unsigned>(std::atoi(argv[1])) : 3u); return 0; }

// V101: the divisor may be even, so it may wrap around to 0
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static bool f(uint32_t n) { if (n < 2) return false; if (n % 2 == 0) return n == 2; 
 uint32_t k = 3; while (k * k <= n) { if (n % k == 0) return false; uint32_t j = 0; while (j < 3) { k += 1; ++j; } k += 2; } return true; }
void topstack_main(unsigned m) { topstack::Scope s; topstack::GrowBuf<int> r; for (unsigned i = 0; i < 40; ++i) { bool p = f(m + i); if (p) { if (!r.push(static_cast<int>(i))) return; } } std::printf("%d\n", static_cast<int>(r.size())); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? static_cast<unsigned>(std::atoi(argv[1])) : 3u); return 0; }

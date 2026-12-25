// V77: unsafe: the recursive function shrinks the buffer, so its length is not what it was before the call.
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
static int drop(topstack::GrowBuf<int>& b, int n) { if (n <= 0) { return 0; } if (b.size() > 0) { b.truncate(0); } int r = drop(b, n - 1); return r + 1; }
void topstack_main() { topstack::GrowBuf<int> b; if (!b.push(1)) return; if (!b.push(2)) return; int c = drop(b, 1); int v = b[1]; std::printf("%d %d", c, v); }
int main() { topstack_main(); }

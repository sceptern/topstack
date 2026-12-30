// V101: the steps end elsewhere: an index is past the end
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
void topstack_main(int m) { topstack::Scope s; topstack::GrowBuf<int> a; for (int i = 0; i < 1024; ++i) { if (!a.push(i)) return; }
 int t = 0; int i = 0; while (i < 1024) { t += a[i + 3]; if (t > m) { i += 4; } else { i += 2; } }
 std::printf("%d\n", t); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? std::atoi(argv[1]) : 3); return 0; }

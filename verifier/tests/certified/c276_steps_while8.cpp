// V101: a variable that moves in steps never lands between them, so `i + 3` is in range
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
void topstack_main(int m) { topstack::Scope s; topstack::GrowBuf<int> a; for (int i = 0; i < 1024; ++i) { if (!a.push(i)) return; }
 int t = 0; int n = 1024; int i = 0; while (i < n) { for (int j = 0; j < 8; ++j) { t += a[i + j]; } i = i + 8; }
 std::printf("%d\n", t); }
int main(int argc, char** argv) { topstack_main(argc > 1 ? std::atoi(argv[1]) : 3); return 0; }

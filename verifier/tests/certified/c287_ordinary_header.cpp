// V106: a header as libraries have them: a reserved guard, an export macro, questions for the system and the compiler, a macro over two lines
#include <cstdio>
#include "c287_lib.hpp"
#include <topstack/grow_buf.hpp>
void topstack_main(int n) { topstack::GrowBuf<int> b; if (!b.push(n)) return; if (b.size() > 0) { int x = b[0]; std::printf("%d\n", x); } }
int main() { topstack_main(3); return 0; }

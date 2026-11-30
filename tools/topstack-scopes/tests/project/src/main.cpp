#include "tree.h"
#include "parse.h"
#include <cstdio>
long tree_check(int d);
long use_add();
long use_keep();
long use_inl();
long tree_local(int d);
long t1();
long run_one(const char* text) {          // YES: the tree comes back through `out` from parse.cpp
    Expr* root;
    if (parse(text, root)) return -1;
    return eval(root);
}

int main() {
    long total = 0;
    for (int i = 0; i < 100000; i++) total += tree_check(4) + run_one("1+22+333") + use_add() + use_inl();
    std::printf("%ld %ld %ld %ld\n", total, use_keep(), tree_local(3), t1());
    std::printf("plain stack in use at the end: %zu bytes\n", topstack::plain_stack().used());
}

#include "parse.h"
static int parse_num(const char*& p, Expr*& out) {          // NO: out-parameter
    int v = 0;
    while (*p >= '0' && *p <= '9') v = v * 10 + (*p++ - '0');
    out = topstack::make<Expr>(0, nullptr, nullptr, v);
    return 0;
}
int parse(const char*& p, Expr*& out) {                      // NO: out-parameter
    Expr* l;
    if (int e = parse_num(p, l)) return e;
    while (*p == '+') {
        p++;
        Expr* r;
        if (int e = parse_num(p, r)) return e;
        l = topstack::make<Expr>(1, l, r, 0);
    }
    out = l;
    return 0;
}
long eval(const Expr* e) { return e->kind == 0 ? e->v : eval(e->a.get()) + eval(e->b.get()); }

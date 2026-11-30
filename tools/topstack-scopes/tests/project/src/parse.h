#pragma once
#include <topstack/stack.hpp>
#include <topstack/ref.hpp>
struct Expr { int kind; topstack::OptRef<Expr> a, b; int v; };
int parse(const char*& p, Expr*& out);       // returns the tree through `out`
long eval(const Expr* e);

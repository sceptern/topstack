#include "geo.h"
int other() { struct Impl { std::string s = "other"; int a = 1; int get() { return a + (int)s.size(); } }; Impl* i = new Impl(); int r = i->get(); delete i; return r; }

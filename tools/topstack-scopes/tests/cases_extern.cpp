// Bodies for cases.cpp's external() and unrelated(), so it links. topstack-scopes
// only reads cases.cpp, so to it they are unknown code.
#include <topstack/ref.hpp>
struct Node { topstack::OptRef<Node> l, r; int v; };
void external(Node*) {}
void unrelated() {}

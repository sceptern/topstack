#include <topstack/stack.hpp>
#include <vector>
struct Node { int v; };
// NO: the vector keeps the node
long via_vector(std::vector<Node*>& v) { v.push_back(topstack::make<Node>(1)); return 1; }

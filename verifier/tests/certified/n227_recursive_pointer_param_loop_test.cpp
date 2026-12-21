#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Node {
int v = 0;
Node* left = nullptr;
};

static int count(Node* n, int d) {
int r = 0;
while (n != nullptr && r < d) {
int c = count(nullptr, d - 1);
r = r + 1 + c;
}
return r;
}

void run(int k) {
topstack::Scope hs;
Node* a = topstack::heap_new<Node>(Node{1, nullptr});
int x = count(a, k);
x = x + 1;
}

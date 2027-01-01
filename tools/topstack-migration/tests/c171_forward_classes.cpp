// V105: classes declared before they are defined, one between another and its methods: all in one unnamed namespace.
#include <iostream>
#include <string>
class Visitor;
class Node;
Node* chain(int n);
class Node { public: int v = 0; Node* next = nullptr; virtual int weight() const { return v; } virtual void accept(Visitor& w) const; virtual ~Node() {} };
class Heavy : public Node { public: int weight() const override { return v * 10; } };
class Visitor { public: int total = 0; void see(const Node& n) { total += n.weight(); } };
void Node::accept(Visitor& w) const { w.see(*this); }
Node* chain(int n) { Node* h = nullptr; for (int i = 1; i <= n; i++) { Node* x; if (i % 2) x = new Node; else x = new Heavy; x->v = i; x->next = h; h = x; } return h; }
int main() { Visitor w; Node* h = chain(5); while (h) { h->accept(w); Node* g = h; h = h->next; delete g; } std::cout << w.total << "\n"; }

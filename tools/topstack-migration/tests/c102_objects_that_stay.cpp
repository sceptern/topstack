// V101: objects of the whole file that must not move, or whose name means something else somewhere: the output has to stay the same.
#include <iostream>
struct Node { int v; Node* next; };
Node* top;
struct Loud { int n; Loud() { n = 3; std::cout << "made\n"; } ~Loud() { std::cout << "gone " << n << "\n"; } };
Loud loud;
struct Pair { int a; int b; };
Pair pr;
struct Late { int x; Late() { x = pr.a + 40; } };
Late late;
Pair shadow;
void push(int v) { Node* n = new Node; n->v = v; n->next = top; top = n; pr.a += v; }
int shade() { Pair shadow = {7, 8}; return shadow.a + shadow.b; }
int plain() { return shadow.a + pr.b; }
int call(int (*f)()) { return f() + 1; }
int peek() { return top ? top->v : -1; }
void swap_top(Node*& t) { Node* n = t->next; t->next = n->next; n->next = t; t = n; }
int main() {
    std::cout << "start " << late.x << " " << peek() << "\n";
    for (int i = 0; i < 4; ++i) push(i + 1);
    swap_top(top);
    shadow.a = 5; loud.n++;
    auto last = [] { return top->v * 10; };
    std::cout << shade() << " " << plain() << " " << call(plain) << " " << call(peek) << " " << last() << " " << pr.a << " " << loud.n << "\n";
    return 0;
}

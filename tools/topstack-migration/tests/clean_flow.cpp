#include <cstdio>
struct P { int a = 0; int b = 0; };
struct Node { int v = 0; Node* next = nullptr; };

int c1(int n) { P* q = new P{n, 2}; P v = *q; delete q; return v.a; }
int c2(int n) {
    Node* head = nullptr;
    for (int i = 0; i < n; i++) { Node* x = new Node{i, head}; head = x; }
    int s = 0;
    Node* cur = head;
    while (cur != nullptr) { Node* nx = cur->next; s += cur->v; delete cur; cur = nx; }
    return s;
}
int c3(int n) { int* p = new int(n); delete p; p = nullptr; return p ? 1 : 0; }
int c4(int n) { int* p = new int(n); if (n > 3) { delete p; return 0; } int r = *p; delete p; return r; }
int c5(int n) { int* p = new int(n); int r = 0; if (n > 3) delete p; else { r = *p; delete p; } return r; }
int c6(int n) { int* p = new int(n); delete p; p = new int(n + 1); int r = *p; delete p; return r; }
int c7(int n) { int* p = new int(n); int x = *p; delete p; return x; }
int c8(int n) { int s = 0; for (int i = 0; i < n; i++) { Node* k = new Node{i}; s += k->v; delete k; } return s; }
int c9(int n) { Node* a = new Node{n}; Node* b = new Node{n, a}; int r = b->next->v; delete b; delete a; return r; }
int main() {
    std::printf("%d %d %d %d %d %d %d %d %d\n", c1(3), c2(4), c3(5), c4(2), c5(2), c6(1), c7(7), c8(5), c9(6));
    return 0;
}

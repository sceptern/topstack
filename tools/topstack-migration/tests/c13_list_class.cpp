// V68: converts and certifies with nothing added by hand.
#include <iostream>
struct Node { int data; Node* next; };
class List {
    Node* head;
    int count;
 public:
    List() { head = NULL; count = 0; }
    void push_front(int v) { Node* n = new Node(); n->data = v; n->next = head; head = n; count++; }
    void push_back(int v) {
        Node* n = new Node(); n->data = v; n->next = NULL; count++;
        if (head == NULL) { head = n; return; }
        Node* t = head;
        while (t->next != NULL) t = t->next;
        t->next = n;
    }
    void reverse() {
        Node* prev = NULL; Node* cur = head;
        while (cur != NULL) { Node* nx = cur->next; cur->next = prev; prev = cur; cur = nx; }
        head = prev;
    }
    bool contains(int v) { Node* c = head; while (c != NULL) { if (c->data == v) return true; c = c->next; } return false; }
    int total() { int s = 0; Node* c = head; while (c != NULL) { s += c->data; c = c->next; } return s; }
    int size() { return count; }
};
int main() {
    int n = 1000;

    List l;
    for (int i = 0; i < n; i++) l.push_front(i % 1000);
    for (int i = 0; i < 10; i++) l.push_back(-i);
    for (int i = 0; i < 20; i++) l.reverse();
    int s = 0;
    for (int i = 0; i < 20; i++) s += l.total();
    std::cout << l.size() << " " << s << " " << l.contains(-9) << "\n";
    return 0;
}

// V68: converts and certifies with nothing added by hand.
#include <iostream>
struct Node { int data; Node* next; };
class Queue {
    Node* front; Node* rear;
 public:
    Queue() { front = rear = NULL; }
    void enqueue(int x) {
        Node* t = new Node(); t->data = x; t->next = NULL;
        if (rear == NULL) { front = rear = t; return; }
        rear->next = t;
        rear = t;
    }
    int dequeue() {
        if (front == NULL) return -1;
        Node* t = front; int v = t->data;
        front = front->next;
        if (front == NULL) rear = NULL;
        delete t;
        return v;
    }
};
int main() {
    int n = 1000;

    Queue q;
    int s = 0;
    for (int i = 0; i < 1000; i++) q.enqueue(i);
    for (int i = 0; i < n; i++) { q.enqueue(i % 997); s += q.dequeue(); }
    std::cout << s << "\n";
    return 0;
}

// V68: a queue class whose methods make nodes in the caller's Scope.
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <cstdio>
struct Node {
    int key = 0;
    Node *left = nullptr;
    Node *right = nullptr;
};
struct Item {
    int v = 0;
    Item *next = nullptr;
};
namespace {
class Queue {
  public:
    Item *front = nullptr;
    Item *rear = nullptr;
    void enqueue(int x) {
        Item *t = topstack::heap_new<Item>(Item{x, nullptr});
        if (rear == nullptr) {
            front = t;
            rear = t;
            return;
        }
        rear->next = t;
        rear = t;
    }
    int dequeue() {
        if (front == nullptr)
            return -1;
        const int v = front->v;
        front = front->next;
        if (front == nullptr) {
            rear = nullptr;
        }
        return v;
    }
};
} // namespace
void run(int n) {
    topstack::Scope s;
    Queue q;
    for (int i = 0; i < n; i++) {
        q.enqueue(i);
    }
    int t = 0;
    for (int i = 0; i < 5; i++) {
        const int d = q.dequeue();
        t = t + d;
    }
    std::printf("%d\n", t);
}
int main() { run(10); }

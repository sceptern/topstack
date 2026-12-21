// V63/V64: a circular queue object whose methods make nodes, re-point its own fields and
// compare pointers; placed at each call under the root's Scope
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <iostream>

struct node {
    int data = 0;
    node* next = nullptr;
};
namespace {
class Queue {
    node* front = nullptr;
    node* rear = nullptr;

 public:
    Queue() {}
    void enqueue(int val) {
        node* nn = topstack::heap_new<node>(node{val, nullptr});
        if (front == nullptr) {
            front = nn;
            rear = nn;
        } else {
            if (rear != nullptr) {
                rear->next = nn;
            }
            nn->next = front;
            rear = nn;
        }
    }
    void dequeue() {
        if (front != nullptr) {
            if (front == rear) {
                front = nullptr;
                rear = nullptr;
            } else {
                node* f = front->next;
                if (f != nullptr) {
                    front = f;
                    if (rear != nullptr) {
                        rear->next = f;
                    }
                }
            }
        }
    }
    bool traverse() {
        node* ptr = front;
        while (ptr != nullptr) {
            int v = ptr->data;
            std::cout << v << ' ';
            ptr = ptr->next;
            if (ptr == front) break;
        }
        std::cout << '\n';
        return true;
    }
};
}  // namespace
void run() {
    topstack::Scope s;
    Queue q;
    q.enqueue(10);
    q.enqueue(20);
    q.enqueue(30);
    if (!q.traverse()) return;
    q.dequeue();
    if (!q.traverse()) return;
}

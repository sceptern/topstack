// V105: a struct of the whole file that a recursive function and its helpers share, with a table of pointers and steps in arguments.
#include <iostream>
struct node { int val; node* left; node* right; };
struct Queue { node* t[20]; int front; int rear; };
Queue queue;
void enqueue(node* n) { queue.t[queue.rear++] = n; }
node* dequeue() { return queue.t[queue.front++]; }
void breadth(node* n) { if (n != nullptr) { std::cout << n->val << " "; enqueue(n->left); enqueue(n->right); breadth(dequeue()); } }
node* insert(node* n, int x) { if (n == nullptr) { node* m = new node; m->val = x; m->left = nullptr; m->right = nullptr; return m; } if (x < n->val) n->left = insert(n->left, x); else n->right = insert(n->right, x); return n; }
int main() {
    queue.front = 0; queue.rear = 0; node* root = nullptr; int xs[] = {5, 2, 8, 1, 9}; for (int i = 0; i < 5; i++) root = insert(root, xs[i]);
    breadth(root); std::cout << queue.front << " " << queue.rear << "\n";
}

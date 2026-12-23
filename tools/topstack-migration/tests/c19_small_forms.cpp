// Small forms: a pointer passed by reference (also as a field, and as T**), pointer fields compared,
// std::abs, a choice between prints, overloads, a nullptr argument, a bool walk inside a test.
#include <cstdio>
#include <cstdlib>
#include <iostream>
struct Node { int key; Node* left; Node* right; Node(int k) : key(k), left(nullptr), right(nullptr) {} };
struct Item { int v; Item* next; };
void insert(Node*& root, int k) {
    if (!root) { Node* n = new Node(k); root = n; return; }
    if (k < root->key) insert(root->left, k);
    else insert(root->right, k);
}
void push(Item** head, int v) { Item* n = new Item(); n->v = v; n->next = *head; *head = n; }
bool ordered(Node* r, Node* lo, Node* hi) {
    if (r == nullptr) return true;
    if (lo != nullptr && r->key < lo->key) return false;
    if (hi != nullptr && r->key >= hi->key) return false;
    return ordered(r->left, lo, r) && ordered(r->right, r, hi);
}
bool ordered(Node* r) { return ordered(r, nullptr, nullptr); }
bool has(Item* h, int v) { while (h) { if (h->v == v) return true; h = h->next; } return false; }
int length(Item* h) { int n = 0; while (h) { n++; h = h->next; } return n; }
void show(Node* r) { if (r) { show(r->left); std::cout << r->key << " "; show(r->right); } }
int main() {
    Node* root = nullptr;
    insert(root, 5); insert(root, 2); insert(root, 8); insert(root, 1); insert(root, 3);
    show(root); std::cout << std::endl;
    Item* a = nullptr; Item* b = nullptr;
    push(&a, 1); push(&a, 2); push(&a, 3); push(&b, 9);
    int d = std::abs(length(b) - length(a));
    std::cout << d << std::endl;
    Item* p = a; int steps = 0;
    while (steps < std::abs(length(b) - length(a)) && p) { p = p->next; steps++; }
    std::cout << steps << std::endl;
    has(a, 2) ? std::cout << "found\n" : std::cout << "not found\n";
    if (ordered(root)) std::cout << "ordered\n";
    return 0;
}

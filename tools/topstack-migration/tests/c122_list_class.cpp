// V102: a list class template with smart pointers
#include <iostream>
#include <vector>
#include <memory>
#include <string>
template <typename T> class LinkedList {
    struct Node { T data; std::unique_ptr<Node> next; Node(T d) : data(d) {} };
    std::unique_ptr<Node> head; int count = 0;
public:
    void push(T d) { auto n = std::make_unique<Node>(d); n->next = std::move(head); head = std::move(n); count++; }
    T pop() { T d = head->data; head = std::move(head->next); count--; return d; }
    bool empty() const { return head == nullptr; }
    int size() const { return count; }
};
template <typename T> class Tree {
    struct Node { T key; Node* left; Node* right; Node(T k) : key(k), left(nullptr), right(nullptr) {} };
    Node* root;
    Node* insert(Node* n, T k) { if (!n) return new Node(k); if (k < n->key) n->left = insert(n->left, k); else if (n->key < k) n->right = insert(n->right, k); return n; }
    void inorder(Node* n) const { if (n) { inorder(n->left); std::cout << n->key << " "; inorder(n->right); } }
    int height(Node* n) const { return n ? 1 + std::max(height(n->left), height(n->right)) : 0; }
    void free(Node* n) { if (n) { free(n->left); free(n->right); delete n; } }
public:
    Tree() : root(nullptr) {}
    ~Tree() { free(root); }
    void insert(T k) { root = insert(root, k); }
    void print() const { inorder(root); std::cout << "h=" << height(root) << "\n"; }
};
int main() { LinkedList<int> l; for (int i = 0; i < 5; i++) l.push(i * i); while (!l.empty()) std::cout << l.pop() << " "; std::cout << l.size() << "\n"; Tree<int> t; for (int k : {50, 30, 70, 20, 40, 60, 80}) t.insert(k); t.print(); }

// V68: rewrites that must not change what a program prints, certified or not: a pointer field
// passed by reference, and std::abs of a double.
#include <cmath>
#include <iostream>
struct Node { int key; Node* left; Node* right; Node(int k) : key(k), left(nullptr), right(nullptr) {} };
void insertNode(Node*& root, int k) {
    if (!root) { root = new Node(k); return; }
    if (root->key >= k) insertNode(root->left, k);
    else insertNode(root->right, k);
}
int count(Node* n) { if (n == nullptr) return 0; return 1 + count(n->left) + count(n->right); }
int closest(Node* root, double target) {
    int v = root->key;
    Node* child = target < v ? root->left : root->right;
    if (child == nullptr) return v;
    int c = closest(child, target);
    return std::abs(v - target) < std::abs(c - target) ? v : c;
}
int main() {
    Node* root = nullptr;
    int keys[] = {10, 5, 15, 2, 7, 12, 16};
    for (int i = 0; i < 7; i++) insertNode(root, keys[i]);
    std::cout << count(root) << " " << closest(root, 3.6778) << std::endl;
    return 0;
}

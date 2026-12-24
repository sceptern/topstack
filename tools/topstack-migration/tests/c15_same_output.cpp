// V68, V73: rewrites that must not change what a program prints, certified or not: a pointer field
// passed by reference, std::abs of a double, and an own printf.
#include <cmath>
#include <cstdio>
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
// V73: GCC calls this one below, and Clang the library's: a function that shares its name stays
static void printf(char*, int, int) {}
int main() {
    printf((char*)"hidden %d %d\n", 1, 2);
    printf("maybe hidden %d %d\n", 1, 2);
    Node* root = nullptr;
    int keys[] = {10, 5, 15, 2, 7, 12, 16};
    for (int i = 0; i < 7; i++) insertNode(root, keys[i]);
    int at = 0;
    at++; printf("%d\n", keys[at]);                 // the value is read after the at++ before it
    switch (at) {
    case 1: at += 1; printf("%d\n", keys[at] + 1); break;     // a new variable here must not reach the next case
    default: printf("%d\n", keys[at] + 2);
    }
    std::cout << count(root) << " " << closest(root, 3.6778) << std::endl;
    return 0;
}

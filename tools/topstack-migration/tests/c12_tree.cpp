// V68: converts and certifies with nothing added by hand.
#include <iostream>
struct Node { int key; Node* left; Node* right; };
Node* createNode(int k) { Node* n = new Node(); n->key = k; n->left = NULL; n->right = NULL; return n; }
Node* insert(Node* root, int k) {
    if (root == NULL) return createNode(k);
    if (k < root->key) root->left = insert(root->left, k);
    else root->right = insert(root->right, k);
    return root;
}
Node* minNode(Node* n) {
    while (n->left != NULL) n = n->left;
    return n;
}
Node* erase(Node* root, int k) {
    if (root == NULL) return root;
    if (k < root->key) root->left = erase(root->left, k);
    else if (k > root->key) root->right = erase(root->right, k);
    else {
        if (root->left == NULL) { Node* t = root->right; delete root; return t; }
        if (root->right == NULL) { Node* t = root->left; delete root; return t; }
        Node* m = minNode(root->right);
        root->key = m->key;
        root->right = erase(root->right, m->key);
    }
    return root;
}
int sum(Node* n) { if (n == NULL) return 0; return n->key + sum(n->left) + sum(n->right); }
int main() {
    int n = 1000;

    Node* root = NULL;
    unsigned x = 1;
    for (int i = 0; i < n; i++) { x = x * 1103515245u + 12345u; root = insert(root, (int)((x >> 8) % 1000003u)); }
    x = 1;
    for (int i = 0; i < n / 2; i++) { x = x * 1103515245u + 12345u; root = erase(root, (int)((x >> 8) % 1000003u)); }
    std::cout << sum(root) << "\n";
    return 0;
}

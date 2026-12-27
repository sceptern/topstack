// V95: recursive functions that change pointers of their caller, one of them with a result
#include <iostream>
struct Node { int data; Node* left; Node* right; Node(int d) : data(d), left(nullptr), right(nullptr) {} };
Node* insert(Node* root, int v) {
    if (!root) return new Node(v);
    if (v < root->data) root->left = insert(root->left, v); else root->right = insert(root->right, v);
    return root;
}
void toList(Node* root, Node*& prev, Node*& head) {
    if (!root) return;
    toList(root->left, prev, head);
    if (!prev) head = root;
    else { root->left = prev; prev->right = root; }
    prev = root;
    toList(root->right, prev, head);
}
bool isPal(Node*& l, Node* r) {
    if (!r) return true;
    if (!isPal(l, r->right)) return false;
    bool ok = l->data == r->data;
    l = l->right;
    return ok;
}
int main() {
    Node* root = nullptr;
    for (int v : {4, 2, 6, 1, 3, 5, 7}) root = insert(root, v);
    Node* prev = nullptr; Node* head = nullptr;
    toList(root, prev, head);
    for (Node* p = head; p; p = p->right) std::cout << p->data << " ";
    std::cout << prev->data << "\n";
    Node* h = head;
    if (isPal(h, head)) std::cout << "yes\n"; else std::cout << "no\n";
    return 0;
}

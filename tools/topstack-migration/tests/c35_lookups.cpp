// V77: lookups that end in a call of themselves, chained loop tests, an insert that ends in `return root;`, `new T()`.
#include <cstdio>
#include <iostream>

namespace {
struct Node {
    int key{0};
    Node* left{nullptr};
    Node* right{nullptr};
    Node() {}
};
}  // namespace

struct Link { int v; Link* next; Link(int x) : v(x), next(nullptr) {} };

template <typename T> void say(T msg) { std::cout << "[say] " << msg << std::endl; }

Node* fresh(int k) { Node* n = new Node(); n->key = k; return n; }

Node* insert(Node* root, int k) {
    if (root == nullptr) {
        root = fresh(k);
    } else if (k < root->key) {
        root->left = insert(root->left, k);
    } else {
        root->right = insert(root->right, k);
    }
    return root;
}

// both arguments change: the old ones are read before either is set
Node* find(Node* n, int k, int depth) {
    if (!n) return nullptr;
    if (n->key == k) return n;
    if (k < n->key) return find(n->left, k, depth + 1);
    return find(n->right, k, depth + n->key % 2);
}

Link* middle(Link* head) {
    if (!head) return nullptr;
    Link* slow = head; Link* fast = head;
    while (fast->next && fast->next->next) { slow = slow->next; fast = fast->next->next; }
    return slow;
}

int main() {
    say("start");
    Node* root = nullptr;
    int keys[7] = {50, 30, 70, 20, 40, 60, 80};
    for (int i = 0; i < 7; ++i) root = insert(root, keys[i]);
    for (int k = 20; k <= 80; k += 15) { Node* f = find(root, k, 0); if (f != nullptr) printf("%d found\n", f->key); else printf("%d missing\n", k); }
    Link* head = nullptr;
    for (int i = 9; i > 0; --i) { Link* l = new Link(i); l->next = head; head = l; }
    Link* m = middle(head);
    if (m != nullptr) printf("middle %d\n", m->v);
    return 0;
}
